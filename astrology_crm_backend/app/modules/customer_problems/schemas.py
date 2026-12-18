"""Pydantic schemas for customer-reported problems and consultation questions."""

import uuid
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.enums import CasePriority, ProblemCategory, ProblemStatus
from app.utils.validators import sanitize_string


class CustomerProblemCreate(BaseModel):
    """Create a customer-reported factual problem and question."""

    case_id: uuid.UUID | None = None
    category: ProblemCategory
    problem_title: str = Field(min_length=2, max_length=200)
    detailed_description: str = Field(min_length=5, max_length=5000)
    problem_start_date: date | None = None
    customer_question: str = Field(min_length=3, max_length=2000)
    priority: CasePriority = CasePriority.MEDIUM

    @field_validator("problem_title")
    @classmethod
    def clean_title(cls, value: str) -> str:
        return sanitize_string(value, max_length=200, allow_newlines=False)

    @field_validator("detailed_description")
    @classmethod
    def clean_description(cls, value: str) -> str:
        return sanitize_string(value, max_length=5000, allow_newlines=True)

    @field_validator("customer_question")
    @classmethod
    def clean_question(cls, value: str) -> str:
        return sanitize_string(value, max_length=2000, allow_newlines=True)


class CustomerProblemResponse(BaseModel):
    """Serialized customer problem response."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    customer_id: uuid.UUID
    case_id: uuid.UUID | None = None
    category: ProblemCategory
    problem_title: str
    detailed_description: str
    problem_start_date: date | None = None
    customer_question: str
    priority: CasePriority
    recorded_by: uuid.UUID
    status: ProblemStatus
    created_at: datetime
