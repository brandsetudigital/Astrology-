"""REST API routes for Combined Multi-Astrology Analysis and AI Assistant Q&A."""

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import require_any_staff, require_astrologer
from app.engines.ai_assistant.service import ask_ai_for_case, get_ai_history_for_case
from app.engines.combined_analysis.service import generate_combined_analysis_for_case
from app.modules.users.models import User

router = APIRouter(tags=["Combined Analysis & AI"])


class GenerateAnalysisRequest(BaseModel):
    question: str | None = Field(default=None, max_length=2000)
    language: str = Field(default="en", pattern="^(en|hi|hinglish|english|hindi)$")
    analysis_mode: str = Field(default="all_applicable")


class AIAskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=2000)
    language: str = Field(default="hinglish", pattern="^(en|hi|hinglish|english|hindi)$")
    analysis_mode: str = Field(default="all_applicable")


@router.post("/cases/{case_id}/generate-analysis")
async def generate_case_analysis_endpoint(
    case_id: uuid.UUID,
    request: Request,
    current_user: Annotated[User, Depends(require_astrologer)],
    db: Annotated[AsyncSession, Depends(get_db)],
    payload: GenerateAnalysisRequest | None = None,
) -> dict[str, Any]:
    """Generate a combined multi-system draft analysis for an assigned case (Astrologer only)."""
    req = payload or GenerateAnalysisRequest()
    client_ip = request.client.host if request.client else None
    _, result = await generate_combined_analysis_for_case(
        db,
        case_id=case_id,
        actor=current_user,
        question=req.question,
        language=req.language,
        analysis_mode=req.analysis_mode,
        ip_address=client_ip,
    )
    return result


@router.post("/cases/{case_id}/ai/ask")
async def ai_ask_endpoint(
    case_id: uuid.UUID,
    payload: AIAskRequest,
    request: Request,
    current_user: Annotated[User, Depends(require_astrologer)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """Ask an AI question about an assigned customer case using grounded calculations & RAG."""
    client_ip = request.client.host if request.client else None
    return await ask_ai_for_case(
        db,
        case_id=case_id,
        actor=current_user,
        question=payload.question,
        language=payload.language,
        analysis_mode=payload.analysis_mode,
        ip_address=client_ip,
    )


@router.get("/cases/{case_id}/ai/history")
async def ai_history_endpoint(
    case_id: uuid.UUID,
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """Fetch persisted AI Q&A history for an authorized case."""
    return await get_ai_history_for_case(db, case_id=case_id, actor=current_user)
