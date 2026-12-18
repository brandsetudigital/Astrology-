"""Service layer for internal staff management and provisioning."""

import uuid
from datetime import UTC, datetime

from sqlalchemy import func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import CaseStatus, UserRole
from app.core.exceptions import DuplicateError, NotFoundError, ValidationError
from app.core.security import hash_password
from app.modules.auth.models import RefreshToken
from app.modules.case_management.models import CustomerCase
from app.modules.users.models import User
from app.modules.users.schemas import AstrologerSummaryResponse, StaffCreate
from app.utils.audit import record_audit_log


async def create_staff_user(
    db: AsyncSession,
    payload: StaffCreate,
    *,
    actor_user_id: uuid.UUID | None = None,
) -> User:
    """Provision a new TELECALLER or ASTROLOGER account."""
    if payload.role not in (UserRole.TELECALLER, UserRole.ASTROLOGER):
        raise ValidationError(
            detail="Role must be either telecaller or astrologer",
            error_code="INVALID_ROLE",
        )

    existing_stmt = select(User).where(
        or_(
            User.email == payload.email,
            User.employee_code == payload.employee_code,
            User.mobile == payload.mobile,
        )
    )
    existing = (await db.execute(existing_stmt)).scalar_one_or_none()
    if existing is not None:
        raise DuplicateError(
            detail="Staff user with same email, employee_code, or mobile already exists",
            error_code="STAFF_DUPLICATE",
        )

    user = User(
        employee_code=payload.employee_code,
        full_name=payload.full_name,
        email=payload.email,
        mobile=payload.mobile,
        password_hash=hash_password(payload.password),
        role=payload.role,
        is_active=payload.is_active,
    )
    db.add(user)
    await db.flush()

    await record_audit_log(
        db,
        actor_user_id=actor_user_id,
        action="staff.provisioned",
        resource_type="user",
        resource_id=user.id,
        details={"role": user.role.value, "employee_code": user.employee_code},
        description=f"Provisioned {user.role.value} account {user.employee_code}",
    )
    await db.commit()
    await db.refresh(user)
    return user


async def reset_staff_password(
    db: AsyncSession,
    *,
    email: str,
    new_password: str,
    actor_user_id: uuid.UUID | None = None,
) -> User:
    """Controlled administrative password reset revoking all active sessions."""
    if len(new_password) < 8:
        raise ValidationError(
            detail="New password must be at least 8 characters long",
            error_code="WEAK_PASSWORD",
        )

    normalized_email = email.strip().lower()
    user = (
        await db.execute(select(User).where(User.email == normalized_email))
    ).scalar_one_or_none()
    if user is None:
        raise NotFoundError(detail="Staff user not found", error_code="USER_NOT_FOUND")

    user.password_hash = hash_password(new_password)
    now = datetime.now(UTC)
    await db.execute(
        update(RefreshToken)
        .where(RefreshToken.user_id == user.id, RefreshToken.revoked.is_(False))
        .values(revoked=True, revoked_at=now)
    )

    await record_audit_log(
        db,
        actor_user_id=actor_user_id,
        action="staff.password_reset",
        resource_type="user",
        resource_id=user.id,
        description=f"Controlled password reset for {user.employee_code}",
    )
    await db.commit()
    await db.refresh(user)
    return user


async def list_active_astrologers(
    db: AsyncSession,
) -> list[AstrologerSummaryResponse]:
    """Return active astrologers with their current open assigned case count."""
    closed_statuses = (CaseStatus.CLOSED, CaseStatus.CANCELLED)

    count_subq = (
        select(
            CustomerCase.assigned_astrologer_id.label("astrologer_id"),
            func.count(CustomerCase.id).label("active_count"),
        )
        .where(
            CustomerCase.assigned_astrologer_id.is_not(None),
            CustomerCase.case_status.not_in(closed_statuses),
        )
        .group_by(CustomerCase.assigned_astrologer_id)
        .subquery()
    )

    stmt = (
        select(
            User,
            func.coalesce(count_subq.c.active_count, 0).label("active_case_count"),
        )
        .outerjoin(count_subq, User.id == count_subq.c.astrologer_id)
        .where(User.role == UserRole.ASTROLOGER, User.is_active.is_(True))
        .order_by(User.full_name.asc())
    )

    rows = (await db.execute(stmt)).all()
    return [
        AstrologerSummaryResponse(
            id=user.id,
            employee_code=user.employee_code,
            full_name=user.full_name,
            email=user.email,
            role=user.role,
            is_active=user.is_active,
            active_case_count=int(active_count),
        )
        for user, active_count in rows
    ]
