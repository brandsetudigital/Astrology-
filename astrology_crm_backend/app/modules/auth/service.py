"""Authentication service handling login, refresh rotation, logout, and password changes."""

import uuid
from datetime import UTC, datetime

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import AuthenticationError, ValidationError
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    hash_token,
    verify_password,
)
from app.modules.auth.models import LoginHistory, RefreshToken
from app.modules.auth.schemas import TokenResponse
from app.modules.users.models import User
from app.modules.users.schemas import UserResponse
from app.utils.audit import record_audit_log


async def _issue_token_pair(
    db: AsyncSession,
    *,
    user: User,
    ip_address: str | None,
    user_agent: str | None,
) -> tuple[str, str, str]:
    """Create and persist a fresh access + refresh token pair."""
    claims = {"sub": str(user.id), "role": user.role.value}
    access_token = create_access_token(claims)
    refresh_token = create_refresh_token(claims)
    decoded_refresh = decode_token(refresh_token)

    expires_at = datetime.fromtimestamp(decoded_refresh.exp, tz=UTC)
    rt_record = RefreshToken(
        user_id=user.id,
        token_hash=hash_token(refresh_token),
        jti=decoded_refresh.jti,
        expires_at=expires_at,
        user_agent=user_agent[:512] if user_agent else None,
        ip_address=ip_address,
    )
    db.add(rt_record)
    return access_token, refresh_token, decoded_refresh.jti


async def authenticate_user(
    db: AsyncSession,
    *,
    email: str,
    password: str,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> TokenResponse:
    """Authenticate an active staff user and record login history."""
    user = (
        await db.execute(select(User).where(User.email == email))
    ).scalar_one_or_none()

    if user is None or not verify_password(password, user.password_hash):
        db.add(
            LoginHistory(
                user_id=user.id if user else None,
                email=email,
                success=False,
                failure_reason="invalid_credentials",
                ip_address=ip_address,
                user_agent=user_agent[:512] if user_agent else None,
            )
        )
        await db.commit()
        raise AuthenticationError(
            detail="Invalid email or password",
            error_code="INVALID_CREDENTIALS",
        )

    if not user.is_active:
        db.add(
            LoginHistory(
                user_id=user.id,
                email=email,
                success=False,
                failure_reason="account_inactive",
                ip_address=ip_address,
                user_agent=user_agent[:512] if user_agent else None,
            )
        )
        await db.commit()
        raise AuthenticationError(
            detail="Staff account is inactive",
            error_code="INACTIVE_USER",
        )

    now = datetime.now(UTC)
    user.last_login = now
    access_token, refresh_token, _ = await _issue_token_pair(
        db, user=user, ip_address=ip_address, user_agent=user_agent
    )

    db.add(
        LoginHistory(
            user_id=user.id,
            email=email,
            success=True,
            ip_address=ip_address,
            user_agent=user_agent[:512] if user_agent else None,
        )
    )
    await record_audit_log(
        db,
        actor_user_id=user.id,
        action="auth.login",
        resource_type="user",
        resource_id=user.id,
        ip_address=ip_address,
        details={"role": user.role.value},
    )
    await db.commit()
    await db.refresh(user)

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        token_type="bearer",
        expires_in=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user=UserResponse.model_validate(user),
    )


async def rotate_refresh_token(
    db: AsyncSession,
    *,
    refresh_token: str,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> TokenResponse:
    """Validate a refresh token, revoke it, and issue a new rotated token pair."""
    payload = decode_token(refresh_token)
    if payload.type != "refresh":
        raise AuthenticationError(
            detail="Invalid token type; refresh token required",
            error_code="INVALID_TOKEN_TYPE",
        )

    token_hash = hash_token(refresh_token)
    stored = (
        await db.execute(
            select(RefreshToken).where(RefreshToken.token_hash == token_hash)
        )
    ).scalar_one_or_none()

    if stored is None:
        raise AuthenticationError(
            detail="Refresh token not recognized",
            error_code="INVALID_REFRESH_TOKEN",
        )

    now = datetime.now(UTC)
    if stored.revoked:
        # Refresh token reuse detected -> revoke all active tokens for this user
        await db.execute(
            update(RefreshToken)
            .where(
                RefreshToken.user_id == stored.user_id,
                RefreshToken.revoked.is_(False),
            )
            .values(revoked=True, revoked_at=now)
        )
        await db.commit()
        raise AuthenticationError(
            detail="Refresh token has been revoked",
            error_code="TOKEN_REVOKED",
        )

    expires_at = stored.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=UTC)
    if expires_at <= now:
        stored.revoked = True
        stored.revoked_at = now
        await db.commit()
        raise AuthenticationError(
            detail="Refresh token has expired",
            error_code="TOKEN_EXPIRED",
        )

    user = (
        await db.execute(select(User).where(User.id == stored.user_id))
    ).scalar_one_or_none()
    if user is None or not user.is_active:
        raise AuthenticationError(
            detail="User account is unavailable or inactive",
            error_code="INACTIVE_USER",
        )

    new_access, new_refresh, new_jti = await _issue_token_pair(
        db, user=user, ip_address=ip_address, user_agent=user_agent
    )
    stored.revoked = True
    stored.revoked_at = now
    stored.replaced_by_jti = new_jti

    await db.commit()
    await db.refresh(user)

    return TokenResponse(
        access_token=new_access,
        refresh_token=new_refresh,
        token_type="bearer",
        expires_in=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user=UserResponse.model_validate(user),
    )


async def logout_user(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
    refresh_token: str | None = None,
    ip_address: str | None = None,
) -> None:
    """Revoke the provided refresh token or all active tokens for the user."""
    now = datetime.now(UTC)
    if refresh_token:
        token_hash = hash_token(refresh_token)
        await db.execute(
            update(RefreshToken)
            .where(
                RefreshToken.user_id == user_id,
                RefreshToken.token_hash == token_hash,
                RefreshToken.revoked.is_(False),
            )
            .values(revoked=True, revoked_at=now)
        )
    else:
        await db.execute(
            update(RefreshToken)
            .where(
                RefreshToken.user_id == user_id,
                RefreshToken.revoked.is_(False),
            )
            .values(revoked=True, revoked_at=now)
        )

    await record_audit_log(
        db,
        actor_user_id=user_id,
        action="auth.logout",
        resource_type="user",
        resource_id=user_id,
        ip_address=ip_address,
    )
    await db.commit()


async def change_user_password(
    db: AsyncSession,
    *,
    user: User,
    current_password: str,
    new_password: str,
    ip_address: str | None = None,
) -> None:
    """Verify current password, set new Argon2id hash, and revoke active refresh tokens."""
    if not verify_password(current_password, user.password_hash):
        raise AuthenticationError(
            detail="Current password is incorrect",
            error_code="INVALID_CURRENT_PASSWORD",
        )
    if current_password == new_password:
        raise ValidationError(
            detail="New password must differ from current password",
            error_code="SAME_PASSWORD",
        )

    user.password_hash = hash_password(new_password)
    now = datetime.now(UTC)
    await db.execute(
        update(RefreshToken)
        .where(RefreshToken.user_id == user.id, RefreshToken.revoked.is_(False))
        .values(revoked=True, revoked_at=now)
    )
    await record_audit_log(
        db,
        actor_user_id=user.id,
        action="auth.change_password",
        resource_type="user",
        resource_id=user.id,
        ip_address=ip_address,
    )
    await db.commit()
