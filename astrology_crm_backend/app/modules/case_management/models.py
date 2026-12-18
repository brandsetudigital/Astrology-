"""SQLAlchemy models for customer consultation cases and status transition history."""

import uuid
from datetime import UTC, datetime

from sqlalchemy import DateTime, ForeignKey, String, Text
from sqlalchemy import Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, UUIDType
from app.core.enums import CasePriority, CaseStatus


def _utcnow() -> datetime:
    return datetime.now(UTC)


class CustomerCase(Base):
    """Consultation case tying a customer, telecaller, and assigned astrologer."""

    __tablename__ = "customer_cases"

    id: Mapped[uuid.UUID] = mapped_column(
        UUIDType, primary_key=True, default=uuid.uuid4
    )
    case_number: Mapped[str] = mapped_column(
        String(32), unique=True, index=True, nullable=False
    )
    customer_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType,
        ForeignKey("customers.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    telecaller_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType,
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    assigned_astrologer_id: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType,
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    case_type: Mapped[str] = mapped_column(
        String(64), default="general_consultation", nullable=False
    )
    priority: Mapped[CasePriority] = mapped_column(
        SAEnum(
            CasePriority,
            name="case_priority",
            values_callable=lambda enum_cls: [m.value for m in enum_cls],
            native_enum=False,
            length=24,
        ),
        default=CasePriority.MEDIUM,
        nullable=False,
    )
    consultation_language: Mapped[str] = mapped_column(
        String(32), default="en", nullable=False
    )
    case_status: Mapped[CaseStatus] = mapped_column(
        SAEnum(
            CaseStatus,
            name="case_status",
            values_callable=lambda enum_cls: [m.value for m in enum_cls],
            native_enum=False,
            length=48,
        ),
        default=CaseStatus.NEW,
        nullable=False,
        index=True,
    )
    problem_summary: Mapped[str | None] = mapped_column(Text, nullable=True)

    assigned_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    analysis_started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    analysis_completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    consultation_completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )

    customer = relationship("Customer", back_populates="cases")
    problems = relationship("CustomerProblem", back_populates="case")
    status_history = relationship(
        "CaseStatusHistory",
        back_populates="case",
        cascade="all, delete-orphan",
        order_by="CaseStatusHistory.created_at.desc()",
    )
    assignments = relationship(
        "CaseAssignment",
        back_populates="case",
        cascade="all, delete-orphan",
        order_by="CaseAssignment.assigned_at.desc()",
    )


class CaseStatusHistory(Base):
    """Audit log of all case status transitions."""

    __tablename__ = "case_status_history"

    id: Mapped[uuid.UUID] = mapped_column(
        UUIDType, primary_key=True, default=uuid.uuid4
    )
    case_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType,
        ForeignKey("customer_cases.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    from_status: Mapped[CaseStatus | None] = mapped_column(
        SAEnum(
            CaseStatus,
            name="case_status",
            values_callable=lambda enum_cls: [m.value for m in enum_cls],
            native_enum=False,
            length=48,
        ),
        nullable=True,
    )
    to_status: Mapped[CaseStatus] = mapped_column(
        SAEnum(
            CaseStatus,
            name="case_status",
            values_callable=lambda enum_cls: [m.value for m in enum_cls],
            native_enum=False,
            length=48,
        ),
        nullable=False,
    )
    changed_by: Mapped[uuid.UUID] = mapped_column(
        UUIDType, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False
    )

    case = relationship("CustomerCase", back_populates="status_history")
