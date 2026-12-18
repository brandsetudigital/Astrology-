"""Pydantic schemas for staff authentication endpoints."""

from pydantic import BaseModel, Field, field_validator

from app.modules.users.schemas import UserResponse
from app.utils.validators import validate_email


class LoginRequest(BaseModel):
    """Staff login credentials payload."""

    email: str = Field(max_length=254)
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def check_email(cls, value: str) -> str:
        return validate_email(value)


class RefreshTokenRequest(BaseModel):
    """Refresh token rotation payload."""

    refresh_token: str = Field(min_length=10)


class LogoutRequest(BaseModel):
    """Optional refresh token to revoke during logout."""

    refresh_token: str | None = None


class ChangePasswordRequest(BaseModel):
    """Authenticated user password update payload."""

    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


class TokenResponse(BaseModel):
    """JWT token pair and authenticated staff profile."""

    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserResponse


class MessageResponse(BaseModel):
    """Standard simple status message response."""

    success: bool = True
    message: str
