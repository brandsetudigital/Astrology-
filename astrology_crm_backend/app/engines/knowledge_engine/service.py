"""Knowledge Base ingestion, prompt-injection sanitization, chunking, and hybrid RAG search."""

import hashlib
import math
import re
import uuid
from io import BytesIO
from typing import Any

from pypdf import PdfReader
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import AstrologySystem, KnowledgeApprovalStatus
from app.core.exceptions import NotFoundError, ValidationError
from app.engines.knowledge_engine.models import (
    AstrologyRule,
    KnowledgeChunk,
    KnowledgeDocument,
    KnowledgeEmbedding,
    KnowledgeSource,
)
from app.integrations.openai.service import openai_service
from app.integrations.storage.service import object_storage

_INJECTION_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"(?i)\bignore\s+(all\s+)?(previous|prior|above)\s+instructions?\b[^.!?\r\n]*[.!?]?"),
    re.compile(r"(?i)\b(system\s+prompt|developer\s+message|jailbreak)\b.*"),
    re.compile(r"(?i)<\s*/?\s*(system|assistant|tool_call|instructions?)\s*>"),
    re.compile(r"(?i)\byou\s+are\s+now\s+(in\s+)?(unrestricted|developer)\s+mode\b.*"),
)

DEFAULT_KNOWLEDGE_SOURCES: list[dict[str, Any]] = [
    {"source_key": "bphs", "title": "Brihat Parashara Hora Shastra", "author": "Maharishi Parashara", "system": AstrologySystem.VEDIC, "language": "sa/en"},
    {"source_key": "brihat_jataka", "title": "Brihat Jataka", "author": "Varahamihira", "system": AstrologySystem.JATAK, "language": "sa/en"},
    {"source_key": "phaladeepika", "title": "Phaladeepika", "author": "Mantreshwara", "system": AstrologySystem.VEDIC, "language": "sa/en"},
    {"source_key": "saravali", "title": "Saravali", "author": "Kalyana Varma", "system": AstrologySystem.JATAK, "language": "sa/en"},
    {"source_key": "jaimini_sutras", "title": "Jaimini Sutras", "author": "Maharishi Jaimini", "system": AstrologySystem.JAIMINI, "language": "sa/en"},
    {"source_key": "kp_readers", "title": "KP Readers (I-VI)", "author": "K.S. Krishnamurti", "system": AstrologySystem.KP, "language": "en"},
    {"source_key": "lal_kitab", "title": "Lal Kitab", "author": "Pt. Roop Chand Joshi", "system": AstrologySystem.LAL_KITAB, "language": "ur/hi/en"},
    {"source_key": "brihat_samhita", "title": "Brihat Samhita", "author": "Varahamihira", "system": AstrologySystem.SAMHITA, "language": "sa/en"},
    {"source_key": "prashna_marga", "title": "Prashna Marga", "author": "Harihara", "system": AstrologySystem.PRASHNA, "language": "sa/en"},
    {"source_key": "muhurta_chintamani", "title": "Muhurta Chintamani", "author": "Acharya Rama", "system": AstrologySystem.MUHURAT, "language": "sa/en"},
    {"source_key": "tajika_neelakanthi", "title": "Tajika Neelakanthi", "author": "Neelakantha", "system": AstrologySystem.VARSHPHAL, "language": "sa/en"},
    {"source_key": "numerology_texts", "title": "Chaldean & Pythagorean Numerology Compendium", "author": "Classical Traditions", "system": AstrologySystem.NUMEROLOGY, "language": "en"},
    {"source_key": "western_chinese_texts", "title": "Western & Chinese BaZi Reference Compendium", "author": "Classical Traditions", "system": AstrologySystem.WESTERN, "language": "en"},
    {"source_key": "vastu_texts", "title": "Vishwakarma Vastu & Samarangana Sutradhara", "author": "Classical Vastu", "system": AstrologySystem.VASTU, "language": "sa/en"},
    {"source_key": "palmistry_texts", "title": "Samudrik Shastra & Hastrekha Reference", "author": "Classical Samudrik", "system": AstrologySystem.SAMUDRIK, "language": "sa/en"},
]


