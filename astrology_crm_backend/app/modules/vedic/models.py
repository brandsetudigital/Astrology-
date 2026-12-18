"""SQLAlchemy ORM models for immutable, versioned Astrology calculations and results."""

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy import (
    Enum as SAEnum,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, UUIDType
from app.core.enums import AstrologySystem, ModuleStatus


def _utcnow() -> datetime:
    return datetime.now(UTC)


class AstrologySystemCatalog(Base):
    """Registry of supported astrology systems and their metadata."""

    __tablename__ = "astrology_systems"

    id: Mapped[uuid.UUID] = mapped_column(
        UUIDType, primary_key=True, default=uuid.uuid4
    )
    system_key: Mapped[AstrologySystem] = mapped_column(
        SAEnum(
            AstrologySystem,
            name="astrology_system",
            values_callable=lambda enum_cls: [m.value for m in enum_cls],
            native_enum=False,
            length=48,
        ),
        unique=True,
        nullable=False,
    )
    display_name: Mapped[str] = mapped_column(String(120), nullable=False)
    category: Mapped[str] = mapped_column(String(48), nullable=False)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    requires_birth_time: Mapped[bool] = mapped_column(
        Boolean, default=True, nullable=False
    )
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False
    )


class CalculationConfig(Base):
    """Named calculation presets (e.g., Vedic Lahiri Whole Sign, KP Placidus)."""

    __tablename__ = "calculation_configs"

    id: Mapped[uuid.UUID] = mapped_column(
        UUIDType, primary_key=True, default=uuid.uuid4
    )
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    ayanamsa_mode: Mapped[str] = mapped_column(String(32), nullable=False)
    house_system: Mapped[str] = mapped_column(String(32), nullable=False)
    node_type: Mapped[str] = mapped_column(String(16), default="mean", nullable=False)
    settings_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False
    )


class CalculationRun(Base):
    """Immutable, versioned record of an executed astronomical/astrological calculation."""

    __tablename__ = "calculation_runs"

    id: Mapped[uuid.UUID] = mapped_column(
        UUIDType, primary_key=True, default=uuid.uuid4
    )
    customer_id: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType,
        ForeignKey("customers.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    case_id: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType,
        ForeignKey("customer_cases.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    birth_profile_id: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType,
        ForeignKey("customer_birth_profiles.id", ondelete="SET NULL"),
        nullable=True,
    )
    requested_by: Mapped[uuid.UUID] = mapped_column(
        UUIDType, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    run_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    input_hash: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    engine_name: Mapped[str] = mapped_column(String(64), nullable=False)
    engine_version: Mapped[str] = mapped_column(String(32), nullable=False)
    calculation_settings: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    julian_day: Mapped[float | None] = mapped_column(Float, nullable=True)
    birth_time_known: Mapped[bool] = mapped_column(
        Boolean, default=True, nullable=False
    )
    is_invalidated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    invalidated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    invalidated_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False, index=True
    )

    kundli_charts = relationship(
        "KundliChart", back_populates="calculation_run", cascade="all, delete-orphan"
    )
    individual_results = relationship(
        "IndividualAstrologyResult",
        back_populates="calculation_run",
        cascade="all, delete-orphan",
    )


class KundliChart(Base):
    """Persisted Janam Kundli / natal chart linked to an immutable CalculationRun."""

    __tablename__ = "kundli_charts"

    id: Mapped[uuid.UUID] = mapped_column(
        UUIDType, primary_key=True, default=uuid.uuid4
    )
    calculation_run_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType,
        ForeignKey("calculation_runs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    customer_id: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType, ForeignKey("customers.id", ondelete="CASCADE"), nullable=True, index=True
    )
    case_id: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType, ForeignKey("customer_cases.id", ondelete="CASCADE"), nullable=True, index=True
    )
    ayanamsa_mode: Mapped[str] = mapped_column(String(32), nullable=False)
    ayanamsa_value: Mapped[float] = mapped_column(Float, nullable=False)
    house_system: Mapped[str] = mapped_column(String(32), nullable=False)
    ascendant_longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    ascendant_rashi: Mapped[str | None] = mapped_column(String(32), nullable=True)
    moon_rashi: Mapped[str | None] = mapped_column(String(32), nullable=True)
    moon_nakshatra: Mapped[str | None] = mapped_column(String(48), nullable=True)
    chart_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False
    )

    calculation_run = relationship("CalculationRun", back_populates="kundli_charts")
    planet_positions = relationship(
        "PlanetPosition", back_populates="kundli_chart", cascade="all, delete-orphan"
    )
    house_positions = relationship(
        "HousePosition", back_populates="kundli_chart", cascade="all, delete-orphan"
    )
    divisional_charts = relationship(
        "DivisionalChart", back_populates="kundli_chart", cascade="all, delete-orphan"
    )
    dasha_periods = relationship(
        "DashaPeriod", back_populates="kundli_chart", cascade="all, delete-orphan"
    )


