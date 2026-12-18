"""Authentication REST API router."""

from typing import Annotated

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.modules.auth.schemas import (
    ChangePasswordRequest,
    LoginRequest,
    LogoutRequest,
    MessageResponse,
    RefreshTokenRequest,
    TokenResponse,
)
from app.modules.auth.service import (
    authenticate_user,
    change_user_password,
    logout_user,
    rotate_refresh_token,
)
from app.modules.users.models import User
from app.modules.users.schemas import UserResponse

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/login", response_model=TokenResponse)
async def login(
    payload: LoginRequest,
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> TokenResponse:
    """Authenticate a TELECALLER or ASTROLOGER staff user."""
    client_ip = request.client.host if request.client else None
    user_agent = request.headers.get("User-Agent")
    return await authenticate_user(
        db,
        email=payload.email,
        password=payload.password,
        ip_address=client_ip,
        user_agent=user_agent,
    )


@router.post("/refresh", response_model=TokenResponse)
async def refresh_tokens(
    payload: RefreshTokenRequest,
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> TokenResponse:
    """Rotate a valid refresh token for a fresh access/refresh token pair."""
    client_ip = request.client.host if request.client else None
    user_agent = request.headers.get("User-Agent")
    return await rotate_refresh_token(
        db,
        refresh_token=payload.refresh_token,
        ip_address=client_ip,
        user_agent=user_agent,
    )


@router.post("/logout", response_model=MessageResponse)
async def logout(
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    payload: LogoutRequest | None = None,
) -> MessageResponse:
    """Revoke refresh tokens and log out the authenticated staff user."""
    client_ip = request.client.host if request.client else None
    await logout_user(
        db,
        user_id=current_user.id,
        refresh_token=payload.refresh_token if payload else None,
        ip_address=client_ip,
    )
    return MessageResponse(message="Logged out successfully")


@router.post("/change-password", response_model=MessageResponse)
async def change_password(
    payload: ChangePasswordRequest,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> MessageResponse:
    """Change password for the currently authenticated staff user."""
    client_ip = request.client.host if request.client else None
    await change_user_password(
        db,
        user=current_user,
        current_password=payload.current_password,
        new_password=payload.new_password,
        ip_address=client_ip,
    )
    return MessageResponse(message="Password changed successfully")


@router.get("/me", response_model=UserResponse)
async def get_me(
    current_user: Annotated[User, Depends(get_current_user)],
) -> UserResponse:
    """Return profile information for the currently authenticated staff user."""
    return UserResponse.model_validate(current_user)