def sanitize_knowledge_text(raw_text: str) -> tuple[str, bool]:
    """Neutralize prompt-injection patterns from uploaded manuscripts before chunking."""
    cleaned = raw_text
    flagged = False
    for pattern in _INJECTION_PATTERNS:
        if pattern.search(cleaned):
            flagged = True
            cleaned = pattern.sub("[SANITIZED_DIRECTIVE]", cleaned)
    return cleaned.strip(), flagged


def extract_text_from_pdf(content: bytes) -> tuple[str, bool]:
    """Extract text from PDF bytes using pypdf; flags if scanned PDF requires OCR."""
    reader = PdfReader(BytesIO(content))
    pages_text: list[str] = []
    for idx, page in enumerate(reader.pages, start=1):
        txt = (page.extract_text() or "").strip()
        if txt:
            pages_text.append(f"[Page {idx}]\n{txt}")
    full_text = "\n\n".join(pages_text)
    if not full_text:
        return "", True
    return full_text, False


def chunk_text_with_citations(text: str, *, chunk_size: int = 800, overlap: int = 100) -> list[dict[str, Any]]:
    """Split sanitized text into overlapping chunks while preserving Chapter/Verse hints."""
    chapter_re = re.compile(r"(?i)(chapter|adhyaya|ch\.?)\s+([0-9ivx]+[^\n]*)")
    verse_re = re.compile(r"(?i)(verse|shloka|sutra|v\.?)\s+([0-9\-]+)")

    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    chunks: list[dict[str, Any]] = []
    current_chapter: str | None = None
    buffer = ""

    def _flush(buf: str) -> None:
        if not buf.strip():
            return
        v_match = verse_re.search(buf)
        chunks.append(
            {
                "chapter_ref": current_chapter,
                "verse_ref": v_match.group(0) if v_match else None,
                "content_text": buf.strip(),
                "token_count": max(1, len(buf.split())),
            }
        )

    for para in paragraphs:
        c_match = chapter_re.search(para)
        if c_match:
            current_chapter = c_match.group(0)[:120]
        if len(buffer) + len(para) + 2 <= chunk_size:
            buffer = f"{buffer}\n\n{para}".strip()
        else:
            if buffer:
                _flush(buffer)
                tail = buffer[-overlap:] if overlap > 0 and len(buffer) > overlap else ""
                buffer = f"{tail}\n\n{para}".strip() if tail else para
            else:
                # Split very long paragraph
                for start in range(0, len(para), max(1, chunk_size - overlap)):
                    _flush(para[start : start + chunk_size])
                buffer = ""

    if buffer:
        _flush(buffer)

    return chunks


async def ensure_default_knowledge_sources(db: AsyncSession) -> list[KnowledgeSource]:
    """Seed authorized canonical astrology sources if missing."""
    existing_keys = set(
        (await db.execute(select(KnowledgeSource.source_key))).scalars().all()
    )
    created: list[KnowledgeSource] = []
    for item in DEFAULT_KNOWLEDGE_SOURCES:
        if item["source_key"] in existing_keys:
            continue
        src = KnowledgeSource(
            source_key=item["source_key"],
            title=item["title"],
            author=item["author"],
            astrology_system=item["system"],
            language=item["language"],
            copyright_status="authorized_reference",
            license_metadata={"usage": "internal_rag_citation"},
            is_authorized=True,
            approval_status=KnowledgeApprovalStatus.APPROVED,
        )
        db.add(src)
        created.append(src)
    if created:
        await db.flush()
    return list((await db.execute(select(KnowledgeSource))).scalars().all())


