"""REST API router for Sampoorna Jeevan Vishleshan (Complete Life Analysis, Problems, Questions, Success)."""

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import require_any_staff, require_astrologer
from app.modules.life_analysis.schemas import (
    ApproveLifeAnalysisRequest,
    GenerateLifeAnalysisRequest,
    ProblemAnalyzeRequest,
    QuestionsAnalyzeRequest,
    ReviewLifeAnalysisRequest,
)
from app.modules.life_analysis.service import (
    analyze_case_problems_standalone,
    analyze_case_questions_svc,
    approve_life_analysis_svc,
    generate_complete_life_analysis,
    get_case_problems_analysis_svc,
    get_case_questions_results_svc,
    get_case_success_guidance_svc,
    get_latest_life_analysis,
    get_life_analysis_future,
    get_life_analysis_history,
    get_life_analysis_past,
    get_life_analysis_present,
    get_life_analysis_timeline,
    review_life_analysis_svc,
)
from app.modules.users.models import User

router = APIRouter(tags=["Complete Life Analysis (Sampoorna Jeevan Vishleshan)"])


@router.post("/cases/{case_id}/life-analysis/generate")
async def generate_life_analysis_endpoint(
    case_id: uuid.UUID,
    request: Request,
    current_user: Annotated[User, Depends(require_astrologer)],
    db: Annotated[AsyncSession, Depends(get_db)],
    payload: GenerateLifeAnalysisRequest | None = None,
) -> dict[str, Any]:
    """Run Sampoorna Jeevan Vishleshan Complete Life Analysis across all applicable systems (DRAFT)."""
    req = payload or GenerateLifeAnalysisRequest()
    client_ip = request.client.host if request.client else None
    return await generate_complete_life_analysis(
        db,
        case_id=case_id,
        actor=current_user,
        language=req.language,
        question=req.question,
        analysis_mode=req.analysis_mode,
        reference_utc=req.reference_datetime,
        dasha_year_days=req.dasha_year_days,
        method_inputs=req.method_inputs,
        ip_address=client_ip,
    )


