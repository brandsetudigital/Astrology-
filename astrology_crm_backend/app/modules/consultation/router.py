"""REST API routes for Astrologer Review, Approval, Consultation Notes, and Completion."""

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import require_any_staff, require_astrologer
from app.core.enums import ReviewStatus
from app.modules.consultation.service import (
    approve_case_consultation,
    complete_case_consultation,
    generate_consultation_script_for_case,
    get_latest_consultation_script,
    patch_consultation_script,
    record_consultation_note,
    submit_astrologer_review,
)
from app.modules.users.models import User

router = APIRouter(tags=["Astrologer Review & Consultation"])


class ReviewRequest(BaseModel):
    decision: ReviewStatus
    analysis_id: uuid.UUID | None = None
    manual_corrections: dict[str, Any] | None = None
    review_notes: str | None = Field(default=None, max_length=2000)


class ApproveRequest(BaseModel):
    analysis_id: uuid.UUID | None = None
    approve_draft_remedies: bool = True
    review_notes: str | None = Field(default=None, max_length=2000)


class ConsultationRequest(BaseModel):
    summary_notes: str = Field(min_length=5, max_length=5000)
    language: str = Field(default="hinglish", pattern="^(en|hi|hinglish|english|hindi)$")
    customer_feedback: str | None = Field(default=None, max_length=2000)
    action_items: list[str] | None = None
    consultation_duration_minutes: int | None = Field(default=None, ge=1, le=300)


class CompleteRequest(BaseModel):
    completion_notes: str | None = Field(default=None, max_length=1000)


class ConsultationScriptGenerateRequest(BaseModel):
    language: str | None = Field(default=None, pattern="^(en|hi|hinglish|english|hindi)$")


class ConsultationScriptPatchRequest(BaseModel):
    situation_summary: str | None = Field(default=None, max_length=5000)
    customer_friendly_script: str | None = Field(default=None, max_length=8000)
    follow_up_points: list[str] | None = None
    approve: bool = False


@router.post("/cases/{case_id}/review")
async def review_case_analysis_endpoint(
    case_id: uuid.UUID,
    payload: ReviewRequest,
    request: Request,
    current_user: Annotated[User, Depends(require_astrologer)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """Review and optionally submit manual text corrections while preserving original AI results."""
    client_ip = request.client.host if request.client else None
    return await submit_astrologer_review(
        db,
        case_id=case_id,
        actor=current_user,
        decision=payload.decision,
        analysis_id=payload.analysis_id,
        manual_corrections=payload.manual_corrections,
        review_notes=payload.review_notes,
        ip_address=client_ip,
    )


@router.post("/cases/{case_id}/approve")
async def approve_case_endpoint(
    case_id: uuid.UUID,
    request: Request,
    current_user: Annotated[User, Depends(require_astrologer)],
    db: Annotated[AsyncSession, Depends(get_db)],
    payload: ApproveRequest | None = None,
) -> dict[str, Any]:
    """Approve combined analysis and eligible remedies for customer communication (Astrologer only)."""
    req = payload or ApproveRequest()
    client_ip = request.client.host if request.client else None
    return await approve_case_consultation(
        db,
        case_id=case_id,
        actor=current_user,
        analysis_id=req.analysis_id,
        approve_draft_remedies=req.approve_draft_remedies,
        review_notes=req.review_notes,
        ip_address=client_ip,
    )


@router.post("/cases/{case_id}/consultation")
async def record_consultation_endpoint(
    case_id: uuid.UUID,
    payload: ConsultationRequest,
    current_user: Annotated[User, Depends(require_astrologer)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """Record Astrologer consultation notes and customer discussion summary."""
    return await record_consultation_note(
        db,
        case_id=case_id,
        actor=current_user,
        summary_notes=payload.summary_notes,
        language=payload.language,
        customer_feedback=payload.customer_feedback,
        action_items=payload.action_items,
        duration_minutes=payload.consultation_duration_minutes,
    )


@router.post("/cases/{case_id}/complete")
async def complete_consultation_endpoint(
    case_id: uuid.UUID,
    request: Request,
    current_user: Annotated[User, Depends(require_astrologer)],
    db: Annotated[AsyncSession, Depends(get_db)],
    payload: CompleteRequest | None = None,
) -> dict[str, Any]:
    """Mark an approved case consultation as completed (Astrologer only)."""
    req = payload or CompleteRequest()
    client_ip = request.client.host if request.client else None
    return await complete_case_consultation(
        db,
        case_id=case_id,
        actor=current_user,
        completion_notes=req.completion_notes,
        ip_address=client_ip,
    )


@router.post("/cases/{case_id}/consultation-script/generate")
async def generate_consultation_script_endpoint(
    case_id: uuid.UUID,
    request: Request,
    current_user: Annotated[User, Depends(require_astrologer)],
    db: Annotated[AsyncSession, Depends(get_db)],
    payload: ConsultationScriptGenerateRequest | None = None,
) -> dict[str, Any]:
    """Generate an Internal Astrologer Consultation Assistant briefing & customer script (DRAFT)."""
    req = payload or ConsultationScriptGenerateRequest()
    client_ip = request.client.host if request.client else None
    return await generate_consultation_script_for_case(
        db,
        case_id=case_id,
        actor=current_user,
        language=req.language,
        ip_address=client_ip,
    )


@router.get("/cases/{case_id}/consultation-script")
async def get_consultation_script_endpoint(
    case_id: uuid.UUID,
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """Fetch the latest Consultation Assistant script for an authorized case."""
    return await get_latest_consultation_script(db, case_id=case_id, actor=current_user)


@router.patch("/cases/{case_id}/consultation-script")
async def update_consultation_script_endpoint(
    case_id: uuid.UUID,
    payload: ConsultationScriptPatchRequest,
    request: Request,
    current_user: Annotated[User, Depends(require_astrologer)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """Edit or approve the Consultation Assistant script (Astrologer only)."""
    client_ip = request.client.host if request.client else None
    return await patch_consultation_script(
        db,
        case_id=case_id,
        actor=current_user,
        situation_summary=payload.situation_summary,
        customer_friendly_script=payload.customer_friendly_script,
        follow_up_points=payload.follow_up_points,
        approve=payload.approve,
        ip_address=client_ip,
    )
