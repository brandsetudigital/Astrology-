"""SQLAlchemy model for normalized, versioned customer birth profiles."""

import uuid
from datetime import UTC, date, datetime, time

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    Time,
)
from sqlalchemy import (
    Enum as SAEnum,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, UUIDType
from app.core.enums import BirthTimeAccuracy


def _utcnow() -> datetime:
    return datetime.now(UTC)


class CustomerBirthProfile(Base):
    """Normalized, versioned birth profile enabling safe recalculations."""

    __tablename__ = "customer_birth_profiles"

    id: Mapped[uuid.UUID] = mapped_column(
        UUIDType, primary_key=True, default=uuid.uuid4
    )
    customer_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType,
        ForeignKey("customers.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    is_current: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    date_of_birth: Mapped[date] = mapped_column(Date, nullable=False)
    birth_time: Mapped[time | None] = mapped_column(Time, nullable=True)
    birth_time_accuracy: Mapped[BirthTimeAccuracy] = mapped_column(
        SAEnum(
            BirthTimeAccuracy,
            name="birth_time_accuracy",
            values_callable=lambda enum_cls: [m.value for m in enum_cls],
            native_enum=False,
            length=32,
        ),
        default=BirthTimeAccuracy.UNKNOWN,
        nullable=False,
    )
    birth_time_precision: Mapped[str | None] = mapped_column(String(64), nullable=True)
    birth_place: Mapped[str] = mapped_column(String(255), nullable=False)
    village: Mapped[str | None] = mapped_column(String(120), nullable=True)
    tehsil: Mapped[str | None] = mapped_column(String(120), nullable=True)
    district: Mapped[str | None] = mapped_column(String(120), nullable=True)
    city: Mapped[str | None] = mapped_column(String(120), nullable=True)
    state: Mapped[str | None] = mapped_column(String(120), nullable=True)
    country: Mapped[str | None] = mapped_column(String(120), nullable=True)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    iana_timezone: Mapped[str] = mapped_column(String(64), nullable=False)
    utc_birth_datetime: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    correction_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    recorded_by: Mapped[uuid.UUID] = mapped_column(
        UUIDType, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False
    )

    customer = relationship("Customer", back_populates="birth_profiles")