async def ingest_knowledge_document(
    db: AsyncSession,
    *,
    source_key: str,
    title: str,
    text_content: str | None = None,
    file_bytes: bytes | None = None,
    file_name: str | None = None,
    mime_type: str = "text/plain",
    uploaded_by: uuid.UUID | None = None,
    auto_approve: bool = False,
) -> KnowledgeDocument:
    """Ingest a text or PDF astrology source, sanitize, chunk, embed, and store as DRAFT (or APPROVED)."""
    await ensure_default_knowledge_sources(db)
    source = (
        await db.execute(select(KnowledgeSource).where(KnowledgeSource.source_key == source_key))
    ).scalar_one_or_none()
    if source is None:
        raise NotFoundError(
            detail=f"Knowledge source '{source_key}' not found",
            error_code="KNOWLEDGE_SOURCE_NOT_FOUND",
        )
    if not source.is_authorized:
        raise ValidationError(
            detail=f"Knowledge source '{source_key}' is not authorized for ingestion",
            error_code="UNAUTHORIZED_KNOWLEDGE_SOURCE",
        )

    ocr_used = False
    extracted_text = text_content or ""
    checksum: str | None = None
    storage_key: str | None = None

    if file_bytes is not None:
        checksum = hashlib.sha256(file_bytes).hexdigest()
        storage_key = f"knowledge/{source_key}/{uuid.uuid4().hex}_{file_name or 'document'}"
        object_storage.save_bytes(storage_key, file_bytes, content_type=mime_type)
        if mime_type == "application/pdf":
            pdf_text, needs_ocr = extract_text_from_pdf(file_bytes)
            if needs_ocr:
                ocr_used = True
                if not extracted_text:
                    raise ValidationError(
                        detail="Scanned PDF contains no extractable text and OCR engine is not configured.",
                        error_code="OCR_REQUIRED",
                    )
            else:
                extracted_text = pdf_text
        elif not extracted_text:
            extracted_text = file_bytes.decode("utf-8", errors="ignore")

    if not extracted_text.strip():
        raise ValidationError(detail="Document contains no text to ingest", error_code="EMPTY_DOCUMENT")

    sanitized_text, injection_flagged = sanitize_knowledge_text(extracted_text)
    approval = KnowledgeApprovalStatus.APPROVED if auto_approve else KnowledgeApprovalStatus.DRAFT

    doc = KnowledgeDocument(
        source_id=source.id,
        title=title,
        file_name=file_name,
        storage_key=storage_key,
        sha256_checksum=checksum,
        mime_type=mime_type,
        extracted_text=sanitized_text,
        ocr_used=ocr_used,
        version=1,
        approval_status=approval,
        uploaded_by=uploaded_by,
        approved_by=uploaded_by if auto_approve else None,
    )
    db.add(doc)
    await db.flush()

    chunks = chunk_text_with_citations(sanitized_text)
    for idx, ch in enumerate(chunks):
        chunk_row = KnowledgeChunk(
            document_id=doc.id,
            source_id=source.id,
            astrology_system=source.astrology_system,
            chunk_index=idx,
            chapter_ref=ch["chapter_ref"],
            verse_ref=ch["verse_ref"],
            content_text=ch["content_text"],
            token_count=ch["token_count"],
            sanitized=True,
            metadata_json={"prompt_injection_sanitized": injection_flagged},
        )
        db.add(chunk_row)
        await db.flush()

        vector, model_name = await openai_service.create_embedding(ch["content_text"])
        db.add(
            KnowledgeEmbedding(
                chunk_id=chunk_row.id,
                model_name=model_name,
                dimensions=len(vector),
                embedding_vector=vector,
            )
        )

    await db.commit()
    await db.refresh(doc)
    return doc


async def approve_knowledge_document(
    db: AsyncSession, *, document_id: uuid.UUID, approver_id: uuid.UUID
) -> KnowledgeDocument:
    """Approve an ingested knowledge document so it becomes eligible for RAG retrieval."""
    doc = (
        await db.execute(select(KnowledgeDocument).where(KnowledgeDocument.id == document_id))
    ).scalar_one_or_none()
    if doc is None:
        raise NotFoundError(detail="Knowledge document not found", error_code="KNOWLEDGE_DOCUMENT_NOT_FOUND")
    doc.approval_status = KnowledgeApprovalStatus.APPROVED
    doc.approved_by = approver_id
    await db.commit()
    await db.refresh(doc)
    return doc


def _cosine_similarity(vec_a: list[float], vec_b: list[float]) -> float:
    if not vec_a or not vec_b or len(vec_a) != len(vec_b):
        return 0.0
    dot = sum(a * b for a, b in zip(vec_a, vec_b))
    na = math.sqrt(sum(a * a for a in vec_a)) or 1.0
    nb = math.sqrt(sum(b * b for b in vec_b)) or 1.0
    return dot / (na * nb)


