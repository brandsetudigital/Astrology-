"""FastAPI dependencies for authentication, RBAC authorization, and pagination."""

import uuid
from typing import Annotated, Any

from fastapi import Depends, Query
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import Uuid, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.enums import UserRole
from app.core.exceptions import AuthenticationError, AuthorizationError
from app.core.security import decode_token

bearer_scheme = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> Any:
    """Validate Bearer access token and return the active User record."""
    if credentials is None or not credentials.credentials:
        raise AuthenticationError(
            detail="Authentication credentials were not provided",
            error_code="MISSING_CREDENTIALS",
        )

    payload = decode_token(credentials.credentials)
    if payload.type != "access":
        raise AuthenticationError(
            detail="Invalid token type; access token required",
            error_code="INVALID_TOKEN_TYPE",
        )

    # Lazy import avoids circular dependencies before ORM models are loaded.
    from app.modules.users.models import User

    lookup_id: uuid.UUID | str = payload.sub
    id_column_type = getattr(User.id, "type", None)
    if isinstance(id_column_type, Uuid):
        try:
            lookup_id = uuid.UUID(payload.sub)
        except ValueError as exc:
            raise AuthenticationError(
                detail="Invalid token subject identifier",
                error_code="INVALID_TOKEN",
            ) from exc

    result = await db.execute(select(User).where(User.id == lookup_id))
    user = result.scalar_one_or_none()
    if user is None:
        raise AuthenticationError(
            detail="User account not found",
            error_code="USER_NOT_FOUND",
        )

    if not getattr(user, "is_active", False):
        raise AuthenticationError(
            detail="User account is inactive",
            error_code="INACTIVE_USER",
        )

    return user


class RoleChecker:
    """FastAPI dependency callable enforcing role-based access control."""

    def __init__(self, *roles: UserRole) -> None:
        if not roles:
            raise ValueError("At least one allowed role must be provided")
        self.allowed_roles: tuple[UserRole, ...] = roles

    def __call__(
        self,
        current_user: Annotated[Any, Depends(get_current_user)],
    ) -> Any:
        user_role = getattr(current_user, "role", None)
        normalized_role = (
            user_role.value if isinstance(user_role, UserRole) else str(user_role)
        )
        allowed_values = {role.value for role in self.allowed_roles}

        if normalized_role not in allowed_values:
            raise AuthorizationError(
                detail="You do not have permission to access this resource",
                details={"required_roles": sorted(allowed_values)},
            )
        return current_user


def require_role(*roles: UserRole) -> RoleChecker:
    """Create a role enforcement dependency for the specified UserRole values."""
    return RoleChecker(*roles)


require_telecaller: RoleChecker = require_role(
    UserRole.TELECALLER, UserRole.SUPER_ADMIN
)
require_astrologer: RoleChecker = require_role(
    UserRole.ASTROLOGER, UserRole.SUPER_ADMIN
)
require_any_staff: RoleChecker = require_role(
    UserRole.TELECALLER, UserRole.ASTROLOGER, UserRole.SUPER_ADMIN
)
require_super_admin: RoleChecker = require_role(UserRole.SUPER_ADMIN)


class PaginationParams:
    """Standard query parameters for paginated list endpoints."""

    def __init__(
        self,
        page: Annotated[
            int, Query(ge=1, description="Page number (1-indexed)")
        ] = 1,
        page_size: Annotated[
            int, Query(ge=1, le=100, description="Number of items per page (1-100)")
        ] = 20,
    ) -> None:
        if page < 1:
            raise ValueError("page must be greater than or equal to 1")
        if not 1 <= page_size <= 100:
            raise ValueError("page_size must be between 1 and 100")
        self.page = page
        self.page_size = page_size

    @property
    def offset(self) -> int:
        """Zero-based SQL OFFSET derived from page and page_size."""
        return (self.page - 1) * self.page_size

    @property
    def limit(self) -> int:
        """SQL LIMIT equal to page_size."""
        return self.page_size