@router.get("/cases/{case_id}/life-analysis")
async def get_life_analysis_endpoint(
    case_id: uuid.UUID,
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """Get the latest Complete Life Analysis payload for an authorized case."""
    return await get_latest_life_analysis(db, case_id=case_id, actor=current_user)


@router.get("/cases/{case_id}/analysis/references")
async def get_analysis_references_endpoint(
    case_id: uuid.UUID,
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    result = await get_latest_life_analysis(db, case_id=case_id, actor=current_user)
    return {key: result.get(key) for key in (
        "analysis_id", "case_id", "calculation_run_id", "validation", "calculation_references", "knowledge_references",
    )}


@router.get("/cases/{case_id}/life-analysis/past")
async def get_life_analysis_past_endpoint(
    case_id: uuid.UUID,
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """Get past-period Dasha and historical analysis."""
    return await get_life_analysis_past(db, case_id=case_id, actor=current_user)


@router.get("/cases/{case_id}/life-analysis/present")
async def get_life_analysis_present_endpoint(
    case_id: uuid.UUID,
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """Get present Dasha, Gochar, reported difficulties, and practical priorities."""
    return await get_life_analysis_present(db, case_id=case_id, actor=current_user)


@router.get("/cases/{case_id}/life-analysis/future")
async def get_life_analysis_future_endpoint(
    case_id: uuid.UUID,
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """Get future period traditional interpretations (30d, 3m, 6m, 1y, 2y, 5y, long-term)."""
    return await get_life_analysis_future(db, case_id=case_id, actor=current_user)


@router.get("/cases/{case_id}/life-analysis/timeline")
async def get_life_analysis_timeline_endpoint(
    case_id: uuid.UUID,
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """Get chronological Dasha & traditional timing windows for a case."""
    return await get_life_analysis_timeline(db, case_id=case_id, actor=current_user)


@router.get("/cases/{case_id}/life-analysis/history")
async def get_life_analysis_history_endpoint(
    case_id: uuid.UUID,
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """List all generated Life Analysis versions for a case."""
    return await get_life_analysis_history(db, case_id=case_id, actor=current_user)


@router.post("/cases/{case_id}/problems/analyze")
async def analyze_case_problems_endpoint(
    case_id: uuid.UUID,
    request: Request,
    current_user: Annotated[User, Depends(require_astrologer)],
    db: Annotated[AsyncSession, Depends(get_db)],
    payload: ProblemAnalyzeRequest | None = None,
) -> dict[str, Any]:
    """Run problem-wise multi-system analysis on all customer-reported case problems."""
    req = payload or ProblemAnalyzeRequest()
    client_ip = request.client.host if request.client else None
    return await analyze_case_problems_standalone(
        db, case_id=case_id, actor=current_user, language=req.language, ip_address=client_ip
    )


@router.get("/cases/{case_id}/problems/analysis")
async def get_case_problems_analysis_endpoint(
    case_id: uuid.UUID,
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """Retrieve persisted problem-wise analyses for an authorized case."""
    return await get_case_problems_analysis_svc(db, case_id=case_id, actor=current_user)


@router.post("/cases/{case_id}/questions/analyze")
async def analyze_case_questions_endpoint(
    case_id: uuid.UUID,
    payload: QuestionsAnalyzeRequest,
    request: Request,
    current_user: Annotated[User, Depends(require_astrologer)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """Analyze specific customer questions individually using calculated charts, rules, and remedies."""
    client_ip = request.client.host if request.client else None
    return await analyze_case_questions_svc(
        db,
        case_id=case_id,
        actor=current_user,
        questions=payload.questions,
        language=payload.language,
        analysis_mode=payload.analysis_mode,
        ip_address=client_ip,
    )


@router.get("/cases/{case_id}/questions/results")
async def get_case_questions_results_endpoint(
    case_id: uuid.UUID,
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """Retrieve stored question-wise astrology analyses for an authorized case."""
    return await get_case_questions_results_svc(db, case_id=case_id, actor=current_user)


@router.get("/cases/{case_id}/success-guidance")
async def get_case_success_guidance_endpoint(
    case_id: uuid.UUID,
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """Get structured Success Guidance & immediate/30d/90d/6m/long-term practical action plans."""
    return await get_case_success_guidance_svc(db, case_id=case_id, actor=current_user)


@router.post("/cases/{case_id}/life-analysis/review")
async def review_life_analysis_endpoint(
    case_id: uuid.UUID,
    payload: ReviewLifeAnalysisRequest,
    request: Request,
    current_user: Annotated[User, Depends(require_astrologer)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """Review or manually edit narrative prose of Complete Life Analysis while keeping calculated math immutable."""
    client_ip = request.client.host if request.client else None
    return await review_life_analysis_svc(
        db,
        case_id=case_id,
        actor=current_user,
        decision=payload.decision,
        life_analysis_run_id=payload.life_analysis_run_id,
        manual_corrections=payload.manual_corrections,
        confirmed_past_events=payload.confirmed_past_events,
        review_notes=payload.review_notes,
        ip_address=client_ip,
    )


@router.post("/cases/{case_id}/life-analysis/approve")
async def approve_life_analysis_endpoint(
    case_id: uuid.UUID,
    request: Request,
    current_user: Annotated[User, Depends(require_astrologer)],
    db: Annotated[AsyncSession, Depends(get_db)],
    payload: ApproveLifeAnalysisRequest | None = None,
) -> dict[str, Any]:
    """Approve Complete Life Analysis (and optionally draft remedies) for final PDF generation (Astrologer only)."""
    req = payload or ApproveLifeAnalysisRequest()
    client_ip = request.client.host if request.client else None
    return await approve_life_analysis_svc(
        db,
        case_id=case_id,
        actor=current_user,
        life_analysis_run_id=req.life_analysis_run_id,
        approve_draft_remedies=req.approve_draft_remedies,
        review_notes=req.review_notes,
        ip_address=client_ip,
    )
