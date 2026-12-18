"""Pydantic schemas for CRM call logs."""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.core.enums import CallStatus, CallType
from app.utils.validators import sanitize_string


class CallLogCreate(BaseModel):
    """Input payload for logging a telecaller or consultation call."""

    customer_id: uuid.UUID
    case_id: uuid.UUID | None = None
    call_type: CallType
    call_start_time: datetime
    call_end_time: datetime | None = None
    duration: int | None = Field(default=None, ge=0)
    call_status: CallStatus
    call_summary: str = Field(min_length=2, max_length=4000)
    customer_response: str | None = Field(default=None, max_length=4000)
    optional_recording_reference: str | None = Field(default=None, max_length=512)

    @field_validator("call_summary")
    @classmethod
    def clean_summary(cls, value: str) -> str:
        return sanitize_string(value, max_length=4000, allow_newlines=True)

    @field_validator("customer_response")
    @classmethod
    def clean_response(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return sanitize_string(value, max_length=4000, allow_newlines=True)

    @model_validator(mode="after")
    def validate_times(self) -> "CallLogCreate":
        if self.call_end_time is not None and self.call_end_time < self.call_start_time:
            raise ValueError("call_end_time cannot be earlier than call_start_time")
        if self.duration is None and self.call_end_time is not None:
            self.duration = max(
                0, int((self.call_end_time - self.call_start_time).total_seconds())
            )
        return self


class CallLogResponse(BaseModel):
    """Serialized call log record."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    customer_id: uuid.UUID
    case_id: uuid.UUID | None = None
    employee_id: uuid.UUID
    call_type: CallType
    call_start_time: datetime
    call_end_time: datetime | None = None
    duration: int | None = None
    call_status: CallStatus
    call_summary: str
    customer_response: str | None = None
    optional_recording_reference: str | None = None
    created_at: datetime
