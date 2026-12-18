"""Pydantic schemas and constants for the Swiss Ephemeris astronomy engine."""

from datetime import date, datetime, time
from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field

from app.core.enums import BirthTimeAccuracy


class AyanamsaMode(str, Enum):
    """Supported sidereal ayanamsa modes (and tropical)."""

    LAHIRI = "lahiri"
    KP = "kp"
    RAMAN = "raman"
    FAGAN_BRADLEY = "fagan_bradley"
    TROPICAL = "tropical"


class HouseSystem(str, Enum):
    """Supported house calculation systems."""

    WHOLE_SIGN = "whole_sign"
    PLACIDUS = "placidus"
    EQUAL = "equal"
    PORPHYRY = "porphyry"


class NodeType(str, Enum):
    """Lunar node calculation mode."""

    MEAN = "mean"
    TRUE = "true"


RASHIS: tuple[str, ...] = (
    "Aries",
    "Taurus",
    "Gemini",
    "Cancer",
    "Leo",
    "Virgo",
    "Libra",
    "Scorpio",
    "Sagittarius",
    "Capricorn",
    "Aquarius",
    "Pisces",
)

VEDIC_RASHIS: tuple[str, ...] = (
    "Mesha",
    "Vrishabha",
    "Mithuna",
    "Karka",
    "Simha",
    "Kanya",
    "Tula",
    "Vrishchika",
    "Dhanu",
    "Makara",
    "Kumbha",
    "Meena",
)

RASHI_LORDS: tuple[str, ...] = (
    "Mars",
    "Venus",
    "Mercury",
    "Moon",
    "Sun",
    "Mercury",
    "Venus",
    "Mars",
    "Jupiter",
    "Saturn",
    "Saturn",
    "Jupiter",
)

NAKSHATRAS: tuple[str, ...] = (
    "Ashwini",
    "Bharani",
    "Krittika",
    "Rohini",
    "Mrigashira",
    "Ardra",
    "Punarvasu",
    "Pushya",
    "Ashlesha",
    "Magha",
    "Purva Phalguni",
    "Uttara Phalguni",
    "Hasta",
    "Chitra",
    "Swati",
    "Vishakha",
    "Anuradha",
    "Jyeshtha",
    "Mula",
    "Purva Ashadha",
    "Uttara Ashadha",
    "Shravana",
    "Dhanishta",
    "Shatabhisha",
    "Purva Bhadrapada",
    "Uttara Bhadrapada",
    "Revati",
)

DASHA_SEQUENCE: tuple[str, ...] = (
    "Ketu",
    "Venus",
    "Sun",
    "Moon",
    "Mars",
    "Rahu",
    "Jupiter",
    "Saturn",
    "Mercury",
)

DASHA_YEARS: dict[str, float] = {
    "Ketu": 7.0,
    "Venus": 20.0,
    "Sun": 6.0,
    "Moon": 10.0,
    "Mars": 7.0,
    "Rahu": 18.0,
    "Jupiter": 16.0,
    "Saturn": 19.0,
    "Mercury": 17.0,
}


class AstroBirthInput(BaseModel):
    """Normalized astronomical input derived from a customer birth profile or ad-hoc query."""

    date_of_birth: date
    birth_time: time | None = None
    birth_time_accuracy: BirthTimeAccuracy = BirthTimeAccuracy.EXACT
    latitude: float = Field(ge=-90.0, le=90.0)
    longitude: float = Field(ge=-180.0, le=180.0)
    iana_timezone: str = "Asia/Kolkata"
    ayanamsa: AyanamsaMode = AyanamsaMode.LAHIRI
    house_system: HouseSystem = HouseSystem.WHOLE_SIGN
    node_type: NodeType = NodeType.MEAN
    include_outer_planets: bool = False
    dasha_year_days: Literal[365.2425, 365.25] = 365.25


class PlanetPositionData(BaseModel):
    """Computed longitudinal, speed, sign, nakshatra, and house placement for a body."""

    planet: str
    longitude: float
    latitude: float
    distance_au: float
    speed_longitude: float
    is_retrograde: bool
    rashi_index: int
    rashi_name: str
    vedic_rashi_name: str
    rashi_lord: str
    degree_in_rashi: float
    nakshatra_index: int
    nakshatra_name: str
    nakshatra_lord: str
    pada: int
    house: int | None = None


class HouseCuspData(BaseModel):
    """Computed astrological house cusp."""

    house_number: int
    cusp_longitude: float
    rashi_index: int
    rashi_name: str
    rashi_lord: str
    degree_in_rashi: float


class AstronomyChartResult(BaseModel):
    """Complete immutable output from the astronomy calculation engine."""

    engine_name: str
    engine_version: str
    calculation_settings: dict
    julian_day: float
    utc_datetime: datetime
    local_datetime: datetime
    iana_timezone: str
    ayanamsa_mode: AyanamsaMode
    ayanamsa_value: float
    house_system: HouseSystem
    birth_time_known: bool
    ascendant_longitude: float | None = None
    ascendant_rashi_index: int | None = None
    ascendant_rashi: str | None = None
    ascendant_vedic_rashi: str | None = None
    ascendant_nakshatra: str | None = None
    ascendant_pada: int | None = None
    mc_longitude: float | None = None
    planets: dict[str, PlanetPositionData]
    houses: list[HouseCuspData] = Field(default_factory=list)
    sunrise_utc: datetime | None = None
    sunset_utc: datetime | None = None
    moonrise_utc: datetime | None = None
    moonset_utc: datetime | None = None
    warnings: list[str] = Field(default_factory=list)