class PlanetPosition(Base):
    """Normalized planetary position row belonging to a KundliChart."""

    __tablename__ = "planet_positions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUIDType, primary_key=True, default=uuid.uuid4
    )
    kundli_chart_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType,
        ForeignKey("kundli_charts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    planet_name: Mapped[str] = mapped_column(String(24), nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    speed_longitude: Mapped[float] = mapped_column(Float, nullable=False)
    is_retrograde: Mapped[bool] = mapped_column(Boolean, nullable=False)
    rashi_name: Mapped[str] = mapped_column(String(32), nullable=False)
    degree_in_rashi: Mapped[float] = mapped_column(Float, nullable=False)
    nakshatra_name: Mapped[str] = mapped_column(String(48), nullable=False)
    nakshatra_pada: Mapped[int] = mapped_column(Integer, nullable=False)
    house_number: Mapped[int | None] = mapped_column(Integer, nullable=True)

    kundli_chart = relationship("KundliChart", back_populates="planet_positions")


class HousePosition(Base):
    """Normalized house cusp row belonging to a KundliChart."""

    __tablename__ = "house_positions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUIDType, primary_key=True, default=uuid.uuid4
    )
    kundli_chart_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType,
        ForeignKey("kundli_charts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    house_number: Mapped[int] = mapped_column(Integer, nullable=False)
    cusp_longitude: Mapped[float] = mapped_column(Float, nullable=False)
    rashi_name: Mapped[str] = mapped_column(String(32), nullable=False)
    rashi_lord: Mapped[str] = mapped_column(String(24), nullable=False)

    kundli_chart = relationship("KundliChart", back_populates="house_positions")


class DivisionalChart(Base):
    """Shodashavarga divisional chart (D1..D60) snapshot."""

    __tablename__ = "divisional_charts"

    id: Mapped[uuid.UUID] = mapped_column(
        UUIDType, primary_key=True, default=uuid.uuid4
    )
    kundli_chart_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType,
        ForeignKey("kundli_charts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    division_code: Mapped[str] = mapped_column(String(8), nullable=False)
    division_name: Mapped[str] = mapped_column(String(64), nullable=False)
    chart_data: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)

    kundli_chart = relationship("KundliChart", back_populates="divisional_charts")


class DashaPeriod(Base):
    """Calculated Dasha / Antardasha / Pratyantardasha period row."""

    __tablename__ = "dasha_periods"

    id: Mapped[uuid.UUID] = mapped_column(
        UUIDType, primary_key=True, default=uuid.uuid4
    )
    kundli_chart_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType,
        ForeignKey("kundli_charts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    dasha_system: Mapped[str] = mapped_column(String(32), nullable=False)
    level: Mapped[int] = mapped_column(Integer, nullable=False)
    lord: Mapped[str] = mapped_column(String(32), nullable=False)
    parent_lord: Mapped[str | None] = mapped_column(String(32), nullable=True)
    start_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    end_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    kundli_chart = relationship("KundliChart", back_populates="dasha_periods")


class TransitRecord(Base):
    """Planetary transit (Gochar) snapshot for a case or target timestamp."""

    __tablename__ = "transit_records"

    id: Mapped[uuid.UUID] = mapped_column(
        UUIDType, primary_key=True, default=uuid.uuid4
    )
    calculation_run_id: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType, ForeignKey("calculation_runs.id", ondelete="SET NULL"), nullable=True
    )
    case_id: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType, ForeignKey("customer_cases.id", ondelete="CASCADE"), nullable=True, index=True
    )
    transit_datetime: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    transit_data: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False
    )


class PanchangRecord(Base):
    """Local Panchang calculation snapshot."""

    __tablename__ = "panchang_records"

    id: Mapped[uuid.UUID] = mapped_column(
        UUIDType, primary_key=True, default=uuid.uuid4
    )
    calculation_run_id: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType, ForeignKey("calculation_runs.id", ondelete="SET NULL"), nullable=True
    )
    target_datetime: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    panchang_data: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False
    )


class NumerologyReport(Base):
    """Persisted Chaldean / Pythagorean / Lo Shu Numerology computation."""

    __tablename__ = "numerology_reports"

    id: Mapped[uuid.UUID] = mapped_column(
        UUIDType, primary_key=True, default=uuid.uuid4
    )
    customer_id: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType, ForeignKey("customers.id", ondelete="CASCADE"), nullable=True, index=True
    )
    case_id: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType, ForeignKey("customer_cases.id", ondelete="CASCADE"), nullable=True, index=True
    )
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    report_data: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False
    )


class CompatibilityReport(Base):
    """Persisted Kundli Milan / Synastry compatibility calculation."""

    __tablename__ = "compatibility_reports"

    id: Mapped[uuid.UUID] = mapped_column(
        UUIDType, primary_key=True, default=uuid.uuid4
    )
    case_id: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType, ForeignKey("customer_cases.id", ondelete="CASCADE"), nullable=True, index=True
    )
    total_score: Mapped[float] = mapped_column(Float, nullable=False)
    max_score: Mapped[float] = mapped_column(Float, default=36.0, nullable=False)
    report_data: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False
    )


class IndividualAstrologyResult(Base):
    """Per-system immutable result record stored for each consultation case run."""

    __tablename__ = "individual_astrology_results"

    id: Mapped[uuid.UUID] = mapped_column(
        UUIDType, primary_key=True, default=uuid.uuid4
    )
    calculation_run_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType,
        ForeignKey("calculation_runs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    case_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType,
        ForeignKey("customer_cases.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    customer_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType,
        ForeignKey("customers.id", ondelete="CASCADE"),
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
    module_status: Mapped[ModuleStatus] = mapped_column(
        SAEnum(
            ModuleStatus,
            name="module_status",
            values_callable=lambda enum_cls: [m.value for m in enum_cls],
            native_enum=False,
            length=32,
        ),
        nullable=False,
    )
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    result_data: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    warnings: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    source_references: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False, index=True
    )

    calculation_run = relationship("CalculationRun", back_populates="individual_results")
