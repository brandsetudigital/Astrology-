"""Password hashing (Argon2id), token hashing, and JWT creation/verification."""

import hashlib
import uuid
from datetime import UTC, datetime, timedelta
from enum import Enum
from typing import Any

import argon2
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from jose import ExpiredSignatureError, JWTError, jwt
from pydantic import BaseModel, ConfigDict
from pydantic import ValidationError as PydanticValidationError

from app.core.config import settings
from app.core.exceptions import AuthenticationError

_password_hasher = argon2.PasswordHasher(type=argon2.Type.ID)


class TokenPayload(BaseModel):
    """Decoded JWT claims model."""

    model_config = ConfigDict(extra="ignore")

    sub: str
    role: str | None = None
    exp: int
    type: str
    jti: str


def hash_password(password: str) -> str:
    """Hash a plaintext password using Argon2id."""
    if not password:
        raise ValueError("Password must not be empty")
    return _password_hasher.hash(password)


def verify_password(plain: str, hashed: str) -> bool:
    """Verify a plaintext password against a stored Argon2id hash."""
    if not plain or not hashed:
        return False
    try:
        return _password_hasher.verify(hashed, plain)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def hash_token(token: str) -> str:
    """Compute a deterministic SHA-256 hex digest for refresh token storage."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _prepare_token_claims(
    data: dict[str, Any],
    token_type: str,
    expires_delta: timedelta,
) -> dict[str, Any]:
    """Normalize claims and add standard JWT metadata (exp, iat, type, jti)."""
    now = datetime.now(UTC)
    expire = now + expires_delta

    claims: dict[str, Any] = {}
    for key, value in data.items():
        if isinstance(value, Enum):
            claims[key] = value.value
        elif isinstance(value, uuid.UUID):
            claims[key] = str(value)
        else:
            claims[key] = value

    if "sub" in claims and claims["sub"] is not None:
        claims["sub"] = str(claims["sub"])

    claims["iat"] = int(now.timestamp())
    claims["exp"] = int(expire.timestamp())
    claims["type"] = token_type
    claims["jti"] = str(claims.get("jti") or uuid.uuid4())
    return claims


def create_access_token(
    data: dict[str, Any],
    expires_delta: timedelta | None = None,
) -> str:
    """Create a signed JWT access token."""
    delta = expires_delta or timedelta(
        minutes=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES
    )
    claims = _prepare_token_claims(data=data, token_type="access", expires_delta=delta)
    return jwt.encode(
        claims, settings.effective_jwt_secret, algorithm=settings.JWT_ALGORITHM
    )


def create_refresh_token(
    data: dict[str, Any],
    expires_delta: timedelta | None = None,
) -> str:
    """Create a signed JWT refresh token."""
    delta = expires_delta or timedelta(days=settings.JWT_REFRESH_TOKEN_EXPIRE_DAYS)
    claims = _prepare_token_claims(data=data, token_type="refresh", expires_delta=delta)
    return jwt.encode(
        claims, settings.effective_jwt_secret, algorithm=settings.JWT_ALGORITHM
    )


def decode_token(token: str) -> TokenPayload:
    """Decode and validate a JWT token, returning a structured TokenPayload."""
    if not token:
        raise AuthenticationError(detail="Authentication token is required")
    try:
        raw_payload = jwt.decode(
            token,
            settings.effective_jwt_secret,
            algorithms=[settings.JWT_ALGORITHM],
        )
        return TokenPayload.model_validate(raw_payload)
    except ExpiredSignatureError as exc:
        raise AuthenticationError(
            detail="Authentication token has expired",
            error_code="TOKEN_EXPIRED",
        ) from exc
    except (JWTError, PydanticValidationError) as exc:
        raise AuthenticationError(
            detail="Invalid authentication token",
            error_code="INVALID_TOKEN",
        ) from exc
