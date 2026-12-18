"""Pydantic schemas for customer follow-up scheduling and outcomes."""

import uuid
from datetime import date, datetime, time

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.enums import FollowUpStatus
from app.utils.validators import sanitize_string


class FollowUpCreate(BaseModel):
    """Input payload for scheduling a customer follow-up."""

    customer_id: uuid.UUID
    case_id: uuid.UUID | None = None
    assigned_employee_id: uuid.UUID | None = None
    follow_up_date: date
    follow_up_time: time | None = None
    reason: str = Field(min_length=2, max_length=2000)
    notes: str | None = Field(default=None, max_length=4000)

    @field_validator("reason")
    @classmethod
    def clean_reason(cls, value: str) -> str:
        return sanitize_string(value, max_length=2000, allow_newlines=True)

    @field_validator("notes")
    @classmethod
    def clean_notes(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return sanitize_string(value, max_length=4000, allow_newlines=True)


class FollowUpUpdate(BaseModel):
    """Partial update payload for follow-up status, rescheduling, or outcome."""

    follow_up_date: date | None = None
    follow_up_time: time | None = None
    notes: str | None = Field(default=None, max_length=4000)
    status: FollowUpStatus | None = None
    outcome: str | None = Field(default=None, max_length=4000)


class FollowUpResponse(BaseModel):
    """Serialized follow-up record."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    customer_id: uuid.UUID
    case_id: uuid.UUID | None = None
    assigned_employee_id: uuid.UUID
    created_by: uuid.UUID
    follow_up_date: date
    follow_up_time: time | None = None
    reason: str
    notes: str | None = None
    status: FollowUpStatus
    outcome: str | None = None
    created_at: datetime
    updated_at: datetime
