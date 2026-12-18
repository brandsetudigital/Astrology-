"""Pydantic schemas for consultation cases, assignments, and status transitions."""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.enums import CasePriority, CaseStatus
from app.utils.validators import sanitize_string


class CaseCreate(BaseModel):
    """Input payload for creating a customer consultation case."""

    customer_id: uuid.UUID
    case_type: str = Field(default="general_consultation", min_length=2, max_length=64)
    priority: CasePriority = CasePriority.MEDIUM
    consultation_language: str = Field(default="en", min_length=2, max_length=32)
    problem_summary: str | None = Field(default=None, max_length=4000)
    assigned_astrologer_id: uuid.UUID | None = None

    @field_validator("case_type")
    @classmethod
    def clean_case_type(cls, value: str) -> str:
        return sanitize_string(value, max_length=64, allow_newlines=False)

    @field_validator("problem_summary")
    @classmethod
    def clean_summary(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return sanitize_string(value, max_length=4000, allow_newlines=True)


class CaseAssignRequest(BaseModel):
    """Assign or reassign a case to an active Astrologer."""

    astrologer_id: uuid.UUID
    assignment_reason: str | None = Field(default=None, max_length=1000)


class CaseStatusUpdateRequest(BaseModel):
    """Request a validated case status transition."""

    case_status: CaseStatus
    reason: str | None = Field(default=None, max_length=1000)


class CaseResponse(BaseModel):
    """Serialized consultation case record."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    case_number: str
    customer_id: uuid.UUID
    telecaller_id: uuid.UUID
    assigned_astrologer_id: uuid.UUID | None = None
    case_type: str
    priority: CasePriority
    consultation_language: str
    case_status: CaseStatus
    problem_summary: str | None = None
    assigned_at: datetime | None = None
    analysis_started_at: datetime | None = None
    analysis_completed_at: datetime | None = None
    reviewed_at: datetime | None = None
    consultation_completed_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class CaseStatusHistoryResponse(BaseModel):
    """Serialized case status transition record."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    case_id: uuid.UUID
    from_status: CaseStatus | None = None
    to_status: CaseStatus
    changed_by: uuid.UUID
    reason: str | None = None
    created_at: datetime


class CaseAssignmentResponse(BaseModel):
    """Serialized case assignment history record."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    case_id: uuid.UUID
    astrologer_id: uuid.UUID
    assigned_by: uuid.UUID
    previous_astrologer_id: uuid.UUID | None = None
    assignment_reason: str | None = None
    is_active: bool
    assigned_at: datetime
    unassigned_at: datetime | None = None


class CaseHistoryResponse(BaseModel):
    """Combined status transition and assignment history for a case."""

    case_id: uuid.UUID
    case_number: str
    current_status: CaseStatus
    status_history: list[CaseStatusHistoryResponse]
    assignments: list[CaseAssignmentResponse]
