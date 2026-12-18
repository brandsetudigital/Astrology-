"""SQLAlchemy models for configurable eBook Packages, Templates, Books, and Monthly Chapters."""

import uuid
from datetime import UTC, date, datetime
from typing import Any

from sqlalchemy import Boolean, Date, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy import Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, JSONBType, UUIDType
from app.core.enums import EbookStatus


def _utcnow() -> datetime:
    return datetime.now(UTC)


class EbookPackage(Base):
    """Configurable duration-based report package (3M, 6M, 1Y, Custom)."""

    __tablename__ = "ebook_packages"

    id: Mapped[uuid.UUID] = mapped_column(UUIDType, primary_key=True, default=uuid.uuid4)
    code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    duration_months: Mapped[int] = mapped_column(Integer, nullable=False)
    price_inr: Mapped[float] = mapped_column(Float, nullable=False)
    discount_percent: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    included_sections: Mapped[list[str]] = mapped_column(JSONBType, default=list, nullable=False)
    default_template_key: Mapped[str] = mapped_column(String(64), default="royal_gold", nullable=False)
    target_pages: Mapped[str] = mapped_column(String(48), default="20-30 pages", nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)


class EbookTemplate(Base):
    """Customizable PDF eBook design preset (colors, fonts, logo, sections)."""

    __tablename__ = "ebook_templates"

    id: Mapped[uuid.UUID] = mapped_column(UUIDType, primary_key=True, default=uuid.uuid4)
    template_key: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    theme_key: Mapped[str] = mapped_column(String(64), default="royal_gold", nullable=False)
    primary_color: Mapped[str] = mapped_column(String(16), default="#0B1026", nullable=False)
    accent_color: Mapped[str] = mapped_column(String(16), default="#D4AF37", nullable=False)
    font_family: Mapped[str] = mapped_column(String(64), default="Nirmala / NotoSansDevanagari", nullable=False)
    logo_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    header_text: Mapped[str] = mapped_column(String(200), default="ideologyby_osho", nullable=False)
    footer_text: Mapped[str] = mapped_column(String(200), default="ideologyby_osho | Vedic Astrology eBook", nullable=False)
    sections_config: Mapped[list[str]] = mapped_column(JSONBType, default=list, nullable=False)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)


class EbookBook(Base):
    """Personalized duration-based eBook instance generated for a customer."""

    __tablename__ = "ebooks"

    id: Mapped[uuid.UUID] = mapped_column(UUIDType, primary_key=True, default=uuid.uuid4)
    ebook_code: Mapped[str] = mapped_column(String(48), unique=True, nullable=False, index=True)
    customer_id: Mapped[uuid.UUID] = mapped_column(UUIDType, ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True)
    case_id: Mapped[uuid.UUID | None] = mapped_column(UUIDType, ForeignKey("customer_cases.id", ondelete="SET NULL"), nullable=True, index=True)
    package_id: Mapped[uuid.UUID | None] = mapped_column(UUIDType, ForeignKey("ebook_packages.id", ondelete="SET NULL"), nullable=True)
    template_id: Mapped[uuid.UUID | None] = mapped_column(UUIDType, ForeignKey("ebook_templates.id", ondelete="SET NULL"), nullable=True)
    life_analysis_run_id: Mapped[uuid.UUID | None] = mapped_column(UUIDType, ForeignKey("life_analysis_runs.id", ondelete="SET NULL"), nullable=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    language: Mapped[str] = mapped_column(String(16), default="hi", nullable=False)
    duration_months: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    design_theme: Mapped[str] = mapped_column(String(64), default="royal_gold", nullable=False)
    selected_topics: Mapped[list[str]] = mapped_column(JSONBType, default=list, nullable=False)
    astrologer_name: Mapped[str] = mapped_column(String(150), default="Assigned Astrologer", nullable=False)
    custom_intro: Mapped[str | None] = mapped_column(Text, nullable=True)
    custom_conclusion: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[EbookStatus] = mapped_column(
        SAEnum(EbookStatus, name="ebook_status", values_callable=lambda c: [m.value for m in c], native_enum=False, length=32),
        default=EbookStatus.READY,
        nullable=False,
        index=True,
    )
    progress_percent: Mapped[int] = mapped_column(Integer, default=100, nullable=False)
    preview_pdf_key: Mapped[str | None] = mapped_column(String(512), nullable=True)
    final_pdf_key: Mapped[str | None] = mapped_column(String(512), nullable=True)
    final_pdf_size_bytes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUIDType, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    approved_by: Mapped[uuid.UUID | None] = mapped_column(UUIDType, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)

    chapters = relationship("MonthlyChapter", back_populates="ebook", cascade="all, delete-orphan", order_by="MonthlyChapter.month_index")


class MonthlyChapter(Base):
    """Distinct astrologically calculated month-by-month chapter belonging to an EbookBook."""

    __tablename__ = "monthly_chapters"

    id: Mapped[uuid.UUID] = mapped_column(UUIDType, primary_key=True, default=uuid.uuid4)
    ebook_id: Mapped[uuid.UUID] = mapped_column(UUIDType, ForeignKey("ebooks.id", ondelete="CASCADE"), nullable=False, index=True)
    month_index: Mapped[int] = mapped_column(Integer, nullable=False)
    month_label: Mapped[str] = mapped_column(String(64), nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    active_mahadasha: Mapped[str] = mapped_column(String(32), nullable=False)
    active_antardasha: Mapped[str] = mapped_column(String(32), nullable=False)
    transit_highlights: Mapped[list[dict[str, Any]]] = mapped_column(JSONBType, default=list, nullable=False)
    overview_text: Mapped[str] = mapped_column(Text, nullable=False)
    career_text: Mapped[str] = mapped_column(Text, nullable=False)
    finance_text: Mapped[str] = mapped_column(Text, nullable=False)
    relationships_text: Mapped[str] = mapped_column(Text, nullable=False)
    family_text: Mapped[str] = mapped_column(Text, nullable=False)
    wellness_text: Mapped[str] = mapped_column(Text, nullable=False)
    remedies_text: Mapped[str] = mapped_column(Text, nullable=False)
    action_plan_text: Mapped[str] = mapped_column(Text, nullable=False)
    significant_dates: Mapped[list[dict[str, Any]]] = mapped_column(JSONBType, default=list, nullable=False)
    is_edited: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    edited_by: Mapped[uuid.UUID | None] = mapped_column(UUIDType, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)

    ebook = relationship("EbookBook", back_populates="chapters")
