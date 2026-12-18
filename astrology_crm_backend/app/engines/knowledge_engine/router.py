"""REST API endpoints for authorized Knowledge Base ingestion, approval, and hybrid RAG search."""

import uuid
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Body, Depends, File, Form, Query, UploadFile, status
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import require_any_staff, require_astrologer
from app.core.enums import AstrologySystem
from app.engines.knowledge_engine.service import (
    approve_knowledge_document,
    ensure_default_knowledge_sources,
    get_astrology_rule,
    get_verified_remedy_catalogue,
    hybrid_knowledge_search,
    ingest_knowledge_document,
    list_astrology_rules,
    register_remedy_catalogue_entry,
)
from app.modules.users.models import User

router = APIRouter(prefix="/knowledge", tags=["Knowledge & RAG"])


class KnowledgeTextIngestRequest(BaseModel):
    source_key: str = Field(min_length=2, max_length=80)
    title: str = Field(min_length=2, max_length=200)
    text_content: str = Field(min_length=10)
    auto_approve: bool = False


class KnowledgeSearchRequest(BaseModel):
    query: str = Field(min_length=2, max_length=1000)
    system: AstrologySystem | None = None
    limit: int = Field(default=5, ge=1, le=20)


@router.get("/sources")
async def list_knowledge_sources(
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[dict[str, Any]]:
    """List authorized astrology knowledge sources and copyright metadata."""
    sources = await ensure_default_knowledge_sources(db)
    await db.commit()
    return [
        {
            "id": str(s.id),
            "source_key": s.source_key,
            "title": s.title,
            "author": s.author,
            "astrology_system": s.astrology_system.value,
            "language": s.language,
            "copyright_status": s.copyright_status,
            "is_authorized": s.is_authorized,
            "approval_status": s.approval_status.value,
        }
        for s in sources
    ]


@router.post("/documents/text", status_code=status.HTTP_201_CREATED)
async def ingest_text_document(
    payload: KnowledgeTextIngestRequest,
    current_user: Annotated[User, Depends(require_astrologer)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """Ingest, sanitize, chunk, and embed a structured knowledge passage (Astrologer only)."""
    doc = await ingest_knowledge_document(
        db,
        source_key=payload.source_key,
        title=payload.title,
        text_content=payload.text_content,
        uploaded_by=current_user.id,
        auto_approve=payload.auto_approve,
    )
    return {
        "id": str(doc.id),
        "title": doc.title,
        "approval_status": doc.approval_status.value,
        "version": doc.version,
    }


@router.post("/documents/upload", status_code=status.HTTP_201_CREATED)
async def upload_knowledge_document(
    current_user: Annotated[User, Depends(require_astrologer)],
    db: Annotated[AsyncSession, Depends(get_db)],
    file: Annotated[UploadFile, File(...)],
    source_key: Annotated[str, Form(...)],
    title: Annotated[str, Form(...)],
) -> dict[str, Any]:
    """Upload a PDF or text knowledge source into private storage and index sanitized chunks."""
    content = await file.read()
    doc = await ingest_knowledge_document(
        db,
        source_key=source_key,
        title=title,
        file_bytes=content,
        file_name=file.filename,
        mime_type=file.content_type or "text/plain",
        uploaded_by=current_user.id,
        auto_approve=False,
    )
    return {
        "id": str(doc.id),
        "title": doc.title,
        "approval_status": doc.approval_status.value,
        "ocr_used": doc.ocr_used,
    }


@router.post("/documents/{document_id}/approve")
async def approve_knowledge_document_endpoint(
    document_id: uuid.UUID,
    current_user: Annotated[User, Depends(require_astrologer)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """Approve an ingested knowledge document for production RAG retrieval."""
    doc = await approve_knowledge_document(db, document_id=document_id, approver_id=current_user.id)
    return {
        "id": str(doc.id),
        "title": doc.title,
        "approval_status": doc.approval_status.value,
        "approved_by": str(doc.approved_by) if doc.approved_by else None,
    }


@router.get("/search")
async def search_knowledge_endpoint(
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
    q: Annotated[str, Query(min_length=2)],
    system: Annotated[AstrologySystem | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=20)] = 5,
) -> dict[str, Any]:
    """Run hybrid semantic + keyword retrieval over approved knowledge sources (GET)."""
    hits = await hybrid_knowledge_search(db, query=q, system=system, limit=limit)
    return {"query": q, "count": len(hits), "results": hits}


@router.post("/search")
async def search_knowledge_post_endpoint(
    payload: KnowledgeSearchRequest,
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """Run hybrid semantic + keyword retrieval over approved knowledge sources (POST)."""
    hits = await hybrid_knowledge_search(
        db, query=payload.query, system=payload.system, limit=payload.limit
    )
    return {"query": payload.query, "count": len(hits), "results": hits}


@router.get("/rules")
async def list_knowledge_rules_endpoint(
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
    system: Annotated[AstrologySystem | None, Query()] = None,
) -> dict[str, Any]:
    """List approved deterministic astrology rules with classical source citations."""
    rules = await list_astrology_rules(db, system=system)
    await db.commit()
    return {"count": len(rules), "rules": rules}


@router.get("/rules/{rule_id}")
async def get_knowledge_rule_endpoint(
    rule_id: str,
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """Retrieve a structured astrology rule by UUID or rule_code along with source citation."""
    rule = await get_astrology_rule(db, rule_id=rule_id)
    await db.commit()
    return rule

_CatalogueText = Annotated[str, StringConstraints(min_length=1, max_length=1000, strip_whitespace=True)]


class _CatalogueEntry(BaseModel):
    source_id: uuid.UUID
    location: Annotated[str, StringConstraints(min_length=1, max_length=120, strip_whitespace=True)]
    title: Annotated[str, StringConstraints(min_length=1, max_length=200, strip_whitespace=True)]
    ruling_planet: Literal["Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn", "Rahu", "Ketu"]
    traditional_purpose: _CatalogueText
    eligibility: _CatalogueText
    mantra: _CatalogueText
    wearing_method: _CatalogueText
    day: _CatalogueText
    precautions: _CatalogueText


class RudrakshaCatalogueEntry(_CatalogueEntry):
    kind: Literal["rudraksha"]
    mukhi: int = Field(ge=1, le=21)
    deity: _CatalogueText


class GemstoneCatalogueEntry(_CatalogueEntry):
    kind: Literal["ratna"]
    gemstone: _CatalogueText
    metal: _CatalogueText
    finger: _CatalogueText
    conflicting_planets: list[Literal["Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn", "Rahu", "Ketu"]]


@router.get("/remedy-catalogue")
async def remedy_catalogue_endpoint(
    actor: Annotated[User, Depends(require_astrologer)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    return await get_verified_remedy_catalogue(db)


@router.post("/remedy-catalogue", status_code=status.HTTP_201_CREATED)
async def approve_catalogue_entry_endpoint(
    payload: Annotated[RudrakshaCatalogueEntry | GemstoneCatalogueEntry, Body(discriminator="kind")],
    actor: Annotated[User, Depends(require_astrologer)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """Record an astrologer's approval of a sourced reference entry, independent of customer approval."""
    result = await register_remedy_catalogue_entry(
        db, source_id=payload.source_id, location=payload.location, title=payload.title,
        category=f"{payload.kind}_catalogue", actor_id=actor.id,
        details=payload.model_dump(exclude={"source_id", "location", "title", "kind"}),
    )
    await db.commit()
    return result
