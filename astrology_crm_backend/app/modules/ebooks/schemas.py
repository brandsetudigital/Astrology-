"""Pydantic schemas for configurable Packages, eBook Templates, Books & Monthly Chapters."""

import uuid
from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class PackageCreate(BaseModel):
    code: str = Field(min_length=2, max_length=32)
    name: str = Field(min_length=2, max_length=120)
    description: str | None = None
    duration_months: int = Field(ge=1, le=36)
    price_inr: float = Field(ge=0.0)
    discount_percent: float = Field(default=0.0, ge=0.0, le=90.0)
    included_sections: list[str] = Field(default_factory=list)
    default_template_key: str = "royal_gold"
    target_pages: str = "20-30 pages"
    sort_order: int = 1
    is_active: bool = True


class PackagePatch(BaseModel):
    name: str | None = None
    description: str | None = None
    duration_months: int | None = Field(default=None, ge=1, le=36)
    price_inr: float | None = Field(default=None, ge=0.0)
    discount_percent: float | None = Field(default=None, ge=0.0, le=90.0)
    included_sections: list[str] | None = None
    default_template_key: str | None = None
    target_pages: str | None = None
    is_active: bool | None = None


class PackageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    name: str
    description: str | None = None
    duration_months: int
    price_inr: float
    discount_percent: float
    included_sections: list[str]
    default_template_key: str
    target_pages: str
    sort_order: int
    is_active: bool
    created_at: datetime


class TemplateCreate(BaseModel):
    template_key: str = Field(min_length=2, max_length=64)
    name: str = Field(min_length=2, max_length=120)
    description: str | None = None
    theme_key: str = "royal_gold"
    primary_color: str = "#0B1026"
    accent_color: str = "#D4AF37"
    font_family: str = "Nirmala / NotoSansDevanagari"
    logo_url: str | None = None
    header_text: str = "ideologyby_osho"
    footer_text: str = "ideologyby_osho | Vedic Astrology eBook"
    sections_config: list[str] = Field(default_factory=list)
    is_default: bool = False
    is_active: bool = True


class TemplatePatch(BaseModel):
    name: str | None = None
    description: str | None = None
    theme_key: str | None = None
    primary_color: str | None = None
    accent_color: str | None = None
    font_family: str | None = None
    logo_url: str | None = None
    header_text: str | None = None
    footer_text: str | None = None
    sections_config: list[str] | None = None
    is_default: bool | None = None
    is_active: bool | None = None


class TemplateResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    template_key: str
    name: str
    description: str | None = None
    theme_key: str
    primary_color: str
    accent_color: str
    font_family: str
    logo_url: str | None = None
    header_text: str
    footer_text: str
    sections_config: list[str]
    is_default: bool
    is_active: bool
    created_at: datetime


class EbookGenerateRequest(BaseModel):
    customer_id: uuid.UUID
    case_id: uuid.UUID | None = None
    package_code: str | None = None
    duration_months: int | None = Field(default=None, ge=1, le=24)
    start_date: date | None = None
    title: str = Field(default="Sampoorna Jeevan Vishleshan eBook", max_length=200)
    language: str = Field(default="hi", pattern="^(en|hi|hinglish|english|hindi)$")
    design_theme: str = "royal_gold"
    selected_topics: list[str] = Field(default_factory=lambda: ["Career", "Finance", "Marriage", "Wellness", "Traditional Remedies"])
    astrologer_name: str | None = None
    custom_intro: str | None = None
    custom_conclusion: str | None = None


class ChapterPatchRequest(BaseModel):
    overview_text: str | None = None
    career_text: str | None = None
    finance_text: str | None = None
    relationships_text: str | None = None
    family_text: str | None = None
    wellness_text: str | None = None
    remedies_text: str | None = None
    action_plan_text: str | None = None


class MonthlyChapterResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    ebook_id: uuid.UUID
    month_index: int
    month_label: str
    start_date: date
    end_date: date
    active_mahadasha: str
    active_antardasha: str
    transit_highlights: list[dict[str, Any]]
    overview_text: str
    career_text: str
    finance_text: str
    relationships_text: str
    family_text: str
    wellness_text: str
    remedies_text: str
    action_plan_text: str
    significant_dates: list[dict[str, Any]]
    is_edited: bool


class EbookResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    ebook_code: str
    customer_id: uuid.UUID
    case_id: uuid.UUID | None = None
    title: str
    language: str
    duration_months: int
    start_date: date
    end_date: date
    design_theme: str
    selected_topics: list[str]
    astrologer_name: str
    status: str
    progress_percent: int
    final_pdf_size_bytes: int | None = None
    created_at: datetime