async def hybrid_knowledge_search(
    db: AsyncSession,
    *,
    query: str,
    system: AstrologySystem | None = None,
    limit: int = 5,
) -> list[dict[str, Any]]:
    """Hybrid semantic + keyword search over APPROVED & authorized knowledge chunks only."""
    stmt = (
        select(KnowledgeChunk, KnowledgeEmbedding, KnowledgeDocument, KnowledgeSource)
        .join(KnowledgeDocument, KnowledgeChunk.document_id == KnowledgeDocument.id)
        .join(KnowledgeSource, KnowledgeChunk.source_id == KnowledgeSource.id)
        .outerjoin(KnowledgeEmbedding, KnowledgeEmbedding.chunk_id == KnowledgeChunk.id)
        .where(
            KnowledgeDocument.approval_status == KnowledgeApprovalStatus.APPROVED,
            KnowledgeSource.approval_status == KnowledgeApprovalStatus.APPROVED,
            KnowledgeSource.is_authorized.is_(True),
        )
    )
    if system is not None:
        stmt = stmt.where(KnowledgeChunk.astrology_system == system)

    rows = (await db.execute(stmt)).all()
    if not rows:
        return []

    query_vec, _ = await openai_service.create_embedding(query)
    q_tokens = {t for t in re.findall(r"[a-z0-9_]+", query.lower()) if len(t) > 2}

    scored: list[tuple[float, KnowledgeChunk, KnowledgeDocument, KnowledgeSource]] = []
    for chunk, emb, doc, src in rows:
        vec_score = _cosine_similarity(query_vec, emb.embedding_vector) if emb is not None else 0.0
        c_tokens = set(re.findall(r"[a-z0-9_]+", chunk.content_text.lower()))
        kw_score = (len(q_tokens & c_tokens) / max(1, len(q_tokens))) if q_tokens else 0.0
        hybrid_score = 0.6 * vec_score + 0.4 * kw_score
        scored.append((hybrid_score, chunk, doc, src))

    scored.sort(key=lambda item: item[0], reverse=True)
    results: list[dict[str, Any]] = []
    for score, chunk, doc, src in scored[:limit]:
        results.append(
            {
                "chunk_id": str(chunk.id),
                "source_title": src.title,
                "source_key": src.source_key,
                "document_title": doc.title,
                "astrology_system": chunk.astrology_system.value,
                "chapter_ref": chunk.chapter_ref,
                "verse_ref": chunk.verse_ref,
                "score": round(score, 4),
                "excerpt": chunk.content_text,
            }
        )
    return results


DEFAULT_ASTROLOGY_RULES: list[dict[str, Any]] = [
    {
        "rule_code": "BPHS_GAJAKESARI_YOGA",
        "astrology_system": AstrologySystem.VEDIC,
        "category": "yoga",
        "title": "Gaja Kesari Yoga (Jupiter in Kendra from Moon)",
        "condition_json": {"yoga_present": "Gaja Kesari Yoga"},
        "interpretation_template": (
            "Traditional Parashari principle indicating Jupiter placed in a Kendra (1st, 4th, 7th, or 10th) "
            "from natal Moon, traditionally associated with wisdom, ethical reputation, and steady counsel "
            "when unafflicted by malefics or combustion."
        ),
        "source_key": "bphs",
        "chapter_verse": "BPHS Ch. 41 (Rajayoga / Nabhasa Yogas)",
    },
    {
        "rule_code": "BPHS_MANGAL_DOSHA",
        "astrology_system": AstrologySystem.VEDIC,
        "category": "dosha",
        "title": "Mangal Dosha (Mars in 1, 2, 4, 7, 8, 12)",
        "condition_json": {"dosha_present": "Mangal Dosha"},
        "interpretation_template": (
            "Classical Mars placement in houses 1, 2, 4, 7, 8, or 12 evaluated alongside classical "
            "cancellation exceptions (sign dignity, Jupiter aspect, and mutual chart balance) before concluding marital friction."
        ),
        "source_key": "bphs",
        "chapter_verse": "BPHS / Phaladeepika Marriage Compatibility Rules",
    },
    {
        "rule_code": "BPHS_SATURN_CAREER_DASHA",
        "astrology_system": AstrologySystem.VEDIC,
        "category": "timing",
        "title": "Saturn Dasha Disciplined Career Theme",
        "condition_json": {
            "dasha_lord_in": ["Saturn"],
            "problem_category_in": ["career", "job", "business"],
        },
        "interpretation_template": (
            "During Saturn Mahadasha, classical texts emphasize perseverance, structured effort, "
            "and gradual consolidation rather than sudden speculative leaps."
        ),
        "source_key": "bphs",
        "chapter_verse": "BPHS Vimshottari Dasha Phala Adhyaya",
    },
]


