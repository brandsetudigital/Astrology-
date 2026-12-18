"""SQLAlchemy models for third-party astrology providers, capabilities, caching, and API usage logs."""

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, JSONBType, UUIDType


def _utcnow() -> datetime:
    return datetime.now(UTC)


class AstrologyProviderRecord(Base):
    """Registered astrology provider configuration and health status."""

    __tablename__ = "astrology_providers"

    id: Mapped[uuid.UUID] = mapped_column(UUIDType, primary_key=True, default=uuid.uuid4)
    provider_key: Mapped[str] = mapped_column(String(48), unique=True, nullable=False, index=True)
    display_name: Mapped[str] = mapped_column(String(120), nullable=False)
    base_url: Mapped[str | None] = mapped_column(String(255), nullable=True)
    auth_type: Mapped[str] = mapped_column(String(48), nullable=False)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    priority: Mapped[int] = mapped_column(Integer, default=100, nullable=False)
    rate_limit_rpm: Mapped[int] = mapped_column(Integer, default=60, nullable=False)
    cost_per_call_usd: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    health_status: Mapped[str] = mapped_column(String(32), default="unknown", nullable=False)
    last_health_check_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    metadata_json: Mapped[dict[str, Any] | None] = mapped_column(JSONBType, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )

    capabilities = relationship(
        "ProviderCapabilityRecord", back_populates="provider", cascade="all, delete-orphan"
    )


class ProviderCapabilityRecord(Base):
    """Per-feature capability matrix row for each registered provider."""

    __tablename__ = "provider_capabilities"
    __table_args__ = (
        UniqueConstraint("provider_id", "feature_key", name="uq_provider_capability_feature"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUIDType, primary_key=True, default=uuid.uuid4)
    provider_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType,
        ForeignKey("astrology_providers.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    feature_key: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    astrology_system: Mapped[str | None] = mapped_column(String(48), nullable=True)
    is_supported: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    endpoint_path: Mapped[str | None] = mapped_column(String(255), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    provider = relationship("AstrologyProviderRecord", back_populates="capabilities")


class AstrologyCalculationCache(Base):
    """Normalized cached astrology calculations keyed by normalized birth + config hash."""

    __tablename__ = "astrology_calculations"

    id: Mapped[uuid.UUID] = mapped_column(UUIDType, primary_key=True, default=uuid.uuid4)
    cache_key: Mapped[str] = mapped_column(String(128), unique=True, nullable=False, index=True)
    customer_id: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType, ForeignKey("customers.id", ondelete="CASCADE"), nullable=True, index=True
    )
    case_id: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType, ForeignKey("customer_cases.id", ondelete="CASCADE"), nullable=True, index=True
    )
    birth_profile_id: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType, ForeignKey("customer_birth_profiles.id", ondelete="SET NULL"), nullable=True
    )
    provider_name: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    system_key: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    feature_key: Mapped[str] = mapped_column(String(64), nullable=False)
    calculation_settings: Mapped[dict[str, Any]] = mapped_column(JSONBType, nullable=False)
    location_timezone_data: Mapped[dict[str, Any] | None] = mapped_column(JSONBType, nullable=True)
    normalized_result: Mapped[dict[str, Any]] = mapped_column(JSONBType, nullable=False)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class AstrologyApiResponseLog(Base):
    """Cached normalized and optional raw third-party astrology API responses."""

    __tablename__ = "astrology_api_responses"

    id: Mapped[uuid.UUID] = mapped_column(UUIDType, primary_key=True, default=uuid.uuid4)
    provider_name: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    endpoint: Mapped[str] = mapped_column(String(255), nullable=False)
    request_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    response_status: Mapped[int] = mapped_column(Integer, nullable=False)
    normalized_payload: Mapped[dict[str, Any]] = mapped_column(JSONBType, nullable=False)
    raw_payload: Mapped[dict[str, Any] | None] = mapped_column(JSONBType, nullable=True)
    cached_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class ApiUsageLog(Base):
    """Telemetry and cost tracking for external Astrology, Geocoding, and OpenAI APIs."""

    __tablename__ = "api_usage_logs"

    id: Mapped[uuid.UUID] = mapped_column(UUIDType, primary_key=True, default=uuid.uuid4)
    provider_name: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    feature_key: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    endpoint: Mapped[str] = mapped_column(String(255), nullable=False)
    case_id: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType, ForeignKey("customer_cases.id", ondelete="SET NULL"), nullable=True, index=True
    )
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    cache_hit: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    status_code: Mapped[int | None] = mapped_column(Integer, nullable=True)
    latency_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    tokens_used: Mapped[int | None] = mapped_column(Integer, nullable=True)
    estimated_cost_usd: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False, index=True)
