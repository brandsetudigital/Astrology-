"""SQLAlchemy models for the Verified Remedies Catalog, Rules, and Case Remedies."""

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy import Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, JSONBType, UUIDType
from app.core.enums import AstrologySystem, KnowledgeApprovalStatus, RemedyCategory, ReviewStatus


def _utcnow() -> datetime:
    return datetime.now(UTC)


class Remedy(Base):
    """Master catalog of verified traditional remedies."""

    __tablename__ = "remedies"

    id: Mapped[uuid.UUID] = mapped_column(UUIDType, primary_key=True, default=uuid.uuid4)
    remedy_code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    remedy_name: Mapped[str] = mapped_column(String(180), nullable=False)
    remedy_type: Mapped[RemedyCategory] = mapped_column(
        SAEnum(
            RemedyCategory,
            name="remedy_category",
            values_callable=lambda enum_cls: [m.value for m in enum_cls],
            native_enum=False,
            length=32,
        ),
        nullable=False,
        index=True,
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
    related_planet: Mapped[str | None] = mapped_column(String(32), nullable=True, index=True)
    traditional_purpose: Mapped[str] = mapped_column(Text, nullable=False)
    instructions: Mapped[str] = mapped_column(Text, nullable=False)
    materials: Mapped[list[str]] = mapped_column(JSONBType, default=list, nullable=False)
    day_and_time: Mapped[str | None] = mapped_column(String(160), nullable=True)
    duration: Mapped[str | None] = mapped_column(String(120), nullable=True)
    precautions: Mapped[str] = mapped_column(Text, nullable=False)
    alternative_remedy: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_reference: Mapped[str] = mapped_column(String(255), nullable=False)
    cost_tier: Mapped[str] = mapped_column(String(32), default="low_or_free", nullable=False)
    mantra_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    repetition_count: Mapped[str | None] = mapped_column(String(64), nullable=True)
    estimated_cost: Mapped[str | None] = mapped_column(String(64), nullable=True)
    verification_status: Mapped[str] = mapped_column(String(32), default="expert_verified", nullable=False)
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
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    rules = relationship("RemedyRule", back_populates="remedy", cascade="all, delete-orphan")


class RemedyRule(Base):
    """Deterministic eligibility and conflict rule mapping chart conditions to a Remedy."""

    __tablename__ = "remedy_rules"

    id: Mapped[uuid.UUID] = mapped_column(UUIDType, primary_key=True, default=uuid.uuid4)
    remedy_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType, ForeignKey("remedies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    condition_name: Mapped[str] = mapped_column(String(160), nullable=False)
    astrology_system: Mapped[AstrologySystem] = mapped_column(
        SAEnum(
            AstrologySystem,
            name="astrology_system",
            values_callable=lambda enum_cls: [m.value for m in enum_cls],
            native_enum=False,
            length=48,
        ),
        nullable=False,
    )
    planet: Mapped[str | None] = mapped_column(String(32), nullable=True)
    dosha_name: Mapped[str | None] = mapped_column(String(64), nullable=True)
    problem_category: Mapped[str | None] = mapped_column(String(64), nullable=True)
    condition_json: Mapped[dict[str, Any]] = mapped_column(JSONBType, nullable=False)
    exception_json: Mapped[dict[str, Any] | None] = mapped_column(JSONBType, nullable=True)
    conflicting_remedy_codes: Mapped[list[str] | None] = mapped_column(JSONBType, nullable=True)
    priority: Mapped[int] = mapped_column(Integer, default=50, nullable=False)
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

    remedy = relationship("Remedy", back_populates="rules")


class CustomerRemedy(Base):
    """Case-specific recommended remedy awaiting or having received Astrologer approval."""

    __tablename__ = "customer_remedies"

    id: Mapped[uuid.UUID] = mapped_column(UUIDType, primary_key=True, default=uuid.uuid4)
    case_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType, ForeignKey("customer_cases.id", ondelete="CASCADE"), nullable=False, index=True
    )
    customer_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType, ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    remedy_id: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType, ForeignKey("remedies.id", ondelete="SET NULL"), nullable=True
    )
    combined_analysis_id: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType, ForeignKey("combined_analysis.id", ondelete="SET NULL"), nullable=True
    )
    remedy_code: Mapped[str] = mapped_column(String(64), nullable=False)
    remedy_name: Mapped[str] = mapped_column(String(180), nullable=False)
    remedy_type: Mapped[str] = mapped_column(String(32), nullable=False)
    astrology_system: Mapped[str] = mapped_column(String(48), nullable=False)
    related_planet_or_rule: Mapped[str] = mapped_column(String(120), nullable=False)
    reason_for_selection: Mapped[str] = mapped_column(Text, nullable=False)
    traditional_purpose: Mapped[str] = mapped_column(Text, nullable=False)
    instructions: Mapped[str] = mapped_column(Text, nullable=False)
    materials: Mapped[list[str]] = mapped_column(JSONBType, default=list, nullable=False)
    day_and_time: Mapped[str | None] = mapped_column(String(160), nullable=True)
    duration: Mapped[str | None] = mapped_column(String(120), nullable=True)
    precautions: Mapped[str] = mapped_column(Text, nullable=False)
    alternative_remedy: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_reference: Mapped[str] = mapped_column(String(255), nullable=False)
    mantra_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    repetition_count: Mapped[str | None] = mapped_column(String(64), nullable=True)
    estimated_cost: Mapped[str | None] = mapped_column(String(64), nullable=True)
    verification_status: Mapped[str] = mapped_column(String(32), default="expert_verified", nullable=False)
    conflicts_detected: Mapped[list[str] | None] = mapped_column(JSONBType, nullable=True)
    approval_status: Mapped[ReviewStatus] = mapped_column(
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
    review_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class RemedyExecutionHistory(Base):
    """Audit trail of remedy lifecycle events (drafted, modified, approved, rejected, followed up)."""

    __tablename__ = "remedy_execution_history"

    id: Mapped[uuid.UUID] = mapped_column(UUIDType, primary_key=True, default=uuid.uuid4)
    customer_remedy_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType, ForeignKey("customer_remedies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    case_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType, ForeignKey("customer_cases.id", ondelete="CASCADE"), nullable=False, index=True
    )
    customer_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType, ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    event_type: Mapped[str] = mapped_column(String(48), nullable=False)
    actor_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    snapshot_json: Mapped[dict[str, Any] | None] = mapped_column(JSONBType, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