async def ensure_default_astrology_rules(db: AsyncSession) -> list[AstrologyRule]:
    """Seed canonical approved AstrologyRule entries if missing."""
    sources = await ensure_default_knowledge_sources(db)
    source_map = {s.source_key: s.id for s in sources}
    existing_codes = set(
        (await db.execute(select(AstrologyRule.rule_code))).scalars().all()
    )
    created: list[AstrologyRule] = []
    for item in DEFAULT_ASTROLOGY_RULES:
        if item["rule_code"] in existing_codes:
            continue
        rule = AstrologyRule(
            rule_code=item["rule_code"],
            astrology_system=item["astrology_system"],
            category=item["category"],
            title=item["title"],
            condition_json=item["condition_json"],
            interpretation_template=item["interpretation_template"],
            source_id=source_map.get(item["source_key"]),
            chapter_verse=item["chapter_verse"],
            approval_status=KnowledgeApprovalStatus.APPROVED,
            version=1,
        )
        db.add(rule)
        created.append(rule)
    if created:
        await db.flush()
    return list((await db.execute(select(AstrologyRule))).scalars().all())


async def get_astrology_rule(
    db: AsyncSession, *, rule_id: str
) -> dict[str, Any]:
    """Fetch an AstrologyRule by UUID or rule_code along with its linked source metadata."""
    await ensure_default_astrology_rules(db)
    stmt = select(AstrologyRule, KnowledgeSource).outerjoin(
        KnowledgeSource, AstrologyRule.source_id == KnowledgeSource.id
    )
    parsed_uuid: uuid.UUID | None = None
    try:
        parsed_uuid = uuid.UUID(rule_id)
    except ValueError:
        parsed_uuid = None

    if parsed_uuid is not None:
        stmt = stmt.where(AstrologyRule.id == parsed_uuid)
    else:
        stmt = stmt.where(AstrologyRule.rule_code == rule_id)

    row = (await db.execute(stmt)).first()
    if row is None:
        raise NotFoundError(
            detail=f"Astrology rule '{rule_id}' not found",
            error_code="ASTROLOGY_RULE_NOT_FOUND",
        )
    rule, src = row
    return {
        "rule_id": str(rule.id),
        "rule_code": rule.rule_code,
        "astrology_system": rule.astrology_system.value,
        "category": rule.category,
        "title": rule.title,
        "condition_json": rule.condition_json,
        "interpretation_template": rule.interpretation_template,
        "chapter_verse": rule.chapter_verse,
        "approval_status": rule.approval_status.value,
        "version": rule.version,
        "source": (
            {
                "source_id": str(src.id),
                "source_key": src.source_key,
                "title": src.title,
                "author": src.author,
            }
            if src is not None
            else None
        ),
        "created_at": rule.created_at.isoformat(),
    }


async def list_astrology_rules(
    db: AsyncSession, *, system: AstrologySystem | None = None
) -> list[dict[str, Any]]:
    """List approved AstrologyRule records optionally filtered by system."""
    await ensure_default_astrology_rules(db)
    stmt = (
        select(AstrologyRule, KnowledgeSource)
        .outerjoin(KnowledgeSource, AstrologyRule.source_id == KnowledgeSource.id)
        .where(AstrologyRule.approval_status == KnowledgeApprovalStatus.APPROVED)
        .order_by(AstrologyRule.rule_code.asc())
    )
    if system is not None:
        stmt = stmt.where(AstrologyRule.astrology_system == system)
    rows = (await db.execute(stmt)).all()
    return [
        {
            "rule_id": str(rule.id),
            "rule_code": rule.rule_code,
            "astrology_system": rule.astrology_system.value,
            "category": rule.category,
            "title": rule.title,
            "chapter_verse": rule.chapter_verse,
            "approval_status": rule.approval_status.value,
            "version": rule.version,
            "source_title": src.title if src is not None else None,
        }
        for rule, src in rows
    ]

