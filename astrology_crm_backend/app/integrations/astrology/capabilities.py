"""Verified provider capability matrix and 19-module capability registry."""

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field

from app.core.config import settings
from app.core.enums import AstrologySystem


class AstrologyFeature(str, Enum):
    """Standardized capabilities exposed by the AstrologyProvider interface."""

    BIRTH_DETAILS = "get_birth_details"
    PLANET_POSITIONS = "get_planet_positions"
    BIRTH_CHART = "get_birth_chart"
    DIVISIONAL_CHART = "get_divisional_chart"
    NAKSHATRA = "get_nakshatra"
    PANCHANG = "get_panchang"
    DASHA = "get_dasha"
    TRANSITS = "get_transits"
    YOGAS = "get_yogas"
    DOSHAS = "get_doshas"
    KP_ANALYSIS = "get_kp_analysis"
    LAL_KITAB_ANALYSIS = "get_lal_kitab_analysis"
    WESTERN_ANALYSIS = "get_western_analysis"
    NUMEROLOGY = "get_numerology"
    COMPATIBILITY = "get_compatibility"
    MUHURAT = "get_muhurat"
    REMEDIES = "get_remedies"


# Verified provider capability matrix anchored to official documentation
PROVIDER_CAPABILITY_MATRIX: dict[str, dict[AstrologyFeature, dict[str, Any]]] = {
    "astrologyapi": {
        AstrologyFeature.BIRTH_DETAILS: {"supported": True, "endpoint": "/birth_details", "notes": "Basic & astro details"},
        AstrologyFeature.PLANET_POSITIONS: {"supported": True, "endpoint": "/planets/extended", "notes": "Sidereal 9 grahas + outer"},
        AstrologyFeature.BIRTH_CHART: {"supported": True, "endpoint": "/horo_chart/D1", "notes": "D1 Lagna chart (+ /horo_chart_image/D1 SVG)"},
        AstrologyFeature.DIVISIONAL_CHART: {"supported": True, "endpoint": "/horo_chart/{varga}", "notes": "D1-D60 charts"},
        AstrologyFeature.NAKSHATRA: {"supported": True, "endpoint": "/astro_details", "notes": "Nakshatra, Charan, Tatva"},
        AstrologyFeature.PANCHANG: {"supported": True, "endpoint": "/basic_panchang", "notes": "Tithi, Yoga, Karana, Nakshatra"},
        AstrologyFeature.DASHA: {"supported": True, "endpoint": "/current_vdasha_all", "notes": "Vimshottari Mahadasha/Antardasha"},
        AstrologyFeature.TRANSITS: {"supported": False, "endpoint": None, "notes": "Use Swiss Ephemeris/local Gochar for exact transit overlays"},
        AstrologyFeature.YOGAS: {"supported": True, "endpoint": "/astro_details", "notes": "Basic yoga indicators"},
        AstrologyFeature.DOSHAS: {"supported": True, "endpoint": "/manglik", "notes": "Manglik (/manglik), Kaal Sarp (/kalsarpa_details), Pitra (/pitra_dosha_report)"},
        AstrologyFeature.KP_ANALYSIS: {"supported": True, "endpoint": "/kp_planets", "notes": "KP planets & /kp_house_cusps"},
        AstrologyFeature.LAL_KITAB_ANALYSIS: {"supported": True, "endpoint": "/lalkitab_horoscope", "notes": "Horoscope, /lalkitab_planets"},
        AstrologyFeature.WESTERN_ANALYSIS: {"supported": True, "endpoint": "/western_horoscope", "notes": "Tropical natal chart"},
        AstrologyFeature.NUMEROLOGY: {"supported": True, "endpoint": "/numero_table", "notes": "Paid endpoint; local deterministic engine preferred"},
        AstrologyFeature.COMPATIBILITY: {"supported": True, "endpoint": "/match_ashtakoot_points", "notes": "Ashtakoot matching"},
        AstrologyFeature.MUHURAT: {"supported": False, "endpoint": None, "notes": "Evaluated via Panchang/local Muhurat engine"},
        AstrologyFeature.REMEDIES: {"supported": True, "endpoint": "/gem_suggestion", "notes": "Gem, /rudraksha_suggestion, /puja_suggestion, /lalkitab_remedies/{planet}; requires Astrologer filtering"},
    },
    "prokerala": {
        AstrologyFeature.BIRTH_DETAILS: {"supported": True, "endpoint": "/v2/astrology/birth-details", "notes": "OAuth2 v2 birth details"},
        AstrologyFeature.PLANET_POSITIONS: {"supported": True, "endpoint": "/v2/astrology/planet-position", "notes": "Graha Sthiti"},
        AstrologyFeature.BIRTH_CHART: {"supported": True, "endpoint": "/v2/astrology/birth-chart", "notes": "SVG/JSON Lagna chart"},
        AstrologyFeature.DIVISIONAL_CHART: {"supported": True, "endpoint": "/v2/astrology/divisional-planet-position", "notes": "Navamsa & Vargas"},
        AstrologyFeature.NAKSHATRA: {"supported": True, "endpoint": "/v2/astrology/birth-details", "notes": "Nakshatra & Pada"},
        AstrologyFeature.PANCHANG: {"supported": True, "endpoint": "/v2/astrology/panchang", "notes": "Hindu/Regional Panchang"},
        AstrologyFeature.DASHA: {"supported": True, "endpoint": "/v2/astrology/dasha-periods", "notes": "Vimshottari Dasha"},
        AstrologyFeature.TRANSITS: {"supported": False, "endpoint": None, "notes": "Handled by local astronomy/Swiss Ephemeris"},
        AstrologyFeature.YOGAS: {"supported": True, "endpoint": "/v2/astrology/yoga-details", "notes": "Classical Yogas"},
        AstrologyFeature.DOSHAS: {"supported": True, "endpoint": "/v2/astrology/mangal-dosha", "notes": "Mangal, Kaal Sarp, Sade Sati"},
        AstrologyFeature.KP_ANALYSIS: {"supported": False, "endpoint": None, "notes": "Not in standard Prokerala v2 Kundli scope"},
        AstrologyFeature.LAL_KITAB_ANALYSIS: {"supported": False, "endpoint": None, "notes": "Not supported"},
        AstrologyFeature.WESTERN_ANALYSIS: {"supported": False, "endpoint": None, "notes": "Not supported"},
        AstrologyFeature.NUMEROLOGY: {"supported": False, "endpoint": None, "notes": "Not supported"},
        AstrologyFeature.COMPATIBILITY: {"supported": True, "endpoint": "/v2/astrology/kundli-matching", "notes": "Ashta Kuta & Porutham"},
        AstrologyFeature.MUHURAT: {"supported": True, "endpoint": "/v2/astrology/auspicious-period", "notes": "Auspicious/Inauspicious & Choghadiya"},
        AstrologyFeature.REMEDIES: {"supported": False, "endpoint": None, "notes": "Internal verified remedies DB used"},
    },
    "free_astrology": {
        AstrologyFeature.BIRTH_DETAILS: {"supported": True, "endpoint": "/planets", "notes": "Derived from planets/extended"},
        AstrologyFeature.PLANET_POSITIONS: {"supported": True, "endpoint": "/planets/extended", "notes": "Sidereal planets & extended metadata"},
        AstrologyFeature.BIRTH_CHART: {"supported": True, "endpoint": "/horoscope-chart-svg-code", "notes": "North/South Indian SVG"},
        AstrologyFeature.DIVISIONAL_CHART: {"supported": True, "endpoint": "/navamsa-chart-info", "notes": "D9 Navamsa & divisional info"},
        AstrologyFeature.NAKSHATRA: {"supported": True, "endpoint": "/planets/extended", "notes": "Nakshatra & Pada"},
        AstrologyFeature.PANCHANG: {"supported": True, "endpoint": "/panchang", "notes": "Tithi, Nakshatra, Yoga, Karana, Rahu Kalam"},
        AstrologyFeature.DASHA: {"supported": True, "endpoint": "/vimsottari/maha-dashas", "notes": "Maha & Antar dashas"},
        AstrologyFeature.TRANSITS: {"supported": False, "endpoint": None, "notes": "Not supported"},
        AstrologyFeature.YOGAS: {"supported": False, "endpoint": None, "notes": "Not supported"},
        AstrologyFeature.DOSHAS: {"supported": False, "endpoint": None, "notes": "Not supported"},
        AstrologyFeature.KP_ANALYSIS: {"supported": False, "endpoint": None, "notes": "Not supported"},
        AstrologyFeature.LAL_KITAB_ANALYSIS: {"supported": False, "endpoint": None, "notes": "Not supported"},
        AstrologyFeature.WESTERN_ANALYSIS: {"supported": False, "endpoint": None, "notes": "Vedic only on standard plan"},
        AstrologyFeature.NUMEROLOGY: {"supported": False, "endpoint": None, "notes": "Not supported"},
        AstrologyFeature.COMPATIBILITY: {"supported": True, "endpoint": "/match-making/ashtakoot-score", "notes": "Ashtakoot score"},
        AstrologyFeature.MUHURAT: {"supported": False, "endpoint": None, "notes": "Not supported"},
        AstrologyFeature.REMEDIES: {"supported": False, "endpoint": None, "notes": "Not supported"},
    },
    "swiss_ephemeris": {
        AstrologyFeature.BIRTH_DETAILS: {"supported": True, "endpoint": "local://swiss_ephemeris/birth_details", "notes": "Deterministic local calculation"},
        AstrologyFeature.PLANET_POSITIONS: {"supported": True, "endpoint": "local://swiss_ephemeris/planets", "notes": "Tropical & Sidereal with speed/retrograde"},
        AstrologyFeature.BIRTH_CHART: {"supported": True, "endpoint": "local://swiss_ephemeris/chart", "notes": "Ascendant & house cusps"},
        AstrologyFeature.DIVISIONAL_CHART: {"supported": True, "endpoint": "local://vedic/shodashavarga", "notes": "D1-D60 via Parashari formulas"},
        AstrologyFeature.NAKSHATRA: {"supported": True, "endpoint": "local://swiss_ephemeris/nakshatra", "notes": "27 Nakshatras & Padas"},
        AstrologyFeature.PANCHANG: {"supported": True, "endpoint": "local://vedic/panchang", "notes": "Tithi, Vaar, Nakshatra, Yoga, Karana, Sunrise/Sunset"},
        AstrologyFeature.DASHA: {"supported": True, "endpoint": "local://vedic/vimshottari", "notes": "Vimshottari Mahadasha/Antardasha/Pratyantardasha"},
        AstrologyFeature.TRANSITS: {"supported": True, "endpoint": "local://swiss_ephemeris/transits", "notes": "Gochar & Solar Return"},
        AstrologyFeature.YOGAS: {"supported": True, "endpoint": "local://vedic/yogas", "notes": "Rule-based classical Yogas"},
        AstrologyFeature.DOSHAS: {"supported": True, "endpoint": "local://vedic/doshas", "notes": "Mangal, Kemadruma, Kaal Sarp"},
        AstrologyFeature.KP_ANALYSIS: {"supported": True, "endpoint": "local://kp/engine", "notes": "KP ayanamsa + Placidus cuspal sub-lords"},
        AstrologyFeature.LAL_KITAB_ANALYSIS: {"supported": True, "endpoint": "local://lal_kitab/engine", "notes": "Pakka Ghar, Soya Graha, Varshphal"},
        AstrologyFeature.WESTERN_ANALYSIS: {"supported": True, "endpoint": "local://western/engine", "notes": "Tropical chart, aspects, progressions, Solar Return"},
        AstrologyFeature.NUMEROLOGY: {"supported": True, "endpoint": "local://numerology/engine", "notes": "Chaldean, Pythagorean & Lo Shu"},
        AstrologyFeature.COMPATIBILITY: {"supported": True, "endpoint": "local://kundli_milan/engine", "notes": "36-point Ashtakoot Gun Milan"},
        AstrologyFeature.MUHURAT: {"supported": True, "endpoint": "local://muhurat/engine", "notes": "Panchang + Tara/Chandra Bala"},
        AstrologyFeature.REMEDIES: {"supported": False, "endpoint": None, "notes": "Handled strictly by verified Remedies Engine"},
    },
}


