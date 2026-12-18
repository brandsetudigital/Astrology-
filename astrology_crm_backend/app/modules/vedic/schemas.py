"""Shared schemas for Phase 2-3 Astrology module requests and standardized responses."""

import uuid
from datetime import date, datetime, time
from typing import Any, Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, Field, field_validator, model_validator

from app.core.enums import AstrologySystem, BirthTimeAccuracy, ModuleStatus
from app.engines.astronomy.schemas import AyanamsaMode, HouseSystem, NodeType
from app.utils.validators import (
    validate_birth_time,
    validate_coordinates,
    validate_date_of_birth,
)


class DirectAstrologyRequest(BaseModel):
    """Flexible input accepting either a case/customer reference OR direct birth coordinates."""

    case_id: uuid.UUID | None = None
    customer_id: uuid.UUID | None = None

    full_name: str | None = Field(default=None, max_length=150)
    gender: str | None = Field(default=None, max_length=32)
    date_of_birth: date | None = None
    birth_place: str | None = Field(default=None, max_length=255)
    birth_time: time | None = None
    birth_time_accuracy: BirthTimeAccuracy = BirthTimeAccuracy.EXACT
    latitude: float | None = None
    longitude: float | None = None
    iana_timezone: str = "Asia/Kolkata"

    ayanamsa: AyanamsaMode = AyanamsaMode.LAHIRI
    house_system: HouseSystem = HouseSystem.WHOLE_SIGN
    node_type: NodeType = NodeType.MEAN
    include_outer_planets: bool = False
    dasha_year_days: Literal[365.2425, 365.25] = 365.25
    target_datetime: datetime | None = None
    target_year: int | None = Field(default=None, ge=1900, le=2200)
    horary_number: int | None = Field(default=None, ge=1, le=249)
    question: str | None = Field(default=None, max_length=2000)
    language: str = Field(default="hi", max_length=16)
    guidance_topics: list[Literal["career", "business", "marriage", "finance", "family", "general_life_analysis"]] = Field(
        default_factory=list, max_length=6,
    )

    @field_validator("date_of_birth", mode="before")
    @classmethod
    def check_dob(cls, value: date | str | None) -> date | None:
        if value is None or value == "":
            return None
        return validate_date_of_birth(value)

    @field_validator("birth_time", mode="before")
    @classmethod
    def check_time(cls, value: time | str | None) -> time | None:
        if value is None or value == "":
            return None
        return validate_birth_time(value)

    @field_validator("iana_timezone")
    @classmethod
    def check_tz(cls, value: str) -> str:
        tz = value.strip()
        try:
            ZoneInfo(tz)
        except ZoneInfoNotFoundError as exc:
            raise ValueError(f"Unknown IANA timezone: {tz}") from exc
        return tz

    @model_validator(mode="after")
    def validate_coords_and_source(self) -> "DirectAstrologyRequest":
        if (self.latitude is None) != (self.longitude is None):
            raise ValueError("Both latitude and longitude must be provided together")
        if self.latitude is not None and self.longitude is not None:
            self.latitude, self.longitude = validate_coordinates(
                self.latitude, self.longitude
            )
        return self


class DirectKundliPdfRequest(DirectAstrologyRequest):
    pdf_language: Literal["hi", "en", "hinglish"] = "hi"
    reported_past_event: str = Field(default="", max_length=240)
    current_concern: str = Field(default="", max_length=240)
    edition_months: Literal[3, 6, 12] = 12
    astrologer_name: str | None = Field(default=None, max_length=150)
    company_name: str = Field(default="ideologyby_osho", max_length=120)


class PartnerBirthInput(BaseModel):
    """Birth details for a single partner in Kundli Milan / Synastry."""

    full_name: str = Field(min_length=1, max_length=150)
    date_of_birth: date
    birth_time: time | None = None
    birth_time_accuracy: BirthTimeAccuracy = BirthTimeAccuracy.EXACT
    latitude: float = Field(ge=-90.0, le=90.0)
    longitude: float = Field(ge=-180.0, le=180.0)
    iana_timezone: str = "Asia/Kolkata"

    @field_validator("date_of_birth", mode="before")
    @classmethod
    def check_dob(cls, value: date | str) -> date:
        return validate_date_of_birth(value)

    @field_validator("birth_time", mode="before")
    @classmethod
    def check_time(cls, value: time | str | None) -> time | None:
        if value is None or value == "":
            return None
        return validate_birth_time(value)


class KundliMilanRequest(BaseModel):
    """Two-partner input for Ashtakoot Kundli Milan compatibility scoring."""

    case_id: uuid.UUID | None = None
    bride: PartnerBirthInput
    groom: PartnerBirthInput


class MuhuratRequest(BaseModel):
    """Input for Muhurat event-specific auspicious window selection."""

    event_type: str = Field(default="general_auspicious", max_length=64)
    start_date: date
    days_ahead: int = Field(default=7, ge=1, le=31)
    latitude: float = Field(ge=-90.0, le=90.0)
    longitude: float = Field(ge=-180.0, le=180.0)
    iana_timezone: str = "Asia/Kolkata"
    person_nakshatra_index: int | None = Field(default=None, ge=0, le=26)
    person_rashi_index: int | None = Field(default=None, ge=0, le=11)


class NumerologyRequest(BaseModel):
    """Input for Chaldean, Pythagorean, and Lo Shu Numerology."""

    case_id: uuid.UUID | None = None
    customer_id: uuid.UUID | None = None
    full_name: str | None = Field(default=None, max_length=150)
    date_of_birth: date | None = None
    business_name: str | None = Field(default=None, max_length=150)
    alternative_names: list[str] | None = None
    partner_name: str | None = Field(default=None, max_length=150)
    partner_dob: date | None = None
    target_date: date | None = None


class NimittaRequest(BaseModel):
    case_id: uuid.UUID | None = None
    omen_description: str | None = Field(default=None, max_length=2000)


class SwapnaRequest(BaseModel):
    case_id: uuid.UUID | None = None
    dream_description: str | None = Field(default=None, max_length=2000)


class VastuRequest(BaseModel):
    case_id: uuid.UUID | None = None
    property_direction: str | None = Field(default=None, max_length=64)
    room_placements: dict[str, str] | None = None
    plot_shape: str | None = Field(default=None, max_length=64)


class OptionalMethodInputs(BaseModel):
    include_outer_planets: bool = False
    kundli_milan: KundliMilanRequest | None = None
    muhurat: MuhuratRequest | None = None
    vastu: VastuRequest | None = None
    omen_description: str | None = Field(default=None, max_length=2000)
    dream_description: str | None = Field(default=None, max_length=2000)
    business_name: str | None = Field(default=None, max_length=150)


class AstrologyModuleResult(BaseModel):
    """Standardized response returned by every individual astrology module."""

    system: AstrologySystem
    status: ModuleStatus
    engine_name: str
    engine_version: str
    calculation_settings: dict[str, Any] = Field(default_factory=dict)
    data: dict[str, Any] = Field(default_factory=dict)
    warnings: list[str] = Field(default_factory=list)
    missing_inputs: list[str] = Field(default_factory=list)
    source_references: list[str] = Field(default_factory=list)


class AstrologyModuleCatalogItem(BaseModel):
    """Metadata item describing an available astrology module."""

    system: AstrologySystem
    display_name: str
    category: str
    implemented: bool
    requires_birth_time: bool
    notes: str
