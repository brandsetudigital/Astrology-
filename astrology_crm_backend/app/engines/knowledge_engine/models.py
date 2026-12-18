"""SQLAlchemy models for Knowledge Sources, Documents, Chunks, Embeddings (pgvector), and Astrology Rules."""

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy import Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, EmbeddingVectorType, JSONBType, UUIDType
from app.core.enums import AstrologySystem, KnowledgeApprovalStatus


def _utcnow() -> datetime:
    return datetime.now(UTC)


class KnowledgeSource(Base):
    """Authorized classical or modern astrology knowledge source with copyright metadata."""

    __tablename__ = "knowledge_sources"

    id: Mapped[uuid.UUID] = mapped_column(UUIDType, primary_key=True, default=uuid.uuid4)
    source_key: Mapped[str] = mapped_column(String(80), unique=True, nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    author: Mapped[str | None] = mapped_column(String(150), nullable=True)
    astrology_system: Mapped[AstrologySystem] = mapped_column(
        SAEnum(
            AstrologySystem,
            name="astrology_system",
            values_callable=lambda enum_cls: [m.value for m in enum_cls],
            native_enum=False,
            length=48,
        ),
        nullable=False,
        index=True,
    )
    language: Mapped[str] = mapped_column(String(32), default="en", nullable=False)
    copyright_status: Mapped[str] = mapped_column(String(64), default="licensed_internal", nullable=False)
    license_metadata: Mapped[dict[str, Any] | None] = mapped_column(JSONBType, nullable=True)
    is_authorized: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    approval_status: Mapped[KnowledgeApprovalStatus] = mapped_column(
        SAEnum(
            KnowledgeApprovalStatus,
            name="knowledge_approval_status",
            values_callable=lambda enum_cls: [m.value for m in enum_cls],
            native_enum=False,
            length=32,
        ),
        default=KnowledgeApprovalStatus.APPROVED,
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    documents = relationship("KnowledgeDocument", back_populates="source", cascade="all, delete-orphan")


class KnowledgeDocument(Base):
    """Uploaded or curated manuscript/text document linked to a KnowledgeSource."""

    __tablename__ = "knowledge_documents"

    id: Mapped[uuid.UUID] = mapped_column(UUIDType, primary_key=True, default=uuid.uuid4)
    source_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType, ForeignKey("knowledge_sources.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    file_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    storage_key: Mapped[str | None] = mapped_column(String(512), nullable=True)
    sha256_checksum: Mapped[str | None] = mapped_column(String(64), nullable=True)
    mime_type: Mapped[str] = mapped_column(String(100), default="text/plain", nullable=False)
    extracted_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    ocr_used: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    approval_status: Mapped[KnowledgeApprovalStatus] = mapped_column(
        SAEnum(
            KnowledgeApprovalStatus,
            name="knowledge_approval_status",
            values_callable=lambda enum_cls: [m.value for m in enum_cls],
            native_enum=False,
            length=32,
        ),
        default=KnowledgeApprovalStatus.DRAFT,
        nullable=False,
        index=True,
    )
    uploaded_by: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    approved_by: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    source = relationship("KnowledgeSource", back_populates="documents")
    chunks = relationship("KnowledgeChunk", back_populates="document", cascade="all, delete-orphan")


class KnowledgeChunk(Base):
    """Sanitized, chunked passage with chapter/verse citation metadata."""

    __tablename__ = "knowledge_chunks"

    id: Mapped[uuid.UUID] = mapped_column(UUIDType, primary_key=True, default=uuid.uuid4)
    document_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType, ForeignKey("knowledge_documents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    source_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType, ForeignKey("knowledge_sources.id", ondelete="CASCADE"), nullable=False, index=True
    )
    astrology_system: Mapped[AstrologySystem] = mapped_column(
        SAEnum(
            AstrologySystem,
            name="astrology_system",
            values_callable=lambda enum_cls: [m.value for m in enum_cls],
            native_enum=False,
            length=48,
        ),
        nullable=False,
        index=True,
    )
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False)
    chapter_ref: Mapped[str | None] = mapped_column(String(120), nullable=True)
    verse_ref: Mapped[str | None] = mapped_column(String(120), nullable=True)
    content_text: Mapped[str] = mapped_column(Text, nullable=False)
    token_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    sanitized: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    metadata_json: Mapped[dict[str, Any] | None] = mapped_column(JSONBType, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    document = relationship("KnowledgeDocument", back_populates="chunks")
    embeddings = relationship("KnowledgeEmbedding", back_populates="chunk", cascade="all, delete-orphan")


class KnowledgeEmbedding(Base):
    """Vector embedding for hybrid semantic + keyword retrieval (pgvector on PostgreSQL)."""

    __tablename__ = "knowledge_embeddings"

    id: Mapped[uuid.UUID] = mapped_column(UUIDType, primary_key=True, default=uuid.uuid4)
    chunk_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType, ForeignKey("knowledge_chunks.id", ondelete="CASCADE"), nullable=False, index=True
    )
    model_name: Mapped[str] = mapped_column(String(64), nullable=False)
    dimensions: Mapped[int] = mapped_column(Integer, default=1536, nullable=False)
    embedding_vector: Mapped[list[float]] = mapped_column(EmbeddingVectorType(1536), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    chunk = relationship("KnowledgeChunk", back_populates="embeddings")


class AstrologyRule(Base):
    """Structured classical astrology rule used by the deterministic Rule Engine."""

    __tablename__ = "astrology_rules"

    id: Mapped[uuid.UUID] = mapped_column(UUIDType, primary_key=True, default=uuid.uuid4)
    rule_code: Mapped[str] = mapped_column(String(80), unique=True, nullable=False, index=True)
    astrology_system: Mapped[AstrologySystem] = mapped_column(
        SAEnum(
            AstrologySystem,
            name="astrology_system",
            values_callable=lambda enum_cls: [m.value for m in enum_cls],
            native_enum=False,
            length=48,
        ),
        nullable=False,
        index=True,
    )
    category: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    condition_json: Mapped[dict[str, Any]] = mapped_column(JSONBType, nullable=False)
    interpretation_template: Mapped[str] = mapped_column(Text, nullable=False)
    source_id: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType, ForeignKey("knowledge_sources.id", ondelete="SET NULL"), nullable=True
    )
    chapter_verse: Mapped[str | None] = mapped_column(String(120), nullable=True)
    approval_status: Mapped[KnowledgeApprovalStatus] = mapped_column(
        SAEnum(
            KnowledgeApprovalStatus,
            name="knowledge_approval_status",
            values_callable=lambda enum_cls: [m.value for m in enum_cls],
            native_enum=False,
            length=32,
        ),
        default=KnowledgeApprovalStatus.APPROVED,
        nullable=False,
        index=True,
    )
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    approved_by: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