class ModuleCapabilityEntry(BaseModel):
    """Capability registry entry for each of the 19 required astrology modules."""

    system: AstrologySystem
    display_name: str
    required_inputs: list[str]
    configured_provider: str
    credentials_available: bool
    required_knowledge_sources: list[str]
    implementation_status: str  # implemented | partial | interface_only
    missing_dependencies: list[str] = Field(default_factory=list)
    notes: str = ""


def build_module_capability_registry() -> list[ModuleCapabilityEntry]:
    """Inspect current runtime configuration and return accurate status for all 19 modules."""
    primary = settings.ASTROLOGY_PROVIDER
    has_astrologyapi = bool(settings.ASTROLOGY_API_USER_ID and settings.ASTROLOGY_API_KEY)
    has_prokerala = bool(settings.PROKERALA_CLIENT_ID and settings.PROKERALA_CLIENT_SECRET)
    has_freeastro = bool(settings.FREE_ASTROLOGY_API_KEY)

    try:
        import swisseph  # noqa: F401
        has_swisseph_pkg = True
    except ImportError:
        has_swisseph_pkg = False

    from pathlib import Path
    palm_model_exists = Path(settings.PALM_MODEL_PATH).exists()

    provider_creds = {
        "astrologyapi": has_astrologyapi,
        "prokerala": has_prokerala,
        "free_astrology": has_freeastro,
        "swiss_ephemeris": settings.SWISS_EPHEMERIS_ENABLED and has_swisseph_pkg,
        "local_astronomy": True,
    }
    active_creds = provider_creds.get(primary, True)

    return [
        ModuleCapabilityEntry(
            system=AstrologySystem.VEDIC,
            display_name="Vedic / Parashari Astrology",
            required_inputs=["date_of_birth", "latitude", "longitude"],
            configured_provider=primary,
            credentials_available=active_creds,
            required_knowledge_sources=["Brihat Parashara Hora Shastra", "Phaladeepika", "Saravali"],
            implementation_status="implemented",
            notes="D1, Shodashavarga, Vimshottari Dasha, Shadbala, Ashtakavarga, Gochar, Yog/Dosh, SVG charts",
        ),
        ModuleCapabilityEntry(
            system=AstrologySystem.JAIMINI,
            display_name="Jaimini Astrology",
            required_inputs=["date_of_birth", "birth_time", "latitude", "longitude"],
            configured_provider="local_astronomy",
            credentials_available=True,
            required_knowledge_sources=["Jaimini Sutras"],
            implementation_status="implemented",
            notes="Chara Karakas, Karakamsha, Arudha Lagna, Upapada, Rashi Drishti, Chara Dasha",
        ),
        ModuleCapabilityEntry(
            system=AstrologySystem.KP,
            display_name="KP Astrology",
            required_inputs=["date_of_birth", "birth_time", "latitude", "longitude"],
            configured_provider="astrologyapi" if has_astrologyapi else "local_astronomy",
            credentials_available=True,
            required_knowledge_sources=["KP Readers (K.S. Krishnamurti)"],
            implementation_status="implemented",
            notes="KP Ayanamsa, Placidus cusps, Cuspal Sub Lords, Significators, Ruling Planets",
        ),
        ModuleCapabilityEntry(
            system=AstrologySystem.LAL_KITAB,
            display_name="Lal Kitab Astrology",
            required_inputs=["date_of_birth", "birth_time", "latitude", "longitude"],
            configured_provider="astrologyapi" if has_astrologyapi else "local_astronomy",
            credentials_available=True,
            required_knowledge_sources=["Lal Kitab"],
            implementation_status="implemented",
            notes="Fixed-house chart, Pakka Ghar, Soya Graha, Varshphal",
        ),
        ModuleCapabilityEntry(
            system=AstrologySystem.WESTERN,
            display_name="Western Astrology",
            required_inputs=["date_of_birth", "birth_time", "latitude", "longitude"],
            configured_provider="astrologyapi" if has_astrologyapi else "local_astronomy",
            credentials_available=True,
            required_knowledge_sources=["Western & Hellenistic Astrology Texts"],
            implementation_status="implemented",
            notes="Tropical chart, aspects, transits, progressions, Solar Return",
        ),
        ModuleCapabilityEntry(
            system=AstrologySystem.CHINESE,
            display_name="Chinese Astrology / BaZi",
            required_inputs=["date_of_birth"],
            configured_provider="local_chinese_bazi",
            credentials_available=True,
            required_knowledge_sources=["Chinese BaZi / Four Pillars Texts"],
            implementation_status="implemented",
            notes="Four Pillars (Solar Jieqi), Five Elements, 10-year Luck Pillars",
        ),
        ModuleCapabilityEntry(
            system=AstrologySystem.NADI,
            display_name="Nadi Astrology",
            required_inputs=["thumb_impression", "licensed_nadi_manuscript"],
            configured_provider="nadi-interface",
            credentials_available=False,
            required_knowledge_sources=["Licensed Nadi Palm-Leaf Manuscripts"],
            implementation_status="interface_only",
            missing_dependencies=["licensed_nadi_manuscript_archive"],
            notes="Returns explicit UNAVAILABLE status unless licensed Nadi manuscripts are ingested and approved.",
        ),
        ModuleCapabilityEntry(
            system=AstrologySystem.SIDDHANTA,
            display_name="Siddhanta Astrology",
            required_inputs=["date_of_birth", "latitude", "longitude"],
            configured_provider="local_astronomy",
            credentials_available=True,
            required_knowledge_sources=["Surya Siddhanta"],
            implementation_status="implemented",
            notes="Astronomical parameters: Julian Day, Sidereal Time, Ayanamsa, Obliquity, Ecliptic coordinates",
        ),
        ModuleCapabilityEntry(
            system=AstrologySystem.SAMHITA,
            display_name="Samhita Astrology",
            required_inputs=["date_of_birth", "latitude", "longitude"],
            configured_provider="knowledge_rag",
            credentials_available=True,
            required_knowledge_sources=["Brihat Samhita"],
            implementation_status="partial",
            notes="Source-based knowledge retrieval; returns approved Brihat Samhita passages & planetary transit context",
        ),
        ModuleCapabilityEntry(
            system=AstrologySystem.JATAK,
            display_name="Jatak Shastra",
            required_inputs=["date_of_birth", "birth_time", "latitude", "longitude"],
            configured_provider="local_astronomy",
            credentials_available=True,
            required_knowledge_sources=["Brihat Jataka", "Saravali", "Phaladeepika"],
            implementation_status="implemented",
            notes="Natal Lagna, Moon Rashi, Nakshatra, Dasha, Planetary Strengths & Classical Jatak rules",
        ),
        ModuleCapabilityEntry(
            system=AstrologySystem.PRASHNA,
            display_name="Prashna Shastra",
            required_inputs=["question_datetime", "latitude", "longitude"],
            configured_provider="local_astronomy",
            credentials_available=True,
            required_knowledge_sources=["Prashna Marga"],
            implementation_status="implemented",
            notes="Question-time chart, Panchang, KP 1-249 Horary support",
        ),
        ModuleCapabilityEntry(
            system=AstrologySystem.MUHURAT,
            display_name="Muhurat Shastra",
            required_inputs=["event_type", "start_date", "latitude", "longitude"],
            configured_provider="prokerala" if has_prokerala else "local_astronomy",
            credentials_available=True,
            required_knowledge_sources=["Muhurta Chintamani"],
            implementation_status="implemented",
            notes="Panchang, Tara Bala, Chandra Bala, Rahu Kaal exclusions",
        ),
        ModuleCapabilityEntry(
            system=AstrologySystem.VARSHPHAL,
            display_name="Tajika Varshphal",
            required_inputs=["date_of_birth", "birth_time", "latitude", "longitude"],
            configured_provider="local_astronomy",
            credentials_available=True,
            required_knowledge_sources=["Tajika Neelakanthi"],
            implementation_status="implemented",
            notes="Solar Return, Muntha, Varshesh, Tajika Yogas, Sahams",
        ),
        ModuleCapabilityEntry(
            system=AstrologySystem.NIMITTA,
            display_name="Nimitta Shastra",
            required_inputs=["omen_description"],
            configured_provider="knowledge_rag",
            credentials_available=True,
            required_knowledge_sources=["Brihat Samhita (Nimitta chapters)"],
            implementation_status="partial",
            notes="Queries approved Nimitta rules & knowledge chunks; returns NEEDS_INPUT if omen_description omitted",
        ),
        ModuleCapabilityEntry(
            system=AstrologySystem.SWAPNA,
            display_name="Swapna Shastra",
            required_inputs=["dream_description"],
            configured_provider="knowledge_rag",
            credentials_available=True,
            required_knowledge_sources=["Traditional Swapna Shastra Texts"],
            implementation_status="partial",
            notes="Symbolic dream rule/knowledge matching; returns NEEDS_INPUT if dream_description omitted",
        ),
        ModuleCapabilityEntry(
            system=AstrologySystem.KUNDLI_MILAN,
            display_name="Kundli Milan",
            required_inputs=["bride_birth_details", "groom_birth_details"],
            configured_provider=primary if primary in {"astrologyapi", "prokerala", "free_astrology"} else "local_astronomy",
            credentials_available=True,
            required_knowledge_sources=["Brihat Parashara Hora Shastra", "Muhurta Chintamani"],
            implementation_status="implemented",
            notes="36-point Ashtakoot Gun Milan + Mangal Dosha comparison",
        ),
        ModuleCapabilityEntry(
            system=AstrologySystem.SAMUDRIK,
            display_name="Samudrik / Hastrekha",
            required_inputs=["consented_palm_or_face_image", "image_processing_consent"],
            configured_provider="opencv_mediapipe",
            credentials_available=True,
            required_knowledge_sources=["Palmistry & Samudrik Shastra Texts"],
            implementation_status="partial" if not palm_model_exists else "implemented",
            missing_dependencies=[] if palm_model_exists else ["trained_palm_crease_pytorch_model"],
            notes="OpenCV+MediaPipe quality check, hand/face landmarks; PyTorch crease model optional at PALM_MODEL_PATH",
        ),
        ModuleCapabilityEntry(
            system=AstrologySystem.VASTU,
            display_name="Vastu Shastra",
            required_inputs=["property_direction"],
            configured_provider="local_vastu_rules",
            credentials_available=True,
            required_knowledge_sources=["Classical Vastu Shastra Texts"],
            implementation_status="implemented",
            notes="Directional & room-zone layout rule engine",
        ),
        ModuleCapabilityEntry(
            system=AstrologySystem.NUMEROLOGY,
            display_name="Numerology",
            required_inputs=["full_name", "date_of_birth"],
            configured_provider="local_numerology",
            credentials_available=True,
            required_knowledge_sources=["Chaldean & Pythagorean Numerology Texts"],
            implementation_status="implemented",
            notes="Deterministic Chaldean, Pythagorean, Mulank, Bhagyank, Namank, Lo Shu Grid, Business Name",
        ),
    ]