_CATALOGUE_CATEGORIES = ("rudraksha_catalogue", "ratna_catalogue")


async def get_verified_remedy_catalogue(db: AsyncSession) -> dict[str, Any]:
    """Publish only catalogue entries approved by an astrologer and backed by an authorized source."""
    rows = (await db.execute(
        select(AstrologyRule, KnowledgeSource).join(KnowledgeSource, AstrologyRule.source_id == KnowledgeSource.id)
        .where(AstrologyRule.category.in_(_CATALOGUE_CATEGORIES),
               AstrologyRule.approval_status == KnowledgeApprovalStatus.APPROVED,
               AstrologyRule.approved_by.is_not(None), KnowledgeSource.is_authorized.is_(True),
               KnowledgeSource.approval_status == KnowledgeApprovalStatus.APPROVED)
        .order_by(AstrologyRule.version, AstrologyRule.created_at)
    )).all()
    rudraksha: dict[int, Any] = {i: {"mukhi": i, "status": "source_review_required"} for i in range(1, 22)}
    # Source notes are visible to staff for review and never count as approved catalogue entries.
    deities = ("शिव", "ईश", None, "ब्रह्मा", "कालाग्नि रुद्र", "कार्तिकेय", "अनंग", "वसुमूर्ति और भैरव",
               "नवदुर्गा", "जनार्दन", "रुद्र", "बारह आदित्य", "विश्वेदेव", "परम शिव")
    for mukhi, deity in enumerate(deities, 1):
        rudraksha[mukhi]["source_note"] = {
            "deity": deity, "ruling_planet": None, "wearing_day": None,
            "reference": {"source": "Shiva Purana, Vidyeshvara Samhita (J. L. Shastri translation)",
                          "location": "Chapter 25, verses 63–82",
                          "url": "https://www.wisdomlib.org/hinduism/book/shiva-purana-english/d/doc225964.html"},
            "note": "The chapter provides deity associations and a mantra table. It does not assign a planet or weekday to each bead.",
        }
    gemstones = {}
    for rule, source in rows:
        item = rule.condition_json.get("catalogue") or {}
        planet = item.get("ruling_planet")
        if not rule.chapter_verse or not planet:
            continue
        entry = {
            **item, "title": rule.title, "status": "approved_knowledge",
            "reference": {"source": source.title, "location": rule.chapter_verse,
                          "edition": (source.license_metadata or {}).get("edition")},
            "rule_id": str(rule.id), "rule_version": rule.version,
            "requires_case_approval": True,
        }
        if rule.category == "rudraksha_catalogue" and item.get("mukhi") in rudraksha:
            rudraksha[item["mukhi"]] = entry
        elif rule.category == "ratna_catalogue":
            gemstones[planet] = entry
    return {"rudraksha": list(rudraksha.values()), "gemstones": gemstones}


async def register_remedy_catalogue_entry(
    db: AsyncSession, *, source_id: uuid.UUID, location: str, title: str, category: str,
    details: dict[str, Any], actor_id: uuid.UUID,
) -> dict[str, Any]:
    source = await db.get(KnowledgeSource, source_id)
    if source is None or not source.is_authorized or source.approval_status != KnowledgeApprovalStatus.APPROVED:
        raise ValidationError(detail="Choose an authorized and approved source", error_code="UNAPPROVED_CATALOGUE_SOURCE")
    if category not in _CATALOGUE_CATEGORIES:
        raise ValidationError(detail="Invalid catalogue category", error_code="INVALID_CATALOGUE_CATEGORY")
    entry = AstrologyRule(
        rule_code=f"catalogue_{uuid.uuid4().hex}", title=title, astrology_system=AstrologySystem.VEDIC,
        category=category, source_id=source.id, chapter_verse=location, approved_by=actor_id,
        approval_status=KnowledgeApprovalStatus.APPROVED,
        condition_json={"catalogue": details}, interpretation_template=details["traditional_purpose"],
    )
    db.add(entry)
    await db.flush()
    return {"id": str(entry.id), "rule_code": entry.rule_code, "category": entry.category, "requires_case_approval": True}
