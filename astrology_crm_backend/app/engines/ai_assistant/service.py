"""AI Astrology Question Answering service persisting Astrologer Q&A history."""

import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.engines.combined_analysis.models import AstrologerAIMessage
from app.engines.combined_analysis.service import generate_combined_analysis_for_case
from app.modules.users.models import User
from app.utils.access import ensure_case_access


async def ask_ai_for_case(
    db: AsyncSession,
    *,
    case_id: uuid.UUID,
    actor: User,
    question: str,
    language: str = "hinglish",
    analysis_mode: str = "all_applicable",
    ip_address: str | None = None,
) -> dict[str, Any]:
    """Execute the 18-step AI Astrology Q&A workflow and persist AstrologerAIMessage."""
    analysis_row, payload = await generate_combined_analysis_for_case(
        db,
        case_id=case_id,
        actor=actor,
        question=question,
        language=language,
        analysis_mode=analysis_mode,
        ip_address=ip_address,
    )

    selected_modules = [
        r["system"]
        for r in payload.get("individual_results", [])
        if r.get("status") in ("completed", "partial")
    ]
    ai_meta = payload.get("ai_metadata", {})

    msg = AstrologerAIMessage(
        case_id=case_id,
        astrologer_id=actor.id,
        combined_analysis_id=analysis_row.id,
        question=question,
        language=language,
        analysis_mode=analysis_mode,
        question_classification=payload.get("question_classification", {}),
        selected_modules=selected_modules,
        response_payload=payload,
        model_name=ai_meta.get("model"),
        token_usage=ai_meta.get("token_usage"),
    )
    db.add(msg)
    await db.commit()
    await db.refresh(msg)
    return payload


async def get_ai_history_for_case(
    db: AsyncSession,
    *,
    case_id: uuid.UUID,
    actor: User,
) -> dict[str, Any]:
    """Return chronological AI Q&A messages for an authorized case."""
    case = await ensure_case_access(db, case_id, actor)
    rows = (
        await db.execute(
            select(AstrologerAIMessage)
            .where(AstrologerAIMessage.case_id == case.id)
            .order_by(AstrologerAIMessage.created_at.desc())
        )
    ).scalars().all()
    return {
        "case_id": str(case.id),
        "count": len(rows),
        "messages": [
            {
                "id": str(r.id),
                "combined_analysis_id": str(r.combined_analysis_id) if r.combined_analysis_id else None,
                "question": r.question,
                "language": r.language,
                "analysis_mode": r.analysis_mode,
                "question_classification": r.question_classification,
                "selected_modules": r.selected_modules,
                "model_name": r.model_name,
                "response_payload": r.response_payload,
                "created_at": r.created_at.isoformat(),
            }
            for r in rows
        ],
    }
