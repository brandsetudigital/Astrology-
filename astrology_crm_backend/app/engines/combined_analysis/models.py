"""SQLAlchemy models for Combined Multi-Astrology Analyses and Astrologer AI Q&A Messages."""

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy import Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, JSONBType, UUIDType
from app.core.enums import ReviewStatus


def _utcnow() -> datetime:
    return datetime.now(UTC)


class CombinedAnalysis(Base):
    """Structured multi-astrology combined consultation analysis (initially DRAFT)."""

    __tablename__ = "combined_analysis"

    id: Mapped[uuid.UUID] = mapped_column(UUIDType, primary_key=True, default=uuid.uuid4)
    case_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType, ForeignKey("customer_cases.id", ondelete="CASCADE"), nullable=False, index=True
    )
    customer_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType, ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    calculation_run_id: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType, ForeignKey("calculation_runs.id", ondelete="SET NULL"), nullable=True
    )
    analysis_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    question: Mapped[str | None] = mapped_column(Text, nullable=True)
    language: Mapped[str] = mapped_column(String(32), default="en", nullable=False)
    analysis_mode: Mapped[str] = mapped_column(String(48), default="all_applicable", nullable=False)
    response_payload: Mapped[dict[str, Any]] = mapped_column(JSONBType, nullable=False)
    review_status: Mapped[ReviewStatus] = mapped_column(
        SAEnum(
            ReviewStatus,
            name="review_status",
            values_callable=lambda enum_cls: [m.value for m in enum_cls],
            native_enum=False,
            length=32,
        ),
        default=ReviewStatus.DRAFT,
        nullable=False,
        index=True,
    )
    created_by: Mapped[uuid.UUID] = mapped_column(
        UUIDType, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    approved_by: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class AstrologerAIMessage(Base):
    """Persisted AI Assistant Q&A conversation history per case."""

    __tablename__ = "astrologer_ai_messages"

    id: Mapped[uuid.UUID] = mapped_column(UUIDType, primary_key=True, default=uuid.uuid4)
    case_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType, ForeignKey("customer_cases.id", ondelete="CASCADE"), nullable=False, index=True
    )
    astrologer_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    combined_analysis_id: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType, ForeignKey("combined_analysis.id", ondelete="SET NULL"), nullable=True
    )
    question: Mapped[str] = mapped_column(Text, nullable=False)
    language: Mapped[str] = mapped_column(String(32), default="hinglish", nullable=False)
    analysis_mode: Mapped[str] = mapped_column(String(48), default="all_applicable", nullable=False)
    question_classification: Mapped[dict[str, Any]] = mapped_column(JSONBType, nullable=False)
    selected_modules: Mapped[list[str]] = mapped_column(JSONBType, nullable=False)
    response_payload: Mapped[dict[str, Any]] = mapped_column(JSONBType, nullable=False)
    model_name: Mapped[str | None] = mapped_column(String(64), nullable=True)
    token_usage: Mapped[dict[str, Any] | None] = mapped_column(JSONBType, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
