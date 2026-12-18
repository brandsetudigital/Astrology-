"""REST API endpoints for Personalized Remedies Engine and Astrologer Remedy Review."""

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import require_any_staff, require_astrologer
from app.core.enums import ReviewStatus
from app.modules.remedies.models import CustomerRemedy
from app.modules.remedies.service import (
    evaluate_eligible_remedies,
    generate_remedies_for_case,
    review_case_remedy,
)
from app.modules.users.models import User
from app.modules.vedic.engine import run_vedic_module
from app.modules.vedic.schemas import DirectAstrologyRequest
from app.modules.vedic.service import resolve_birth_input
from app.utils.access import ensure_case_access

router = APIRouter(tags=["Personalized Remedies"])


class DirectRemedyRequest(DirectAstrologyRequest):
    problem_categories: list[str] = Field(default_factory=lambda: ["general_life_analysis"])
    language: str = Field(default="en", pattern="^(en|hi|hinglish|english|hindi)$")


class GenerateCaseRemediesRequest(BaseModel):
    language: str | None = Field(default=None, pattern="^(en|hi|hinglish|english|hindi)$")
    limit: int = Field(default=6, ge=1, le=12)


class RemedyPatchRequest(BaseModel):
    approval_status: ReviewStatus | None = None
    instructions: str | None = None
    precautions: str | None = None
    review_notes: str | None = None


class RemedyDecisionRequest(BaseModel):
    instructions: str | None = None
    precautions: str | None = None
    review_notes: str | None = Field(default=None, max_length=2000)


def _serialize_customer_remedy(row: CustomerRemedy) -> dict[str, Any]:
    return {
        "id": str(row.id),
        "case_id": str(row.case_id),
        "remedy_code": row.remedy_code,
        "remedy_name": row.remedy_name,
        "remedy_type": row.remedy_type,
        "astrology_system": row.astrology_system,
        "related_planet_or_rule": row.related_planet_or_rule,
        "reason_for_selection": row.reason_for_selection,
        "traditional_purpose": row.traditional_purpose,
        "instructions": row.instructions,
        "mantra_text": row.mantra_text,
        "repetition_count": row.repetition_count,
        "estimated_cost": row.estimated_cost,
        "verification_status": row.verification_status,
        "materials": row.materials,
        "day_and_time": row.day_and_time,
        "duration": row.duration,
        "precautions": row.precautions,
        "alternative_remedy": row.alternative_remedy,
        "source_reference": row.source_reference,
        "conflicts_detected": row.conflicts_detected or [],
        "approval_status": row.approval_status.value,
        "reviewed_by": str(row.reviewed_by) if row.reviewed_by else None,
        "review_notes": row.review_notes,
        "reviewed_at": row.reviewed_at.isoformat() if row.reviewed_at else None,
    }


@router.post("/astrology/remedies")
async def evaluate_direct_remedies(
    payload: DirectRemedyRequest,
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """Evaluate eligible traditional remedies from verified catalog (always DRAFT until Astrologer review)."""
    birth_input, _, _ = await resolve_birth_input(db, payload, current_user)
    vedic = run_vedic_module(birth_input, transit_utc=payload.target_datetime)
    remedies = await evaluate_eligible_remedies(
        db,
        module_results={"vedic": vedic.model_dump(mode="json")},
        problem_categories=payload.problem_categories,
        language=payload.language,
    )
    await db.commit()
    return {"remedies": remedies, "review_required": True}


@router.post("/cases/{case_id}/generate-remedies")
@router.post("/cases/{case_id}/remedies/generate")
async def generate_case_remedies_endpoint(
    case_id: uuid.UUID,
    request: Request,
    current_user: Annotated[User, Depends(require_astrologer)],
    db: Annotated[AsyncSession, Depends(get_db)],
    payload: GenerateCaseRemediesRequest | None = None,
) -> dict[str, Any]:
    """Generate personalized traditional remedies for an assigned case (Astrologer only)."""
    req = payload or GenerateCaseRemediesRequest()
    client_ip = request.client.host if request.client else None
    rows = await generate_remedies_for_case(
        db,
        case_id=case_id,
        actor=current_user,
        language=req.language,
        limit=req.limit,
        ip_address=client_ip,
    )
    return {
        "case_id": str(case_id),
        "count": len(rows),
        "remedies": [_serialize_customer_remedy(r) for r in rows],
    }


@router.get("/cases/{case_id}/remedies")
async def list_case_remedies_endpoint(
    case_id: uuid.UUID,
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """List generated remedies for an authorized case."""
    case = await ensure_case_access(db, case_id, current_user)
    rows = (
        await db.execute(
            select(CustomerRemedy)
            .where(CustomerRemedy.case_id == case.id)
            .order_by(CustomerRemedy.created_at.desc())
        )
    ).scalars().all()
    return {
        "case_id": str(case.id),
        "remedies": [_serialize_customer_remedy(r) for r in rows],
    }


@router.patch("/cases/{case_id}/remedies/{remedy_id}")
async def review_case_remedy_endpoint(
    case_id: uuid.UUID,
    remedy_id: uuid.UUID,
    payload: RemedyPatchRequest,
    request: Request,
    current_user: Annotated[User, Depends(require_astrologer)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """Approve, reject, or refine a remedy recommendation for a case (Astrologer only)."""
    client_ip = request.client.host if request.client else None
    row = await review_case_remedy(
        db,
        case_id=case_id,
        remedy_id=remedy_id,
        actor=current_user,
        approval_status=payload.approval_status or ReviewStatus.UNDER_REVIEW,
        instructions=payload.instructions,
        precautions=payload.precautions,
        review_notes=payload.review_notes,
        ip_address=client_ip,
    )
    return _serialize_customer_remedy(row)


@router.post("/cases/{case_id}/remedies/{remedy_id}/approve")
async def approve_single_remedy_endpoint(
    case_id: uuid.UUID,
    remedy_id: uuid.UUID,
    request: Request,
    current_user: Annotated[User, Depends(require_astrologer)],
    db: Annotated[AsyncSession, Depends(get_db)],
    payload: RemedyDecisionRequest | None = None,
) -> dict[str, Any]:
    """Explicitly approve a single remedy for a case (Astrologer only)."""
    req = payload or RemedyDecisionRequest()
    client_ip = request.client.host if request.client else None
    row = await review_case_remedy(
        db,
        case_id=case_id,
        remedy_id=remedy_id,
        actor=current_user,
        approval_status=ReviewStatus.APPROVED,
        instructions=req.instructions,
        precautions=req.precautions,
        review_notes=req.review_notes or "Approved by Astrologer",
        ip_address=client_ip,
    )
    return _serialize_customer_remedy(row)


@router.post("/cases/{case_id}/remedies/{remedy_id}/reject")
async def reject_single_remedy_endpoint(
    case_id: uuid.UUID,
    remedy_id: uuid.UUID,
    request: Request,
    current_user: Annotated[User, Depends(require_astrologer)],
    db: Annotated[AsyncSession, Depends(get_db)],
    payload: RemedyDecisionRequest | None = None,
) -> dict[str, Any]:
    """Explicitly reject a single remedy for a case (Astrologer only)."""
    req = payload or RemedyDecisionRequest()
    client_ip = request.client.host if request.client else None
    row = await review_case_remedy(
        db,
        case_id=case_id,
        remedy_id=remedy_id,
        actor=current_user,
        approval_status=ReviewStatus.REJECTED,
        instructions=req.instructions,
        precautions=req.precautions,
        review_notes=req.review_notes or "Rejected by Astrologer",
        ip_address=client_ip,
    )
    return _serialize_customer_remedy(row)
