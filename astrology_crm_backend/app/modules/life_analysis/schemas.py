"""Pydantic request/response schemas for Sampoorna Jeevan Vishleshan Life Analysis APIs."""

import uuid
from datetime import date
from typing import Any, Literal

from pydantic import AwareDatetime, BaseModel, Field

from app.core.enums import ReviewStatus
from app.modules.vedic.schemas import OptionalMethodInputs


class GenerateLifeAnalysisRequest(BaseModel):
    language: str | None = Field(default=None, pattern="^(en|hi|hinglish|english|hindi)$")
    question: str | None = Field(default=None, max_length=2000)
    analysis_mode: str = Field(default="all_applicable")
    reference_datetime: AwareDatetime | None = None
    dasha_year_days: Literal[365.2425, 365.25] = 365.25
    method_inputs: OptionalMethodInputs | None = None


class ProblemAnalyzeRequest(BaseModel):
    language: str | None = Field(default=None, pattern="^(en|hi|hinglish|english|hindi)$")


class QuestionsAnalyzeRequest(BaseModel):
    questions: list[str] = Field(min_length=1, max_length=15)
    language: str | None = Field(default=None, pattern="^(en|hi|hinglish|english|hindi)$")
    analysis_mode: str = Field(default="all_applicable")


class ConfirmedPastEvent(BaseModel):
    occurred_on: date
    description: str = Field(min_length=1, max_length=1000)


class ReviewLifeAnalysisRequest(BaseModel):
    decision: ReviewStatus
    life_analysis_run_id: uuid.UUID | None = None
    manual_corrections: dict[str, Any] | None = None
    review_notes: str | None = Field(default=None, max_length=3000)
    confirmed_past_events: list[ConfirmedPastEvent] | None = Field(default=None, max_length=30)


class ApproveLifeAnalysisRequest(BaseModel):
    life_analysis_run_id: uuid.UUID | None = None
    approve_draft_remedies: bool = True
    review_notes: str | None = Field(default=None, max_length=3000)
