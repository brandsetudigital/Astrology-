"""SQLAlchemy model for scheduled customer follow-ups."""

import uuid
from datetime import UTC, date, datetime, time

from sqlalchemy import Date, DateTime, ForeignKey, Text, Time
from sqlalchemy import Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, UUIDType
from app.core.enums import FollowUpStatus


def _utcnow() -> datetime:
    return datetime.now(UTC)


class FollowUp(Base):
    """Scheduled follow-up task assigned to a telecaller or astrologer."""

    __tablename__ = "follow_ups"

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
        ForeignKey("customer_cases.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    assigned_employee_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType,
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    created_by: Mapped[uuid.UUID] = mapped_column(
        UUIDType, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    follow_up_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    follow_up_time: Mapped[time | None] = mapped_column(Time, nullable=True)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[FollowUpStatus] = mapped_column(
        SAEnum(
            FollowUpStatus,
            name="follow_up_status",
            values_callable=lambda enum_cls: [m.value for m in enum_cls],
            native_enum=False,
            length=32,
        ),
        default=FollowUpStatus.SCHEDULED,
        nullable=False,
        index=True,
    )
    outcome: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )
