"""Pydantic schemas for internal staff users."""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.enums import UserRole
from app.utils.validators import sanitize_string, validate_email, validate_mobile_number


class UserResponse(BaseModel):
    """Public representation of an internal staff user (never exposes password_hash)."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    employee_code: str
    full_name: str
    email: str
    mobile: str
    role: UserRole
    is_active: bool
    last_login: datetime | None = None
    created_at: datetime
    updated_at: datetime


class AstrologerSummaryResponse(BaseModel):
    """Astrologer listing record used by telecallers during case assignment."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    employee_code: str
    full_name: str
    email: str
    role: UserRole
    is_active: bool
    active_case_count: int = 0


class StaffCreate(BaseModel):
    """Internal schema used only by controlled staff provisioning CLI."""

    employee_code: str = Field(min_length=2, max_length=32)
    full_name: str = Field(min_length=2, max_length=150)
    email: str = Field(max_length=254)
    mobile: str = Field(min_length=10, max_length=20)
    password: str = Field(min_length=8, max_length=128)
    role: UserRole
    is_active: bool = True

    @field_validator("employee_code")
    @classmethod
    def clean_employee_code(cls, value: str) -> str:
        return sanitize_string(value, max_length=32, allow_newlines=False).upper()

    @field_validator("full_name")
    @classmethod
    def clean_full_name(cls, value: str) -> str:
        return sanitize_string(value, max_length=150, allow_newlines=False)

    @field_validator("email")
    @classmethod
    def check_email(cls, value: str) -> str:
        return validate_email(value)

    @field_validator("mobile")
    @classmethod
    def check_mobile(cls, value: str) -> str:
        return validate_mobile_number(value)
