"""Pydantic schemas for customers, documents, consents, and profile corrections."""

import uuid
from datetime import date, datetime, time
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.core.enums import BirthTimeAccuracy, ConsentType, DocumentType
from app.modules.birth_profiles.schemas import BirthProfileResponse
from app.modules.customer_problems.schemas import CustomerProblemResponse
from app.utils.validators import (
    format_birth_datetimes,
    sanitize_string,
    validate_birth_time,
    validate_coordinates,
    validate_date_of_birth,
    validate_email,
    validate_mobile_number,
)


class CustomerCreate(BaseModel):
    """Input payload for creating a customer master record."""

    full_name: str = Field(min_length=2, max_length=150)
    mobile_number: str = Field(min_length=10, max_length=20)
    alternate_mobile_number: str | None = Field(default=None, max_length=20)
    email: str | None = Field(default=None, max_length=254)

    date_of_birth: date | None = None
    birth_time: time | None = None
    birth_time_accuracy: BirthTimeAccuracy = BirthTimeAccuracy.UNKNOWN
    birth_time_precision: str | None = Field(default=None, max_length=64)
    birth_place: str | None = Field(default=None, max_length=255)
    village: str | None = Field(default=None, max_length=120)
    tehsil: str | None = Field(default=None, max_length=120)
    district: str | None = Field(default=None, max_length=120)
    city: str | None = Field(default=None, max_length=120)
    state: str | None = Field(default=None, max_length=120)
    country: str | None = Field(default=None, max_length=120)
    latitude: float | None = None
    longitude: float | None = None
    iana_timezone: str | None = Field(default=None, max_length=64)

    current_location: str | None = Field(default=None, max_length=255)
    preferred_language: str = Field(default="en", max_length=32)
    gender: str | None = Field(default=None, max_length=32)
    marital_status: str | None = Field(default=None, max_length=32)
    occupation: str | None = Field(default=None, max_length=120)
    education: str | None = Field(default=None, max_length=120)
    customer_notes: str | None = Field(default=None, max_length=5000)
    allow_duplicate: bool = False

    @field_validator("full_name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        return sanitize_string(value, max_length=150, allow_newlines=False)

    @field_validator("mobile_number")
    @classmethod
    def check_mobile(cls, value: str) -> str:
        return validate_mobile_number(value)

    @field_validator("alternate_mobile_number")
    @classmethod
    def check_alt_mobile(cls, value: str | None) -> str | None:
        if value is None or not value.strip():
            return None
        return validate_mobile_number(value)

    @field_validator("email")
    @classmethod
    def check_email(cls, value: str | None) -> str | None:
        if value is None or not value.strip():
            return None
        return validate_email(value)

    @field_validator("date_of_birth", mode="before")
    @classmethod
    def check_dob(cls, value: date | str | None) -> date | None:
        if value is None or value == "":
            return None
        return validate_date_of_birth(value)

    @field_validator("birth_time", mode="before")
    @classmethod
    def check_time(cls, value: time | str | None) -> time | None:
        if value is None or value == "":
            return None
        return validate_birth_time(value)

    @field_validator("iana_timezone")
    @classmethod
    def check_tz(cls, value: str | None) -> str | None:
        if value is None or not value.strip():
            return None
        tz = value.strip()
        try:
            ZoneInfo(tz)
        except ZoneInfoNotFoundError as exc:
            raise ValueError(f"Unknown IANA timezone: {tz}") from exc
        return tz

    @model_validator(mode="after")
    def validate_coords_pair(self) -> "CustomerCreate":
        if (self.latitude is None) != (self.longitude is None):
            raise ValueError("Both latitude and longitude must be provided together")
        if self.latitude is not None and self.longitude is not None:
            self.latitude, self.longitude = validate_coordinates(
                self.latitude, self.longitude
            )
        return self


class CustomerUpdate(BaseModel):
    """Partial update payload for correcting customer master details."""

    full_name: str | None = Field(default=None, min_length=2, max_length=150)
    mobile_number: str | None = Field(default=None, min_length=10, max_length=20)
    alternate_mobile_number: str | None = Field(default=None, max_length=20)
    email: str | None = Field(default=None, max_length=254)
    date_of_birth: date | None = None
    birth_time: time | None = None
    birth_time_accuracy: BirthTimeAccuracy | None = None
    birth_time_precision: str | None = Field(default=None, max_length=64)
    birth_place: str | None = Field(default=None, max_length=255)
    village: str | None = Field(default=None, max_length=120)
    tehsil: str | None = Field(default=None, max_length=120)
    district: str | None = Field(default=None, max_length=120)
    city: str | None = Field(default=None, max_length=120)
    state: str | None = Field(default=None, max_length=120)
    country: str | None = Field(default=None, max_length=120)
    latitude: float | None = None
    longitude: float | None = None
    iana_timezone: str | None = Field(default=None, max_length=64)
    current_location: str | None = Field(default=None, max_length=255)
    preferred_language: str | None = Field(default=None, max_length=32)
    gender: str | None = Field(default=None, max_length=32)
    marital_status: str | None = Field(default=None, max_length=32)
    occupation: str | None = Field(default=None, max_length=120)
    education: str | None = Field(default=None, max_length=120)
    customer_notes: str | None = Field(default=None, max_length=5000)
    correction_reason: str | None = Field(default=None, max_length=500)

    @field_validator("full_name")
    @classmethod
    def clean_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return sanitize_string(value, max_length=150, allow_newlines=False)

    @field_validator("mobile_number")
    @classmethod
    def check_mobile(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return validate_mobile_number(value)

    @field_validator("alternate_mobile_number")
    @classmethod
    def check_alt_mobile(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if not value.strip():
            return None
        return validate_mobile_number(value)

    @field_validator("email")
    @classmethod
    def check_email(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if not value.strip():
            return None
        return validate_email(value)

    @field_validator("date_of_birth", mode="before")
    @classmethod
    def check_dob(cls, value: date | str | None) -> date | None:
        if value is None or value == "":
            return None
        return validate_date_of_birth(value)

    @field_validator("birth_time", mode="before")
    @classmethod
    def check_time(cls, value: time | str | None) -> time | None:
        if value is None or value == "":
            return None
        return validate_birth_time(value)

    @field_validator("iana_timezone")
    @classmethod
    def check_tz(cls, value: str | None) -> str | None:
        if value is None or not value.strip():
            return None
        tz = value.strip()
        try:
            ZoneInfo(tz)
        except ZoneInfoNotFoundError as exc:
            raise ValueError(f"Unknown IANA timezone: {tz}") from exc
        return tz

    @model_validator(mode="after")
    def validate_coords_pair(self) -> "CustomerUpdate":
        if (self.latitude is None) != (self.longitude is None):
            raise ValueError("Both latitude and longitude must be provided together")
        if self.latitude is not None and self.longitude is not None:
            self.latitude, self.longitude = validate_coordinates(
                self.latitude, self.longitude
            )
        return self


class CustomerResponse(BaseModel):
    """Serialized customer master record."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    customer_code: str
    full_name: str
    mobile_number: str
    alternate_mobile_number: str | None = None
    email: str | None = None
    date_of_birth: date | None = None
    birth_time: time | None = None
    birth_time_accuracy: BirthTimeAccuracy
    birth_time_precision: str | None = None
    birth_place: str | None = None
    village: str | None = None
    tehsil: str | None = None
    district: str | None = None
    city: str | None = None
    state: str | None = None
    country: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    iana_timezone: str | None = None
    utc_birth_datetime: datetime | None = None
    local_birth_datetime: str | None = None
    utc_offset_label: str | None = None
    current_location: str | None = None
    preferred_language: str
    gender: str | None = None
    marital_status: str | None = None
    occupation: str | None = None
    education: str | None = None
    customer_notes: str | None = None
    created_by: uuid.UUID
    assigned_astrologer_id: uuid.UUID | None = None
    created_at: datetime
    updated_at: datetime

    @model_validator(mode="after")
    def attach_formatted_datetimes(self) -> "CustomerResponse":
        if self.local_birth_datetime is None:
            fmt = format_birth_datetimes(self.date_of_birth, self.birth_time, self.iana_timezone)
            self.local_birth_datetime = fmt["local_birth_datetime"]
            self.utc_offset_label = fmt["utc_offset_label"]
        return self


class CustomerConsentCreate(BaseModel):
    """Record explicit customer consent for a specific purpose."""

    consent_type: ConsentType
    granted: bool = True
    consent_text_version: str = Field(default="v1.0", max_length=32)
    notes: str | None = Field(default=None, max_length=1000)


class CustomerConsentResponse(BaseModel):
    """Serialized customer consent record."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    customer_id: uuid.UUID
    consent_type: ConsentType
    granted: bool
    consent_text_version: str
    captured_by: uuid.UUID
    ip_address: str | None = None
    notes: str | None = None
    granted_at: datetime
    revoked_at: datetime | None = None


class CustomerDocumentResponse(BaseModel):
    """Serialized customer document/image upload metadata."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    customer_id: uuid.UUID
    case_id: uuid.UUID | None = None
    document_type: DocumentType
    dominant_hand: str | None = None
    file_name: str
    content_type: str
    file_size_bytes: int
    storage_key: str
    sha256_checksum: str
    width: int | None = None
    height: int | None = None
    uploaded_by: uuid.UUID
    notes: str | None = None
    created_at: datetime


class ProfileCorrectionResponse(BaseModel):
    """Serialized field-level customer profile correction log."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    customer_id: uuid.UUID
    changed_by: uuid.UUID
    field_name: str
    old_value: str | None = None
    new_value: str | None = None
    reason: str | None = None
    created_at: datetime


class CustomerHistoryResponse(BaseModel):
    """Consolidated customer history across profiles, consents, problems, and corrections."""

    customer: CustomerResponse
    birth_profiles: list[BirthProfileResponse]
    consents: list[CustomerConsentResponse]
    problems: list[CustomerProblemResponse]
    documents: list[CustomerDocumentResponse]
    profile_corrections: list[ProfileCorrectionResponse]
    case_ids: list[uuid.UUID]
    call_count: int
    follow_up_count: int
