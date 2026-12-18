"""SQLAlchemy model for customer-reported problems and consultation questions."""

import uuid
from datetime import UTC, date, datetime

from sqlalchemy import Date, DateTime, ForeignKey, String, Text
from sqlalchemy import Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, UUIDType
from app.core.enums import CasePriority, ProblemCategory, ProblemStatus


def _utcnow() -> datetime:
    return datetime.now(UTC)


class CustomerProblem(Base):
    """Customer-reported factual problems and specific consultation questions."""

    __tablename__ = "customer_problems"

    id: Mapped[uuid.UUID] = mapped_column(
        UUIDType, primary_key=True, default=uuid.uuid4
    )
    customer_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType,
        ForeignKey("customers.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    case_id: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType,
        ForeignKey("customer_cases.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    category: Mapped[ProblemCategory] = mapped_column(
        SAEnum(
            ProblemCategory,
            name="problem_category",
            values_callable=lambda enum_cls: [m.value for m in enum_cls],
            native_enum=False,
            length=48,
        ),
        nullable=False,
        index=True,
    )
    problem_title: Mapped[str] = mapped_column(String(200), nullable=False)
    detailed_description: Mapped[str] = mapped_column(Text, nullable=False)
    problem_start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    customer_question: Mapped[str] = mapped_column(Text, nullable=False)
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
    recorded_by: Mapped[uuid.UUID] = mapped_column(
        UUIDType, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    status: Mapped[ProblemStatus] = mapped_column(
        SAEnum(
            ProblemStatus,
            name="problem_status",
            values_callable=lambda enum_cls: [m.value for m in enum_cls],
            native_enum=False,
            length=24,
        ),
        default=ProblemStatus.ACTIVE,
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False
    )

    customer = relationship("Customer", back_populates="problems")
    case = relationship("CustomerCase", back_populates="problems")
