"""SQLAlchemy model for generated approved Consultation PDF Reports."""

import uuid
from datetime import UTC, datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, UUIDType


def _utcnow() -> datetime:
    return datetime.now(UTC)


class CustomerReport(Base):
    """Stored private PDF consultation report generated from approved analysis & remedies."""

    __tablename__ = "customer_reports"

    id: Mapped[uuid.UUID] = mapped_column(UUIDType, primary_key=True, default=uuid.uuid4)
    case_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType, ForeignKey("customer_cases.id", ondelete="CASCADE"), nullable=False, index=True
    )
    customer_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType, ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    combined_analysis_id: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType, ForeignKey("combined_analysis.id", ondelete="RESTRICT"), nullable=True
    )
    life_analysis_run_id: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType, ForeignKey("life_analysis_runs.id", ondelete="SET NULL"), nullable=True
    )
    report_number: Mapped[str] = mapped_column(String(48), unique=True, nullable=False, index=True)
    report_type: Mapped[str] = mapped_column(String(48), default="consultation_summary", nullable=False)
    template_key: Mapped[str] = mapped_column(String(48), default="standard", nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    language: Mapped[str] = mapped_column(String(32), default="en", nullable=False)
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(512), unique=True, nullable=False)
    sha256_checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    is_approved_snapshot: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    generated_by: Mapped[uuid.UUID] = mapped_column(
        UUIDType, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class ReportVersion(Base):
    """Immutable version history tracking for generated and regenerated PDF reports."""

    __tablename__ = "report_versions"

    id: Mapped[uuid.UUID] = mapped_column(UUIDType, primary_key=True, default=uuid.uuid4)
    report_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType, ForeignKey("customer_reports.id", ondelete="CASCADE"), nullable=False, index=True
    )
    case_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType, ForeignKey("customer_cases.id", ondelete="CASCADE"), nullable=False, index=True
    )
    version_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    report_type: Mapped[str] = mapped_column(String(48), nullable=False)
    template_key: Mapped[str] = mapped_column(String(48), nullable=False)
    language: Mapped[str] = mapped_column(String(32), nullable=False)
    renderer: Mapped[str] = mapped_column(String(48), nullable=False)
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(512), nullable=False)
    sha256_checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    is_approved_snapshot: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    generated_by: Mapped[uuid.UUID] = mapped_column(
        UUIDType, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
