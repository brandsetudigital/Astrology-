"""SQLAlchemy model for telecaller and astrologer call interaction logs."""

import uuid
from datetime import UTC, datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy import Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, UUIDType
from app.core.enums import CallStatus, CallType


def _utcnow() -> datetime:
    return datetime.now(UTC)


class CallLog(Base):
    """Manual or integration-backed call communication record."""

    __tablename__ = "call_logs"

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
    employee_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType,
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    call_type: Mapped[CallType] = mapped_column(
        SAEnum(
            CallType,
            name="call_type",
            values_callable=lambda enum_cls: [m.value for m in enum_cls],
            native_enum=False,
            length=32,
        ),
        nullable=False,
    )
    call_start_time: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    call_end_time: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    duration: Mapped[int | None] = mapped_column(Integer, nullable=True)
    call_status: Mapped[CallStatus] = mapped_column(
        SAEnum(
            CallStatus,
            name="call_status",
            values_callable=lambda enum_cls: [m.value for m in enum_cls],
            native_enum=False,
            length=48,
        ),
        nullable=False,
    )
    call_summary: Mapped[str] = mapped_column(Text, nullable=False)
    customer_response: Mapped[str | None] = mapped_column(Text, nullable=True)
    optional_recording_reference: Mapped[str | None] = mapped_column(
        String(512), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False, index=True
    )
