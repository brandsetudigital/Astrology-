"""Pydantic schemas for normalized, versioned customer birth profiles."""

import uuid
from datetime import date, datetime, time
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.core.enums import BirthTimeAccuracy
from app.utils.validators import (
    format_birth_datetimes,
    sanitize_string,
    validate_birth_time,
    validate_coordinates,
    validate_date_of_birth,
)


class BirthProfileCreate(BaseModel):
    """Input payload for creating/updating a customer's versioned birth profile."""

    date_of_birth: date
    birth_time: time | None = None
    birth_time_accuracy: BirthTimeAccuracy = BirthTimeAccuracy.UNKNOWN
    birth_time_precision: str | None = Field(default=None, max_length=64)
    birth_place: str = Field(min_length=2, max_length=255)
    village: str | None = Field(default=None, max_length=120)
    tehsil: str | None = Field(default=None, max_length=120)
    district: str | None = Field(default=None, max_length=120)
    city: str | None = Field(default=None, max_length=120)
    state: str | None = Field(default=None, max_length=120)
    country: str | None = Field(default=None, max_length=120)
    latitude: float
    longitude: float
    iana_timezone: str = Field(min_length=2, max_length=64)
    correction_reason: str | None = Field(default=None, max_length=500)

    @field_validator("date_of_birth", mode="before")
    @classmethod
    def check_dob(cls, value: date | str) -> date:
        return validate_date_of_birth(value)

    @field_validator("birth_time", mode="before")
    @classmethod
    def check_birth_time(cls, value: time | str | None) -> time | None:
        if value is None or value == "":
            return None
        return validate_birth_time(value)

    @field_validator("birth_place")
    @classmethod
    def clean_birth_place(cls, value: str) -> str:
        return sanitize_string(value, max_length=255, allow_newlines=False)

    @field_validator("iana_timezone")
    @classmethod
    def check_iana_timezone(cls, value: str) -> str:
        tz = value.strip()
        try:
            ZoneInfo(tz)
        except ZoneInfoNotFoundError as exc:
            raise ValueError(f"Unknown IANA timezone: {tz}") from exc
        return tz

    @model_validator(mode="after")
    def validate_geo_and_time(self) -> "BirthProfileCreate":
        lat, lon = validate_coordinates(self.latitude, self.longitude)
        self.latitude = lat
        self.longitude = lon
        if self.birth_time is None and self.birth_time_accuracy == BirthTimeAccuracy.EXACT:
            raise ValueError(
                "birth_time is required when birth_time_accuracy is 'exact'"
            )
        return self


class BirthProfileResponse(BaseModel):
    """Serialized birth profile response."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    customer_id: uuid.UUID
    version: int
    is_current: bool
    date_of_birth: date
    birth_time: time | None = None
    birth_time_accuracy: BirthTimeAccuracy
    birth_time_precision: str | None = None
    birth_place: str
    village: str | None = None
    tehsil: str | None = None
    district: str | None = None
    city: str | None = None
    state: str | None = None
    country: str | None = None
    latitude: float
    longitude: float
    iana_timezone: str
    utc_birth_datetime: datetime | None = None
    local_birth_datetime: str | None = None
    utc_offset_label: str | None = None
    correction_reason: str | None = None
    recorded_by: uuid.UUID
    created_at: datetime

    @model_validator(mode="after")
    def attach_formatted_datetimes(self) -> "BirthProfileResponse":
        if self.local_birth_datetime is None:
            fmt = format_birth_datetimes(self.date_of_birth, self.birth_time, self.iana_timezone)
            self.local_birth_datetime = fmt["local_birth_datetime"]
            self.utc_offset_label = fmt["utc_offset_label"]
        return self
