"""SQLAlchemy models for Astrologer Reviews (preserving AI originals) and Consultation Notes."""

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


class AstrologerReview(Base):
    """Immutable audit record of Astrologer review and manual corrections vs AI draft."""

    __tablename__ = "astrologer_reviews"

    id: Mapped[uuid.UUID] = mapped_column(UUIDType, primary_key=True, default=uuid.uuid4)
    case_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType, ForeignKey("customer_cases.id", ondelete="CASCADE"), nullable=False, index=True
    )
    combined_analysis_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType, ForeignKey("combined_analysis.id", ondelete="CASCADE"), nullable=False, index=True
    )
    reviewer_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    decision: Mapped[ReviewStatus] = mapped_column(
        SAEnum(
            ReviewStatus,
            name="review_status",
            values_callable=lambda enum_cls: [m.value for m in enum_cls],
            native_enum=False,
            length=32,
        ),
        nullable=False,
    )
    original_ai_snapshot: Mapped[dict[str, Any]] = mapped_column(JSONBType, nullable=False)
    manual_corrections: Mapped[dict[str, Any] | None] = mapped_column(JSONBType, nullable=True)
    review_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class ConsultationNote(Base):
    """Astrologer consultation session notes and customer explanation summary."""

    __tablename__ = "consultation_notes"

    id: Mapped[uuid.UUID] = mapped_column(UUIDType, primary_key=True, default=uuid.uuid4)
    case_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType, ForeignKey("customer_cases.id", ondelete="CASCADE"), nullable=False, index=True
    )
    astrologer_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    language: Mapped[str] = mapped_column(String(32), default="hinglish", nullable=False)
    summary_notes: Mapped[str] = mapped_column(Text, nullable=False)
    customer_feedback: Mapped[str | None] = mapped_column(Text, nullable=True)
    action_items: Mapped[list[str] | None] = mapped_column(JSONBType, nullable=True)
    consultation_duration_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    consultation_datetime: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class ConsultationScript(Base):
    """Structured Astrologer consultation briefing and customer-friendly phone script."""

    __tablename__ = "consultation_scripts"

    id: Mapped[uuid.UUID] = mapped_column(UUIDType, primary_key=True, default=uuid.uuid4)
    case_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType, ForeignKey("customer_cases.id", ondelete="CASCADE"), nullable=False, index=True
    )
    customer_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType, ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    life_analysis_run_id: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType, ForeignKey("life_analysis_runs.id", ondelete="SET NULL"), nullable=True
    )
    birth_profile_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    calculation_run_id: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType, ForeignKey("calculation_runs.id", ondelete="SET NULL"), nullable=True
    )
    astrology_module: Mapped[str] = mapped_column(String(48), default="consultation_assistant", nullable=False)
    rule_version: Mapped[str] = mapped_column(String(32), default="v2.0", nullable=False)
    knowledge_source: Mapped[str | None] = mapped_column(String(255), nullable=True)
    language: Mapped[str] = mapped_column(String(32), default="hinglish", nullable=False)
    situation_summary: Mapped[str] = mapped_column(Text, nullable=False)
    reported_problems: Mapped[list[dict[str, Any]]] = mapped_column(JSONBType, default=list, nullable=False)
    calculation_findings: Mapped[list[str]] = mapped_column(JSONBType, default=list, nullable=False)
    traditional_interpretations: Mapped[list[str]] = mapped_column(JSONBType, default=list, nullable=False)
    method_differences: Mapped[list[str]] = mapped_column(JSONBType, default=list, nullable=False)
    confirmation_questions: Mapped[list[str]] = mapped_column(JSONBType, default=list, nullable=False)
    missing_information: Mapped[list[str]] = mapped_column(JSONBType, default=list, nullable=False)
    explanation_order: Mapped[list[str]] = mapped_column(JSONBType, default=list, nullable=False)
    approved_remedies: Mapped[list[dict[str, Any]]] = mapped_column(JSONBType, default=list, nullable=False)
    practical_guidance: Mapped[list[str]] = mapped_column(JSONBType, default=list, nullable=False)
    follow_up_points: Mapped[list[str]] = mapped_column(JSONBType, default=list, nullable=False)
    customer_friendly_script: Mapped[str] = mapped_column(Text, nullable=False)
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
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    approved_by: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )
