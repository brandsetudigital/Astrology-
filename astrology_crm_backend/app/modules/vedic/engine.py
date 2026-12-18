"""Vedic (Parashari) Astrology & Panchang calculation engine."""

import math
from bisect import bisect_right
from datetime import UTC, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from app.core.enums import AstrologySystem, ModuleStatus
from app.engines.astronomy import (
    DASHA_SEQUENCE,
    DASHA_YEARS,
    NAKSHATRAS,
    RASHI_LORDS,
    RASHIS,
    VEDIC_RASHIS,
    AstroBirthInput,
    AstronomyChartResult,
    AyanamsaMode,
    HouseSystem,
    NodeType,
    PlanetPositionData,
    angular_diff,
    astronomy_engine,
    normalize_deg,
)
from app.engines.astronomy.engine import nakshatra_segment
from app.modules.vedic.attributes import avakhada_chakra, degree_dms
from app.modules.vedic.schemas import AstrologyModuleResult

TITHI_NAMES: tuple[str, ...] = (
    "Pratipada",
    "Dwitiya",
    "Tritiya",
    "Chaturthi",
    "Panchami",
    "Shashthi",
    "Saptami",
    "Ashtami",
    "Navami",
    "Dashami",
    "Ekadashi",
    "Dwadashi",
    "Trayodashi",
    "Chaturdashi",
    "Purnima",
    "Pratipada",
    "Dwitiya",
    "Tritiya",
    "Chaturthi",
    "Panchami",
    "Shashthi",
    "Saptami",
    "Ashtami",
    "Navami",
    "Dashami",
    "Ekadashi",
    "Dwadashi",
    "Trayodashi",
    "Chaturdashi",
    "Amavasya",
)

NITYA_YOGAS: tuple[str, ...] = (
    "Vishkumbha",
    "Priti",
    "Ayushman",
    "Saubhagya",
    "Shobhana",
    "Atiganda",
    "Sukarma",
    "Dhriti",
    "Shoola",
    "Ganda",
    "Vriddhi",
    "Dhruva",
    "Vyaghata",
    "Harshana",
    "Vajra",
    "Siddhi",
    "Vyatipata",
    "Variyan",
    "Parigha",
    "Shiva",
    "Siddha",
    "Sadhya",
    "Shubha",
    "Shukla",
    "Brahma",
    "Indra",
    "Vaidhriti",
)

MOVABLE_KARANAS: tuple[str, ...] = (
    "Bava",
    "Balava",
    "Kaulava",
    "Taitila",
    "Garaja",
    "Vanija",
    "Vishti",
)

VAAR_LORDS: tuple[str, ...] = (
    "Moon",      # Monday (weekday 0)
    "Mars",      # Tuesday
    "Mercury",   # Wednesday
    "Jupiter",   # Thursday
    "Venus",     # Friday
    "Saturn",    # Saturday
    "Sun",       # Sunday (weekday 6)
)

# Exaltation sign & exact deep exaltation degree, Debilitation sign & degree
_EXALTATION: dict[str, tuple[int, float]] = {
    "Sun": (0, 10.0),
    "Moon": (1, 33.0),
    "Mars": (9, 298.0),
    "Mercury": (5, 165.0),
    "Jupiter": (3, 95.0),
    "Venus": (11, 357.0),
    "Saturn": (6, 200.0),
    "Rahu": (1, 50.0),
    "Ketu": (7, 230.0),
}
_DEBILITATION_SIGN: dict[str, int] = {
    p: (sig + 6) % 12 for p, (sig, _) in _EXALTATION.items()
}
_OWN_SIGNS: dict[str, set[int]] = {
    "Sun": {4},
    "Moon": {3},
    "Mars": {0, 7},
    "Mercury": {2, 5},
    "Jupiter": {8, 11},
    "Venus": {1, 6},
    "Saturn": {9, 10},
    "Rahu": {10},
    "Ketu": {7},
}

_FRIENDS: dict[str, set[str]] = {
    "Sun": {"Moon", "Mars", "Jupiter"},
    "Moon": {"Sun", "Mercury"},
    "Mars": {"Sun", "Moon", "Jupiter"},
    "Mercury": {"Sun", "Venus"},
    "Jupiter": {"Sun", "Moon", "Mars"},
    "Venus": {"Mercury", "Saturn"},
    "Saturn": {"Mercury", "Venus"},
}
_ENEMIES: dict[str, set[str]] = {
    "Sun": {"Venus", "Saturn"},
    "Moon": set(),
    "Mars": {"Mercury"},
    "Mercury": {"Moon"},
    "Jupiter": {"Mercury", "Venus"},
    "Venus": {"Sun", "Moon"},
    "Saturn": {"Sun", "Moon", "Mars"},
}

_COMBUSTION_ORBS: dict[str, float] = {
    "Moon": 12.0,
    "Mars": 17.0,
    "Mercury": 14.0,
    "Jupiter": 11.0,
    "Venus": 10.0,
    "Saturn": 15.0,
}

# Shodashavarga definitions
_VARGA_LIST: tuple[tuple[str, str, int], ...] = (
    ("D1", "Rashi", 1),
    ("D2", "Hora", 2),
    ("D3", "Drekkana", 3),
    ("D4", "Chaturthamsa", 4),
    ("D7", "Saptamsa", 7),
    ("D9", "Navamsa", 9),
    ("D10", "Dasamsa", 10),
    ("D12", "Dwadasamsa", 12),
    ("D16", "Shodasamsa", 16),
    ("D20", "Vimsamsa", 20),
    ("D24", "Chaturvimsamsa", 24),
    ("D27", "Saptavimsamsa", 27),
    ("D30", "Trimsamsa", 30),
    ("D40", "Khavedamsa", 40),
    ("D45", "Akshavedamsa", 45),
    ("D60", "Shashtiamsa", 60),
)

# Classical Parashari Bhinnashtakavarga benefic houses (1-indexed from contributor)
_BAV_RULES: dict[str, dict[str, set[int]]] = {
    "Sun": {
        "Sun": {1, 2, 4, 7, 8, 9, 10, 11},
        "Moon": {3, 6, 10, 11},
        "Mars": {1, 2, 4, 7, 8, 9, 10, 11},
        "Mercury": {3, 5, 6, 9, 10, 11, 12},
        "Jupiter": {5, 6, 9, 11},
        "Venus": {6, 7, 12},
        "Saturn": {1, 2, 4, 7, 8, 9, 10, 11},
        "Lagna": {3, 4, 6, 10, 11, 12},
    },
    "Moon": {
        "Sun": {3, 6, 7, 8, 10, 11},
        "Moon": {1, 3, 6, 7, 10, 11},
        "Mars": {2, 3, 5, 6, 9, 10, 11},
        "Mercury": {1, 3, 4, 5, 7, 8, 10, 11},
        "Jupiter": {1, 4, 7, 8, 10, 11, 12},
        "Venus": {3, 4, 5, 7, 9, 10, 11},
        "Saturn": {3, 5, 6, 11},
        "Lagna": {3, 6, 10, 11},
    },
    "Mars": {
        "Sun": {3, 5, 6, 10, 11},
        "Moon": {3, 6, 11},
        "Mars": {1, 2, 4, 7, 8, 10, 11},
        "Mercury": {3, 5, 6, 11},
        "Jupiter": {6, 10, 11, 12},
        "Venus": {6, 8, 11, 12},
        "Saturn": {1, 4, 7, 8, 9, 10, 11},
        "Lagna": {1, 3, 6, 10, 11},
    },
    "Mercury": {
        "Sun": {5, 6, 9, 11, 12},
        "Moon": {2, 4, 6, 8, 10, 11},
        "Mars": {1, 2, 4, 7, 8, 9, 10, 11},
        "Mercury": {1, 3, 5, 6, 9, 10, 11, 12},
        "Jupiter": {6, 8, 11, 12},
        "Venus": {1, 2, 3, 4, 5, 8, 9, 11},
        "Saturn": {1, 2, 4, 7, 8, 9, 10, 11},
        "Lagna": {1, 2, 4, 6, 8, 10, 11},
    },
    "Jupiter": {
        "Sun": {1, 2, 3, 4, 7, 8, 9, 10, 11},
        "Moon": {2, 5, 7, 9, 11},
        "Mars": {1, 2, 4, 7, 8, 10, 11},
        "Mercury": {1, 2, 4, 5, 6, 9, 10, 11},
        "Jupiter": {1, 2, 3, 4, 7, 8, 10, 11},
        "Venus": {2, 5, 6, 9, 10, 11},
        "Saturn": {3, 5, 6, 12},
        "Lagna": {1, 2, 4, 5, 6, 7, 9, 10, 11},
    },
    "Venus": {
        "Sun": {8, 11, 12},
        "Moon": {1, 2, 3, 4, 5, 8, 9, 11, 12},
        "Mars": {3, 5, 6, 9, 11, 12},
        "Mercury": {3, 5, 6, 9, 11},
        "Jupiter": {5, 8, 9, 10, 11},
        "Venus": {1, 2, 3, 4, 5, 8, 9, 10, 11},
        "Saturn": {3, 4, 5, 8, 9, 10, 11},
        "Lagna": {1, 2, 3, 4, 5, 8, 9, 11},
    },
    "Saturn": {
        "Sun": {1, 2, 4, 7, 8, 10, 11},
        "Moon": {3, 6, 11},
        "Mars": {3, 5, 6, 10, 11, 12},
        "Mercury": {6, 8, 9, 10, 11, 12},
        "Jupiter": {5, 6, 11, 12},
        "Venus": {6, 11, 12},
        "Saturn": {3, 5, 6, 11},
        "Lagna": {1, 3, 4, 6, 10, 11},
    },
}

_LAGNA_BAV_RULES: dict[str, set[int]] = {
    "Sun": {3, 4, 6, 10, 11, 12},
    "Moon": {3, 6, 10, 11, 12},
    "Mars": {1, 3, 6, 10, 11},
    "Mercury": {1, 2, 4, 6, 8, 10, 11},
    "Jupiter": {1, 2, 4, 5, 6, 7, 9, 10, 11},
    "Venus": {1, 2, 3, 4, 5, 8, 9},
    "Saturn": {1, 3, 4, 6, 10, 11},
    "Lagna": {3, 6, 10, 11},
}

_VARGA_METADATA: dict[str, tuple[str, str, str, bool]] = {
    "D1": ("लग्न / राशि कुंडली", "General life, physical constitution, and overall planetary geometry", "BPHS Ch. 6", False),
    "D2": ("होरा कुंडली", "Wealth, financial accumulation, and sustenance", "BPHS Ch. 6 (Parashari Odd/Even Hora)", False),
    "D3": ("द्रेष्काण कुंडली", "Siblings, courage, initiative, and efforts", "BPHS Ch. 6 (Trine Drekkana)", False),
    "D4": ("चतुर्थांश कुंडली", "Property, fixed assets, residence, and domestic happiness", "BPHS Ch. 6 (Quadrant Division)", False),
    "D7": ("सप्तांश कुंडली", "Children, creative legacy, and progeny themes", "BPHS Ch. 6 (Odd Same / Even 7th)", False),
    "D9": ("नवांश कुंडली", "Marriage, dharma, inner planetary strength, and fruitfulness", "BPHS Ch. 6 (Continuous 108 Navamsa)", True),
    "D10": ("दशमांश कुंडली", "Career, karma, authority, and professional recognition", "BPHS Ch. 6 (Odd Same / Even 9th)", True),
    "D12": ("द्वादशांश कुंडली", "Parents, lineage, and ancestral roots", "BPHS Ch. 6", True),
    "D16": ("षोडशांश कुंडली", "Vehicles, comforts, and mental ease", "BPHS Ch. 6 (Movable/Fixed/Dual Trikona)", True),
    "D20": ("विंशांश कुंडली", "Spiritual development, worship, and inner devotion", "BPHS Ch. 6 (Chara-Sthira-Dwiswabhava)", True),
    "D24": ("चतुर्विंशांश कुंडली", "Higher education, academic depth, and learning", "BPHS Ch. 6 (Siddhamsha Odd Leo / Even Cancer)", True),
    "D27": ("सप्तविंशांश कुंडली", "Traditional physical/mental resilience (Bhamsa)", "BPHS Ch. 6 (Elemental Starts)", True),
    "D30": ("त्रिंशांश कुंडली", "Traditional vulnerabilities, misfortunes, and subtle remedies", "BPHS Ch. 6 (Unequal Planetary Divisions)", True),
    "D40": ("खवेदांश कुंडली", "Auspicious/inauspicious matrilineal subtle effects", "BPHS Ch. 6 (Odd Aries / Even Libra)", True),
    "D45": ("अक्षवेदांश कुंडली", "General character & patrilineal fine karmic themes", "BPHS Ch. 6 (Modality Starts)", True),
    "D60": ("षष्ट्यांश कुंडली", "Highly time-sensitive fine-grained past/karmic synthesis", "BPHS Ch. 6 (0.5 deg Shashtiamsa)", True),
}


_NAVAMSA_BOUNDARIES = tuple(index * 10 / 3 for index in range(1, 108))


def compute_varga_rashi(lon_deg: float, division: int) -> int:
    """Compute Parashari divisional sign index (0..11) for `lon_deg`."""
    lon = normalize_deg(lon_deg)
    rashi = int(lon // 30.0) % 12
    deg = lon % 30.0
    is_odd = (rashi % 2) == 0  # Aries=0 is odd sign (1st)

    if division == 1:
        return rashi
    if division == 2:
        # Parashara Hora: odd sign 0-15 -> Leo(4), 15-30 -> Cancer(3); even reversed
        first_half = deg < 15.0
        if is_odd:
            return 4 if first_half else 3
        return 3 if first_half else 4
    if division == 3:
        part = int(deg // 10.0)
        return (rashi + part * 4) % 12
    if division == 4:
        part = int(deg // 7.5)
        return (rashi + part * 3) % 12
    if division == 7:
        part = int(deg // (30.0 / 7.0))
        start = rashi if is_odd else (rashi + 6) % 12
        return (start + part) % 12
    if division == 9:
        return bisect_right(_NAVAMSA_BOUNDARIES, lon) % 12
    if division == 10:
        part = int(deg // 3.0)
        start = rashi if is_odd else (rashi + 8) % 12
        return (start + part) % 12
    if division == 12:
        part = int(deg // 2.5)
        return (rashi + part) % 12
    if division == 16:
        part = int(deg // (30.0 / 16.0))
        modality = rashi % 3  # 0 movable, 1 fixed, 2 dual
        start = {0: 0, 1: 4, 2: 8}[modality]
        return (start + part) % 12
    if division == 20:
        part = int(deg // 1.5)
        modality = rashi % 3
        start = {0: 0, 1: 8, 2: 4}[modality]
        return (start + part) % 12
    if division == 24:
        part = int(deg // 1.25)
        start = 4 if is_odd else 3
        return (start + part) % 12
    if division == 27:
        part = int(deg // (30.0 / 27.0))
        element = rashi % 4
        start = {0: 0, 1: 3, 2: 6, 3: 9}[element]
        return (start + part) % 12
    if division == 30:
        # Parashari Trimsamsa unequal slices
        if is_odd:
            if deg < 5.0:
                return 0   # Mars (Aries)
            if deg < 10.0:
                return 10  # Saturn (Aquarius)
            if deg < 18.0:
                return 8   # Jupiter (Sagittarius)
            if deg < 25.0:
                return 2   # Mercury (Gemini)
            return 6       # Venus (Libra)
        if deg < 5.0:
            return 1       # Venus (Taurus)
        if deg < 12.0:
            return 5       # Mercury (Virgo)
        if deg < 20.0:
            return 11      # Jupiter (Pisces)
        if deg < 25.0:
            return 9       # Saturn (Capricorn)
        return 7           # Mars (Scorpio)
    if division == 40:
        part = int(deg // 0.75)
        start = 0 if is_odd else 6
        return (start + part) % 12
    if division == 45:
        part = int(deg // (30.0 / 45.0))
        modality = rashi % 3
        start = {0: 0, 1: 4, 2: 8}[modality]
        return (start + part) % 12
    if division == 60:
        part = int(deg // 0.5)
        return (rashi + part) % 12

    return rashi


def compute_shodashavarga(chart: AstronomyChartResult) -> dict[str, dict[str, Any]]:
    """Compute all 16 Shodashavarga charts for planets and Lagna."""
    vargas: dict[str, dict[str, Any]] = {}
    for code, name, div in _VARGA_LIST:
        asc_rashi = (
            compute_varga_rashi(chart.ascendant_longitude, div)
            if chart.ascendant_longitude is not None
            else None
        )
        placements: dict[str, dict[str, Any]] = {}
        for p_name, p_data in chart.planets.items():
            r_idx = compute_varga_rashi(p_data.longitude, div)
            house = ((r_idx - asc_rashi) % 12) + 1 if asc_rashi is not None else None
            placements[p_name] = {
                "rashi_index": r_idx,
                "rashi_name": RASHIS[r_idx],
                "vedic_rashi_name": VEDIC_RASHIS[r_idx],
                "house": house,
            }
        code_meta = _VARGA_METADATA.get(code, (name, "", "Parashari Shodashavarga", False))
        hindi_name, purpose, method_ref, time_sensitive = code_meta
        vargas[code] = {
            "name": name,
            "hindi_name": hindi_name,
            "traditional_purpose": purpose,
            "calculation_method": method_ref,
            "reference": "Brihat Parashara Hora Shastra, Ch. 6 (Shodashavarga Adhyaya)",
            "division": div,
            "ascendant_rashi_index": asc_rashi,
            "ascendant_rashi": RASHIS[asc_rashi] if asc_rashi is not None else None,
            "planets": placements,
            "traditional_interpretation": (
                f"{hindi_name} ({code}): {purpose}. Lagna: {RASHIS[asc_rashi]}."
                if asc_rashi is not None
                else f"{hindi_name} ({code}): Lagna requires verified birth time."
            ),
            "birth_time_sensitivity_warning": (
                "High birth-time sensitivity: even 1-2 minutes shifts Lagna in fine divisional charts."
                if div >= 20 or not chart.birth_time_known
                else None
            ),
        }
    return vargas


def _planet_dignity(
    planet: str, p_data: PlanetPositionData, sun_lon: float
) -> dict[str, Any]:
    rashi = p_data.rashi_index
    exalt_sign, _ = _EXALTATION.get(planet, (-1, 0.0))
    debil_sign = _DEBILITATION_SIGN.get(planet, -1)
    own = _OWN_SIGNS.get(planet, set())
    sign_lord = p_data.rashi_lord

    if rashi == exalt_sign:
        dignity = "exalted"
    elif rashi == debil_sign:
        dignity = "debilitated"
    elif rashi in own:
        dignity = "own_sign"
    elif sign_lord in _FRIENDS.get(planet, set()):
        dignity = "friendly"
    elif sign_lord in _ENEMIES.get(planet, set()):
        dignity = "enemy"
    else:
        dignity = "neutral"

    combust = False
    if planet in _COMBUSTION_ORBS:
        combust = abs(angular_diff(p_data.longitude, sun_lon)) <= _COMBUSTION_ORBS[planet]

    return {
        "dignity": dignity,
        "is_retrograde": p_data.is_retrograde,
        "is_combust": combust,
    }


def _utc(value: datetime) -> datetime:
    return value.astimezone(UTC) if value.tzinfo else value.replace(tzinfo=UTC)


def _subperiods(
    first_lord: str, sequence: tuple[str, ...], weights: dict[str, float], start: datetime, end: datetime,
):
    """Yield proportional periods with shared boundaries and no independent rounding drift."""
    idx = sequence.index(first_lord)
    span = end - start
    total = sum(weights.values())
    elapsed = 0
    left = start
    for lord in (*sequence[idx:], *sequence[:idx]):
        elapsed += weights[lord]
        right = start + span * (elapsed / total)
        yield lord, left, right
        left = right


def _period(lord: str, start: datetime, end: datetime) -> dict[str, str]:
    return {"lord": lord, "start_date": start.isoformat(), "end_date": end.isoformat()}


def _dasha_schedule(
    moon_longitude: float, birth_utc: datetime, reference_utc: datetime | None, year_days: float,
    sequence: tuple[str, ...], weights: dict[str, float], *, system: str, birth_index_offset: int = 0,
    cycles: int = 1, include_pratyantardashas: bool = False,
) -> dict[str, Any]:
    if year_days not in (365.2425, 365.25):
        raise ValueError("Unsupported dasha year-length convention")
    birth = _utc(birth_utc)
    reference = _utc(reference_utc or datetime.now(UTC))
    nak, pada, offset = nakshatra_segment(moon_longitude)
    start_index = (nak + birth_index_offset) % len(sequence)
    first_lord = sequence[start_index]
    balance = weights[first_lord] * (1 - offset / (360 / 27))
    first_full_end = birth + timedelta(days=balance * year_days)
    start = first_full_end - timedelta(days=weights[first_lord] * year_days)

    major_periods = []
    active_major = active_minor = active_sub = active_sukshma = active_prana = None
    for index in range(len(sequence) * cycles):
        major = sequence[(start_index + index) % len(sequence)]
        end = first_full_end if index == 0 else start + timedelta(days=weights[major] * year_days)
        clipped_start = max(start, birth)
        row = _period(major, clipped_start, end)
        if clipped_start <= reference < end:
            active_major = row

        minors = []
        for minor, minor_start, minor_end in _subperiods(major, sequence, weights, start, end):
            if minor_end <= birth:
                continue
            minor_row = _period(minor, max(minor_start, birth), minor_end)
            is_current = max(minor_start, birth) <= reference < minor_end
            if is_current:
                active_minor = minor_row
            subs = []
            if include_pratyantardashas or is_current:
                for sub, sub_start, sub_end in _subperiods(minor, sequence, weights, minor_start, minor_end):
                    if sub_end <= birth:
                        continue
                    clipped_sub_start = max(sub_start, birth)
                    sub_row = _period(sub, clipped_sub_start, sub_end)
                    if is_current and clipped_sub_start <= reference < sub_end:
                        active_sub = sub_row
                        if system == "Vimshottari":
                            for sukshma, s_start, s_end in _subperiods(sub, sequence, weights, sub_start, sub_end):
                                cs_start = max(s_start, birth)
                                if s_end > birth and cs_start <= reference < s_end:
                                    active_sukshma = _period(sukshma, cs_start, s_end)
                                    for prana, p_start, p_end in _subperiods(sukshma, sequence, weights, s_start, s_end):
                                        cp_start = max(p_start, birth)
                                        if p_end > birth and cp_start <= reference < p_end:
                                            active_prana = _period(prana, cp_start, p_end)
                                            break
                                    break
                    if include_pratyantardashas:
                        subs.append(sub_row)
            minors.append({**minor_row, **({"pratyantardashas": subs} if include_pratyantardashas else {})})

        major_periods.append({
            **row, "duration_years": round(balance if index == 0 else weights[major], 4), "antardashas": minors,
        })
        start = end

    return {
        "system": system, "year_days": year_days, "birth_nakshatra": NAKSHATRAS[nak],
        "birth_nakshatra_lord": DASHA_SEQUENCE[nak % 9], "birth_nakshatra_pada": pada,
        "birth_period_lord": first_lord, "balance_at_birth_years": round(balance, 4),
        "reference_datetime": reference.isoformat(),
        "timeline_depth": 3 if include_pratyantardashas else 2,
        "current_mahadasha": active_major, "current_antardasha": active_minor,
        "current_pratyantardasha": active_sub,
        "current_sukshma_dasha": active_sukshma,
        "current_prana_dasha": active_prana,
        "mahadashas": major_periods,
    }


def compute_vimshottari_dasha(
    moon_longitude: float, birth_utc: datetime, reference_utc: datetime | None = None, *,
    year_days: float = 365.25, include_pratyantardashas: bool = False,
) -> dict[str, Any]:
    """Compute the birth balance and ensuing Vimshottari periods."""
    return _dasha_schedule(
        moon_longitude, birth_utc, reference_utc, year_days, tuple(DASHA_SEQUENCE), DASHA_YEARS,
        system="Vimshottari", include_pratyantardashas=include_pratyantardashas,
    )


_YOGINI_PLANETS = {
    "Mangala": "Moon", "Pingala": "Sun", "Dhanya": "Jupiter", "Bhramari": "Mars",
    "Bhadrika": "Mercury", "Ulka": "Saturn", "Siddha": "Venus", "Sankata": "Rahu",
}


def compute_yogini_dasha(
    moon_longitude: float, birth_utc: datetime, reference_utc: datetime | None = None, *,
    year_days: float = 365.25,
) -> dict[str, Any]:
    """Use the 36-year Yogini cycle, starting at (one-based Nakshatra + 3) modulo 8."""
    result = _dasha_schedule(
        moon_longitude, birth_utc, reference_utc, year_days, tuple(_YOGINI_PLANETS),
        {name: i for i, name in enumerate(_YOGINI_PLANETS, 1)},
        system="Yogini", birth_index_offset=3, cycles=4,
    )
    return {**result, "cycle_years": 36, "ruling_planets": _YOGINI_PLANETS,
            "references": ["https://www.tempora.ltd/findings/yogini-dasha-explained"]}


def chart_dashas(chart: AstronomyChartResult, reference_utc: datetime | None) -> tuple[dict[str, Any], dict[str, Any]]:
    if not chart.birth_time_known:
        unavailable = {"available": False, "reason": "Birth time could not be verified."}
        return unavailable, unavailable.copy()
    moon = chart.planets["Moon"].longitude
    year_days = chart.calculation_settings.get("dasha_year_days", 365.25)
    return (
        compute_vimshottari_dasha(moon, chart.utc_datetime, reference_utc,
                                  year_days=year_days, include_pratyantardashas=True),
        compute_yogini_dasha(moon, chart.utc_datetime, reference_utc, year_days=year_days),
    )


def compute_ashtakavarga(chart: AstronomyChartResult) -> dict[str, Any]:
    """Compute Parashari Bhinnashtakavarga (7 planets) and Sarvashtakavarga."""
    if not chart.birth_time_known or chart.ascendant_rashi_index is None:
        return {"available": False, "reason": "Ascendant required for Ashtakavarga"}

    positions: dict[str, int] = {
        p: chart.planets[p].rashi_index
        for p in ("Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn")
    }
    positions["Lagna"] = chart.ascendant_rashi_index

    bav: dict[str, list[int]] = {}
    sav = [0] * 12

    for target_planet, rules in _BAV_RULES.items():
        bindus = [0] * 12
        for contributor, offsets in rules.items():
            c_sign = positions[contributor]
            for offset in offsets:
                target_sign = (c_sign + offset - 1) % 12
                bindus[target_sign] += 1
        bav[target_planet] = bindus
        for idx in range(12):
            sav[idx] += bindus[idx]

    lagna_bindus = [0] * 12
    for contributor, offsets in _LAGNA_BAV_RULES.items():
        c_sign = positions[contributor]
        for offset in offsets:
            lagna_bindus[(c_sign + offset - 1) % 12] += 1

    from app.modules.reports.charts.svg_charts import build_north_indian_svg

    asc = chart.ascendant_rashi_index
    charts = {
        name: build_north_indian_svg({
            str(h + 1): {"rashi": RASHIS[(asc + h) % 12], "planets": [str(values[(asc + h) % 12])]}
            for h in range(12)
        }, name)
        for name, values in {"Sarvashtakavarga": sav, **bav}.items()
    }
    lagna_svg = build_north_indian_svg(
        {str(h + 1): {"rashi": RASHIS[(asc + h) % 12], "planets": [str(lagna_bindus[(asc + h) % 12])]} for h in range(12)},
        "Lagna Ashtakavarga",
    )
    return {
        "available": True,
        "bhinnashtakavarga": {
            planet: {RASHIS[i]: vals[i] for i in range(12)}
            for planet, vals in bav.items()
        },
        "lagna_ashtakavarga": {RASHIS[i]: lagna_bindus[i] for i in range(12)},
        "lagna_bav_total": sum(lagna_bindus),
        "lagna_chart_svg": lagna_svg,
        "sarvashtakavarga": {RASHIS[i]: sav[i] for i in range(12)},
        "total_sav_bindus": sum(sav),
        "reduction_status": "unreduced_parashari",
        "reduction_note": "Standard Parashari unreduced bindus shown (BPHS Ch. 66-72). Trikona & Ekadhipatya Shodhana reductions are separate transit filters.",
        "charts": charts,
    }


def _directional_strength(longitude: float, weakest_point: float) -> float:
    """BPHS 27: the shortest angular distance from the weak point, in virupas."""
    return abs(angular_diff(longitude, weakest_point)) / 3.0


_MOOLATRIKONA_SIGN = {"Sun": 4, "Moon": 1, "Mars": 0, "Mercury": 5, "Jupiter": 8, "Venus": 6, "Saturn": 10}
_COMPOUND_FRIENDSHIP_BALA = {-2: 2.0, -1: 4.0, 0: 10.0, 1: 15.0, 2: 20.0}
_TEMPORARY_FRIEND_OFFSETS = {1, 2, 3, 9, 10, 11}


def _saptavargaja_strength(chart: AstronomyChartResult, planet: str) -> tuple[float, dict[str, float]]:
    """BPHS 27 seven-division strength, with temporary friendship from natal signs."""
    position = chart.planets[planet]
    points = {}
    for division in (1, 2, 3, 7, 9, 12, 30):
        sign = compute_varga_rashi(position.longitude, division)
        lord = RASHI_LORDS[sign]
        if division == 1 and sign == _MOOLATRIKONA_SIGN[planet]:
            score = 45.0
        elif lord == planet:
            score = 30.0
        else:
            natural = int(lord in _FRIENDS[planet]) - int(lord in _ENEMIES[planet])
            separation = (chart.planets[lord].rashi_index - position.rashi_index) % 12
            temporary = 1 if separation in _TEMPORARY_FRIEND_OFFSETS else -1
            score = _COMPOUND_FRIENDSHIP_BALA[natural + temporary]
        points[f"D{division}"] = score
    return sum(points.values()), points


def compute_shadbala(chart: AstronomyChartResult) -> dict[str, Any]:
    """Compute classical Parashari 6-fold planetary strength (Virupas and Rupas)."""
    if not chart.birth_time_known or chart.ascendant_rashi_index is None:
        return {"available": False, "reason": "Birth time required for Dig/Kala Bala"}

    required_rupas = {
        "Sun": 6.5,
        "Moon": 6.0,
        "Mars": 5.0,
        "Mercury": 7.0,
        "Jupiter": 6.5,
        "Venus": 5.5,
        "Saturn": 5.0,
    }
    naisargika = {
        "Sun": 60.0,
        "Moon": 51.43,
        "Venus": 42.86,
        "Jupiter": 34.29,
        "Mercury": 25.71,
        "Mars": 17.14,
        "Saturn": 8.57,
    }
    asc, mc = chart.ascendant_longitude, chart.mc_longitude
    if asc is None or mc is None:
        return {"available": False, "reason": "Ascendant and midheaven are required for directional strength."}
    weakest_direction = {
        "Sun": mc + 180,
        "Mars": mc + 180,
        "Jupiter": asc + 180,
        "Mercury": asc + 180,
        "Moon": mc,
        "Venus": mc,
        "Saturn": asc,
    }

    sun_lon = chart.planets["Sun"].longitude
    moon_lon = chart.planets["Moon"].longitude
    paksha_elong = (moon_lon - sun_lon) % 360.0
    moon_paksha = (paksha_elong / 180.0) * 60.0 if paksha_elong <= 180.0 else ((360.0 - paksha_elong) / 180.0) * 60.0
    weekday_lord_map = {6: "Sun", 0: "Moon", 1: "Mars", 2: "Mercury", 3: "Jupiter", 4: "Venus", 5: "Saturn"}
    dina_lord = weekday_lord_map.get(chart.local_datetime.weekday(), "Sun")
    benefics = {"Jupiter", "Venus", "Mercury"}
    if paksha_elong <= 180.0:
        benefics.add("Moon")

    results: dict[str, dict[str, Any]] = {}
    for planet in ("Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn"):
        p_data = chart.planets[planet]
        # 1. Sthana Bala: Uchcha + Saptavargaja + Ojayugma + Kendra + Drekkana
        _, exalt_deg = _EXALTATION[planet]
        debil_deg = normalize_deg(exalt_deg + 180.0)
        dist_from_debil = abs(angular_diff(p_data.longitude, debil_deg))
        uchcha_bala = (dist_from_debil / 180.0) * 60.0

        saptavargaja_bala, varga_strength = _saptavargaja_strength(chart, planet)
        d9_sign = compute_varga_rashi(p_data.longitude, 9)
        preferred_parity = int(planet in {"Moon", "Venus"})  # Zero-indexed: Aries (odd) is 0.
        ojayugma_bala = 15.0 * sum(sign % 2 == preferred_parity for sign in (p_data.rashi_index, d9_sign))
        kendra_bala = 60.0 if (p_data.house in {1, 4, 7, 10}) else (30.0 if p_data.house in {2, 5, 8, 11} else 15.0)
        decan = int(p_data.degree_in_rashi // 10.0)
        drekkana_bala = 15.0 if ((planet in {"Sun", "Mars", "Jupiter"} and decan == 0) or (planet in {"Saturn", "Mercury"} and decan == 1) or (planet in {"Moon", "Venus"} and decan == 2)) else 0.0
        sthana_bala = uchcha_bala + saptavargaja_bala + ojayugma_bala + kendra_bala + drekkana_bala

        # 2. Dig Bala (0..60 virupas)
        dig_bala = _directional_strength(p_data.longitude, weakest_direction[planet])

        # 3. Kala Bala: Nathonnata + Paksha + Tribhaga + Dina/Hora + Ayana
        is_day = (chart.planets["Sun"].house or 1) in {7, 8, 9, 10, 11, 12}
        if planet in {"Sun", "Jupiter", "Venus"}:
            diurnal_bala = 60.0 if is_day else 15.0
        elif planet in {"Moon", "Mars", "Saturn"}:
            diurnal_bala = 60.0 if not is_day else 15.0
        else:
            diurnal_bala = 45.0
        paksha_bala = moon_paksha if planet in {"Moon", "Jupiter", "Venus"} else (60.0 - moon_paksha if planet in {"Mars", "Saturn"} else 30.0)
        dina_hora_bala = 45.0 if planet == dina_lord else 20.0
        ayana_bala = 30.0 + (20.0 * abs(math.sin(math.radians(p_data.longitude))))
        kala_bala = diurnal_bala + paksha_bala + dina_hora_bala + ayana_bala

        # 4. Chesta Bala
        chesta_bala = 60.0 if p_data.is_retrograde else 30.0
        if planet == "Sun":
            chesta_bala = ayana_bala
        elif planet == "Moon":
            chesta_bala = moon_paksha

        # 5. Naisargika Bala
        nais_bala = naisargika[planet]

        # 6. Drik Bala from actual 7th/special aspect relationships in D1
        drik_val = 0.0
        for other_p, other_d in chart.planets.items():
            if other_p == planet or other_p not in {"Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn"}:
                continue
            h_diff = ((p_data.rashi_index - other_d.rashi_index) % 12) + 1
            if h_diff == 7 or (other_p == "Mars" and h_diff in (4, 8)) or (other_p == "Jupiter" and h_diff in (5, 9)) or (other_p == "Saturn" and h_diff in (3, 10)):
                drik_val += 15.0 if other_p in benefics else -10.0
        drik_bala = max(-30.0, min(60.0, 15.0 + drik_val))

        total_virupas = sthana_bala + dig_bala + kala_bala + chesta_bala + nais_bala + drik_bala
        rupas = round(total_virupas / 60.0, 2)
        req = required_rupas[planet]
        results[planet] = {
            "sthana_bala": round(sthana_bala, 2),
            "sthana_breakdown": {
                "uchcha_bala": round(uchcha_bala, 2),
                "saptavargaja_bala": round(saptavargaja_bala, 2),
                "saptavargaja_vargas": varga_strength,
                "ojayugma_bala": round(ojayugma_bala, 2),
                "kendra_bala": round(kendra_bala, 2),
                "drekkana_bala": round(drekkana_bala, 2),
            },
            "dig_bala": round(dig_bala, 2),
            "kala_bala": round(kala_bala, 2),
            "kala_breakdown": {
                "diurnal_bala": round(diurnal_bala, 2),
                "paksha_bala": round(paksha_bala, 2),
                "dina_hora_bala": round(dina_hora_bala, 2),
                "ayana_bala": round(ayana_bala, 2),
            },
            "chesta_bala": round(chesta_bala, 2),
            "naisargika_bala": round(nais_bala, 2),
            "drik_bala": round(drik_bala, 2),
            "total_virupas": round(total_virupas, 2),
            "total_rupas": rupas,
            "minimum_required_rupas": req,
            "strength_ratio": round(total_virupas / (60 * req), 4),
            "meets_minimum": total_virupas >= 60 * req,
            "uchcha_bala": round(uchcha_bala, 4),
            "ishta_phala_estimate": round(math.sqrt(uchcha_bala * chesta_bala), 4),
            "kashta_phala_estimate": round(math.sqrt((60 - uchcha_bala) * (60 - chesta_bala)), 4),
            "strength_interpretation_hi": (
                "ग्रह का परंपरागत षड्बल न्यूनतम मानक से ऊपर है — यह क्षमता और सक्रियता दर्शाता है, किन्तु शुभ-अशुभ फल लग्न और दशा से तय होता है।"
                if total_virupas >= 60 * req
                else "ग्रह का परंपरागत षड्बल अपेक्षाकृत कम है — इस क्षेत्र में धीमे और अनुशासित प्रयास अधिक उपयोगी रहते हैं।"
            ),
        }

    for rank, row in enumerate(sorted(results.values(), key=lambda r: r["strength_ratio"], reverse=True), 1):
        row["rank_by_ratio"] = rank
    return {
        "available": True, "planets": results, "verification_status": "approximation",
        "method": "six_component_project_model",
        "limitations": [
            "Saptavargaja uses D1 moolatrikona by sign and natal temporary friendship for all seven divisions.",
            "Time, motion, and aspect components remain approximate. Strength is separate from benefic/malefic nature.",
        ],
        "ishta_phala": {"status": "approximation", "formula": "sqrt(Uchcha Bala * Chesta Bala)",
                        "references": ["https://ignca.gov.in/Asi_data/6945.pdf"]},
    }


def compute_bhava_bala(chart: AstronomyChartResult, shadbala: dict[str, Any]) -> dict[str, Any]:
    """Compute classical three-fold Bhava Bala: Bhavadhipati, Bhava Digbala, and Bhava Drishti Bala."""
    if not shadbala["available"] or not chart.birth_time_known or len(chart.houses) != 12:
        return {"available": False, "reason": "Exact birth time, twelve houses, and Shadbala are required."}

    asc, mc = chart.ascendant_longitude, chart.mc_longitude
    if asc is None or mc is None:
        return {"available": False, "reason": "Ascendant and midheaven are required for directional strength."}

    sun_lon = chart.planets["Sun"].longitude
    moon_lon = chart.planets["Moon"].longitude
    benefics = {"Jupiter", "Venus", "Mercury"}
    if (moon_lon - sun_lon) % 360.0 <= 180.0:
        benefics.add("Moon")

    house_rows: list[dict[str, Any]] = []
    for house in chart.houses:
        h_num = house.house_number
        lord = house.rashi_lord
        adhipati_virupas = float(shadbala["planets"][lord]["total_virupas"])

        sign, degree = divmod(house.cusp_longitude, 30)
        if sign in {2, 5, 6, 10} or (sign == 8 and degree < 15):
            weak_point = asc + 180
        elif sign in {3, 7}:
            weak_point = asc
        elif sign == 11 or (sign == 9 and degree >= 15):
            weak_point = mc
        else:
            weak_point = mc + 180
        dig_virupas = _directional_strength(house.cusp_longitude, weak_point)

        drik_virupas = 0.0
        for p_name in ("Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn"):
            p_data = chart.planets[p_name]
            h_diff = ((house.rashi_index - p_data.rashi_index) % 12) + 1
            aspected = (
                h_diff == 7
                or (p_name == "Mars" and h_diff in (4, 8))
                or (p_name == "Jupiter" and h_diff in (5, 9))
                or (p_name == "Saturn" and h_diff in (3, 10))
            )
            if aspected:
                drik_virupas += 15.0 if p_name in benefics else -10.0
            elif h_diff in {3, 10, 4, 8, 5, 9}:
                drik_virupas += 3.75 if p_name in benefics else -2.5

        total_virupas = adhipati_virupas + dig_virupas + drik_virupas
        total_rupas = round(total_virupas / 60.0, 2)
        ratio = round(total_virupas / 420.0, 4)
        house_rows.append({
            "house": h_num,
            "rashi": house.rashi_name,
            "lord": lord,
            "bhavadhipati_bala": round(adhipati_virupas, 2),
            "bhava_dig_bala": round(dig_virupas, 2),
            "bhava_drik_bala": round(drik_virupas, 2),
            "total_virupas": round(total_virupas, 2),
            "total_rupas": total_rupas,
            "strength_ratio": ratio,
            "lord_plus_one_rupa_estimate": round(shadbala["planets"][lord]["total_rupas"] + 1, 2),
            "interpretation_hi": f"इस पद्धति में भाव {h_num} का अनुमानित बल {total_rupas} रूप है।",
        })

    for rank, row in enumerate(sorted(house_rows, key=lambda r: r["total_virupas"], reverse=True), 1):
        row["rank"] = rank

    return {
        "available": True,
        "status": "computed",
        "verification_status": "approximation",
        "method": "BPHS Ch. 27 angular direction with approximate lord strength and sign-aspect scores",
        "missing_components": ["validated_lord_strength", "degree_based_bhava_drik_bala", "classical_special_adjustments"],
        "references": ["https://vedic-astro.s3.amazonaws.com/books/bhrihat_parasara_hora_shastra.pdf#page=40"],
        "houses": house_rows,
    }


def detect_yogas_and_doshas(chart: AstronomyChartResult) -> dict[str, Any]:
    """Evaluate explicit D1 geometry and retain the convention behind each outcome."""
    planets = chart.planets
    asc = chart.ascendant_rashi_index
    moon = planets["Moon"].rashi_index
    mars = planets["Mars"].rashi_index
    jupiter = planets["Jupiter"].rashi_index
    timed = chart.birth_time_known and asc is not None
    kendra = {1, 4, 7, 10}
    evaluations: list[dict[str, Any]] = []

    def from_sign(planet: str, origin: int) -> int:
        return (planets[planet].rashi_index - origin) % 12 + 1

    def evaluate(
        code: str, name: str, kind: str, names: list[str], conditions: dict[str, bool | None],
        *, exceptions: list[str] | None = None, review: bool = False, cancelled: bool = False,
        evidence: dict[str, Any] | None = None, references: tuple[str, ...] = (),
    ) -> None:
        if None in conditions.values():
            status = "INSUFFICIENT_DATA"
        elif not all(conditions.values()):
            status = "NOT_FORMED"
        elif review:
            status = "NEEDS_VERIFICATION"
        elif cancelled:
            status = "FORMED_BUT_CANCELLED"
        else:
            status = "FORMED"
        evaluations.append({
            "rule_id": code, "rule_version": "3.0", "kind": kind, "name": name, "status": status,
            "present": status == "FORMED", "cancelled": status == "FORMED_BUT_CANCELLED",
            "conditions": conditions, "matched_conditions": [label for label, ok in conditions.items() if ok],
            "exceptions": exceptions or [],
            "evidence": {"chart": "D1", "lagna": chart.ascendant_rashi,
                         "planets": {p: {"sign": planets[p].rashi_name, "house": planets[p].house,
                                        "longitude": planets[p].longitude} for p in names},
                         **(evidence or {})},
            "source_references": list(references), "verification_status": "source_review_required",
        })

    evaluate("budhaditya", "Budhaditya Yoga", "yoga", ["Sun", "Mercury"],
             {"Sun and Mercury share a sign": planets["Sun"].rashi_index == planets["Mercury"].rashi_index})
    evaluate("gajakesari", "Gajakesari Yoga", "yoga", ["Moon", "Jupiter"],
             {"Jupiter occupies a kendra from the Moon": from_sign("Jupiter", moon) in kendra if timed else None},
             evidence={"jupiter_from_moon": from_sign("Jupiter", moon) if timed else None},
             exceptions=["This formation check uses the Moon-kendra definition. Strength qualifiers vary by rule set."])
    evaluate("chandra_mangala", "Chandra-Mangala Yoga", "yoga", ["Moon", "Mars"],
             {"Moon and Mars share a sign or oppose by sign": from_sign("Mars", moon) in {1, 7} if timed else None})

    for name, planet, signs in (
        ("Ruchaka", "Mars", {0, 7, 9}), ("Bhadra", "Mercury", {2, 5}),
        ("Hamsa", "Jupiter", {3, 8, 11}), ("Malavya", "Venus", {1, 6, 11}),
        ("Sasa", "Saturn", {6, 9, 10}),
    ):
        house = from_sign(planet, asc) if timed else None
        evaluate(name.lower(), f"{name} Yoga", "yoga", [planet],
                 {"Planet occupies an own or exaltation sign": planets[planet].rashi_index in signs,
                  "Planet occupies a kendra from Lagna by sign": house in kendra if timed else None},
                 evidence={"planet_from_lagna": house})

    classical = ["Mars", "Mercury", "Jupiter", "Venus", "Saturn"]
    phaladeepika = ("https://ignca.gov.in/Asi_data/6945.pdf#page=85",)
    second_from_moon = [p for p in classical if from_sign(p, moon) == 2] if timed else []
    evaluate("sunapha", "Sunapha Yoga", "yoga", ["Moon", *second_from_moon],
             {"A non-luminary classical planet occupies the second sign from Moon": bool(second_from_moon) if timed else None},
             evidence={"occupants": second_from_moon}, references=phaladeepika)

    benefics = ("Mercury", "Jupiter", "Venus")
    for code, title, group, origin, allowed, citation in (
        ("adhi_moon", "Adhi Yoga from Moon", benefics, moon, {6, 7, 8},
         "https://vedicreader.com/s/shl?s=6df48316e68"),
        ("adhi_lagna", "Adhi Yoga from Lagna", benefics, asc, {6, 7, 8},
         "https://vedicreader.com/s/shl?s=6df48316e68"),
        ("vasumathi_moon", "Vasumathi Yoga from Moon", benefics, moon, {3, 6, 10, 11},
         "https://nithinpalal.com/granthalaya/jyotisha/phaladipika/6"),
        ("vasumathi_lagna", "Vasumathi Yoga from Lagna", benefics, asc, {3, 6, 10, 11},
         "https://nithinpalal.com/granthalaya/jyotisha/phaladipika/6"),
    ):
        relative = {p: from_sign(p, origin) for p in group} if timed else {}
        evaluate(code, title, "yoga", list(group),
                 {"Mercury, Jupiter and Venus occupy the screened houses": (
                     all(h in allowed for h in relative.values()) if timed else None
                 )}, evidence={"houses_from_origin": relative, "screened_houses": sorted(allowed)},
                 exceptions=["Uses the strict three-planet variant; combustion and strength are separate review factors."],
                 references=(citation,))

    ninth_lord = RASHI_LORDS[(asc + 8) % 12] if timed else None
    lakshmi_planets = list(dict.fromkeys(p for p in (ninth_lord, "Venus") if p))
    dignity_houses = {
        p: {"from_lagna": from_sign(p, asc),
            "own_or_exaltation": planets[p].rashi_lord == p or planets[p].rashi_index == _EXALTATION[p][0]}
        for p in lakshmi_planets
    } if timed else {}
    evaluate("lakshmi", "Lakshmi Yoga (Venus and ninth lord)", "yoga", lakshmi_planets,
             {"Venus and ninth lord are in own/exaltation signs in a kendra or trikona":
                  all(r["own_or_exaltation"] and r["from_lagna"] in {1, 4, 5, 7, 9, 10}
                      for r in dignity_houses.values()) if timed else None},
             evidence={"ninth_lord": ninth_lord, "placements": dignity_houses},
             references=("https://nithinpalal.com/granthalaya/jyotisha/phaladipika/6",))

    flankers = [p for p in classical if from_sign(p, moon) in {2, 12}] if timed else []
    angular = [p for p in classical if from_sign(p, asc) in kendra] if timed else []
    evaluate("kemadruma", "Kemadruma Dosha", "dosha", ["Moon", *classical],
             {"No non-luminary classical planet occupies the 2nd or 12th from Moon": not flankers if timed else None},
             cancelled=bool(angular),
             exceptions=["Under the app's Lagna-kendra variant, angular occupancy by a non-luminary classical planet cancels the base formation."],
             evidence={"moon_flankers": flankers, "lagna_kendra_occupants": angular})

    from_lagna = from_sign("Mars", asc) if timed else None
    from_moon = from_sign("Mars", moon) if timed else None
    from_venus = from_sign("Mars", planets["Venus"].rashi_index) if timed else None
    affected_houses = {1, 2, 4, 7, 8, 12}
    exceptions = []
    if mars in {0, 7, 9}:
        exceptions.append("Mars is in an own or exaltation sign. Review the sign-and-house exception for the chosen tradition.")
    if (mars - jupiter) % 12 in {0, 4, 6, 8}:
        exceptions.append("Jupiter conjoins or aspects Mars by sign. Review whether the chosen tradition treats this as mitigation.")
    evaluate("mangal", "Mangal Dosha (Kuja Dosha)", "dosha", ["Mars", "Moon", "Venus", "Jupiter"],
             {"Mars is in a screened house from Lagna or Moon": (
                 from_lagna in affected_houses or from_moon in affected_houses
             ) if timed else None}, review=bool(exceptions), exceptions=exceptions,
             evidence={"from_lagna_house": from_lagna, "from_moon_house": from_moon,
                       "from_venus_house": from_venus, "screened_houses": sorted(affected_houses)})

    lords = [RASHI_LORDS[(asc + h - 1) % 12] for h in (9, 10)] if timed else []
    evaluate("dharma_karmadhipati", "Dharma-Karmadhipati Raj Yoga", "yoga", lords,
             {"Distinct ninth and tenth lords share a sign": (
                 lords[0] != lords[1] and planets[lords[0]].rashi_index == planets[lords[1]].rashi_index
             ) if timed else None})

    debilitated = [p for p, sign in _DEBILITATION_SIGN.items() if p in planets and planets[p].rashi_index == sign]
    dispositor_angles = {}
    if timed:
        for planet in debilitated:
            lord = planets[planet].rashi_lord
            dispositor_angles[planet] = {"dispositor": lord, "from_lagna": from_sign(lord, asc),
                                         "from_moon": from_sign(lord, moon)}
    evaluate("neech_bhanga", "Neech Bhanga", "yoga", debilitated,
             {"At least one planet occupies its debilitation sign": bool(debilitated) if timed else None},
             review=True, exceptions=["Angular dispositors are evidence for review. Other school-specific conditions can apply."],
             evidence={"dispositor_angles": dispositor_angles})

    seven = ["Sun", "Moon", *classical]
    rahu = planets["Rahu"].longitude
    ketu = planets["Ketu"].longitude
    offsets = {p: (planets[p].longitude - rahu) % 360 for p in seven}
    enclosed = all(offset <= 180 for offset in offsets.values()) or all(offset >= 180 or offset == 0 for offset in offsets.values())
    axis_contact = [p for p, offset in offsets.items() if min(offset, abs(offset - 180), 360 - offset) < 1e-6]
    rahu_house = from_sign("Rahu", asc) if timed else None
    types = ("Anant", "Kulik", "Vasuki", "Shankhpal", "Padma", "Mahapadma", "Takshak",
             "Karkotak", "Shankhchud", "Ghatak", "Vishdhar", "Sheshnag")
    evaluate("kaal_sarp", "Kaal Sarp Yoga/Dosha", "dosha", [*seven, "Rahu", "Ketu"],
             {"All seven classical planets occupy one nodal semicircle": enclosed if timed else None},
             review=True, exceptions=["Modern naming by Rahu's whole-sign house. Nodal conjunction and reversal conventions require review."],
             evidence={"rahu_longitude": rahu, "ketu_longitude": ketu, "axis_contacts": axis_contact,
                       "rahu_house": rahu_house, "type_candidate": types[rahu_house - 1] if enclosed and rahu_house else None},
             references=("https://www.bivs.com/kaal-sarp-dosh/",))

    twelve_from_moon = [p for p in classical if from_sign(p, moon) == 12] if timed else []
    evaluate("anapha", "Anapha Yoga", "yoga", ["Moon", *twelve_from_moon],
             {"A non-luminary classical planet occupies the 12th sign from Moon": bool(twelve_from_moon) if timed else None},
             evidence={"occupants": twelve_from_moon}, references=phaladeepika)

    both_flanks = bool(second_from_moon and twelve_from_moon) if timed else None
    evaluate("durudhara", "Durudhara Yoga", "yoga", ["Moon", *second_from_moon, *twelve_from_moon],
             {"Non-luminary classical planets occupy both 2nd and 12th signs from Moon": both_flanks},
             evidence={"second_from_moon": second_from_moon, "twelfth_from_moon": twelve_from_moon},
             references=phaladeepika)

    kendra_lords = {RASHI_LORDS[(asc + h - 1) % 12] for h in (1, 4, 7, 10)} if timed else set()
    trikona_lords = {RASHI_LORDS[(asc + h - 1) % 12] for h in (5, 9)} if timed else set()
    raj_pairs = [
        (kl, tl) for kl in sorted(kendra_lords) for tl in sorted(trikona_lords)
        if kl != tl and (
            planets[kl].rashi_index == planets[tl].rashi_index
            or ((planets[kl].rashi_index - planets[tl].rashi_index) % 12) == 6
        )
    ] if timed else []
    evaluate("raj_yoga", "Kendra-Trikona Raj Yoga", "yoga", sorted({p for pair in raj_pairs for p in pair}),
             {"A Kendra lord conjoins or opposes a distinct Trikona lord": bool(raj_pairs) if timed else None},
             evidence={"pairs": raj_pairs}, references=("Brihat Parashara Hora Shastra Ch. 41",))

    wealth_lords = {RASHI_LORDS[(asc + h - 1) % 12] for h in (2, 11)} if timed else set()
    dhan_pairs = [
        (wl, tl) for wl in sorted(wealth_lords) for tl in sorted(trikona_lords | {RASHI_LORDS[asc]})
        if wl != tl and planets[wl].rashi_index == planets[tl].rashi_index
    ] if timed else []
    evaluate("dhan_yoga", "Dhan Yoga", "yoga", sorted({p for pair in dhan_pairs for p in pair}),
             {"A 2nd/11th wealth lord conjoins a Trikona/Lagna lord": bool(dhan_pairs) if timed else None},
             evidence={"pairs": dhan_pairs}, references=("Brihat Parashara Hora Shastra Ch. 42",))

    dusthana_lords = {h: RASHI_LORDS[(asc + h - 1) % 12] for h in (6, 8, 12)} if timed else {}
    vipreet_hits = [
        {"house_lord_of": h, "lord": lord, "placed_house": from_sign(lord, asc)}
        for h, lord in dusthana_lords.items()
        if from_sign(lord, asc) in {6, 8, 12}
    ] if timed else []
    evaluate("vipreet_raj_yoga", "Vipreet Raj Yoga (Harsha/Sarala/Vimala)", "yoga",
             list(dict.fromkeys(hit["lord"] for hit in vipreet_hits)),
             {"A 6th, 8th, or 12th lord occupies house 6, 8, or 12": bool(vipreet_hits) if timed else None},
             evidence={"matches": vipreet_hits}, references=("Phaladeepika Ch. 6",))

    guru_chandal = planets["Jupiter"].rashi_index == planets["Rahu"].rashi_index or planets["Jupiter"].rashi_index == planets["Ketu"].rashi_index
    evaluate("guru_chandal", "Guru Chandal Yoga", "dosha", ["Jupiter", "Rahu", "Ketu"],
             {"Jupiter conjoins Rahu or Ketu by sign": guru_chandal},
             exceptions=["Evaluates sign conjunction; degree orb, Jupiter dignity, and benefic aspects can significantly soften expression."],
             evidence={"jupiter_sign": planets["Jupiter"].rashi_name, "rahu_sign": planets["Rahu"].rashi_name, "ketu_sign": planets["Ketu"].rashi_name})

    grahan_sun = planets["Sun"].rashi_index in {planets["Rahu"].rashi_index, planets["Ketu"].rashi_index}
    grahan_moon = planets["Moon"].rashi_index in {planets["Rahu"].rashi_index, planets["Ketu"].rashi_index}
    evaluate("grahan_yoga", "Grahan Yoga (Sun/Moon with Nodes)", "dosha", ["Sun", "Moon", "Rahu", "Ketu"],
             {"Sun or Moon conjoins Rahu or Ketu by sign": grahan_sun or grahan_moon},
             exceptions=["Sign conjunction alone does not constitute an exact astronomical eclipse."],
             evidence={"sun_with_node": grahan_sun, "moon_with_node": grahan_moon})

    # Preserve the existing candidate lists for chart and compatibility consumers.
    candidates = [row for row in evaluations if row["status"] in {"FORMED", "FORMED_BUT_CANCELLED"}]
    return {"yogas": [r for r in candidates if r["kind"] == "yoga"],
            "doshas": [r for r in candidates if r["kind"] == "dosha"],
            "evaluations": evaluations}


def scan_transit_events(
    natal_chart: AstronomyChartResult,
    start_utc: datetime,
    days: int,
    *,
    planets: tuple[str, ...] = ("Saturn", "Jupiter", "Rahu", "Ketu", "Mars"),
) -> list[dict[str, Any]]:
    """Detect Rashi ingress and retrograde/direct station dates inside a transit window."""
    base = _utc(start_utc)
    node_type = NodeType(natal_chart.calculation_settings.get("node_type", NodeType.MEAN))
    step_days = 3 if days <= 100 else (7 if days <= 400 else 15)
    num_steps = max(1, (days + step_days - 1) // step_days)
    moon_rashi = natal_chart.planets["Moon"].rashi_index
    lagna_rashi = natal_chart.ascendant_rashi_index

    def _snap(dt: datetime) -> dict[str, tuple[int, bool]]:
        tc = astronomy_engine.calculate_at_utc(
            dt, latitude=0.0, longitude=0.0, iana_timezone=natal_chart.iana_timezone,
            ayanamsa=natal_chart.ayanamsa_mode, house_system=natal_chart.house_system,
            node_type=node_type,
        )
        return {p: (tc.planets[p].rashi_index, tc.planets[p].is_retrograde) for p in planets if p in tc.planets}

    prev_dt = base
    prev_state = _snap(prev_dt)
    events: list[dict[str, Any]] = []
    for idx in range(1, num_steps + 1):
        cur_dt = base + timedelta(days=min(days, idx * step_days))
        cur_state = _snap(cur_dt)
        for p in planets:
            if p not in prev_state or p not in cur_state:
                continue
            prev_r, prev_retro = prev_state[p]
            cur_r, cur_retro = cur_state[p]
            if cur_r != prev_r:
                # Refine ingress to the day inside [prev_dt, cur_dt]
                lo, hi = prev_dt, cur_dt
                while (hi - lo).days > 1:
                    mid = lo + (hi - lo) / 2
                    if _snap(mid)[p][0] == prev_r:
                        lo = mid
                    else:
                        hi = mid
                events.append({
                    "event_type": "rashi_ingress",
                    "planet": p,
                    "date": hi.date().isoformat(),
                    "from_rashi": RASHIS[prev_r],
                    "to_rashi": RASHIS[cur_r],
                    "house_from_moon": ((cur_r - moon_rashi) % 12) + 1 if natal_chart.birth_time_known else None,
                    "house_from_lagna": ((cur_r - lagna_rashi) % 12) + 1 if lagna_rashi is not None else None,
                    "is_retrograde": cur_retro,
                })
            if cur_retro != prev_retro and p not in {"Rahu", "Ketu"}:
                events.append({
                    "event_type": "station_retrograde" if cur_retro else "station_direct",
                    "planet": p,
                    "date": cur_dt.date().isoformat(),
                    "rashi": RASHIS[cur_r],
                    "house_from_moon": ((cur_r - moon_rashi) % 12) + 1 if natal_chart.birth_time_known else None,
                })
        prev_dt, prev_state = cur_dt, cur_state
    events.sort(key=lambda item: item["date"])
    return events


def compute_saturn_sade_sati_timeline(
    natal_chart: AstronomyChartResult,
    center_utc: datetime | None = None,
) -> dict[str, Any]:
    """Scan Saturn transits (including retrograde re-entries) over ±5 years for Sade Sati & Dhaiya."""
    if not natal_chart.birth_time_known:
        return {"available": False, "reason": "Birth time required to fix Moon sign boundaries."}
    ref = _utc(center_utc or datetime.now(UTC))
    moon_rashi = natal_chart.planets["Moon"].rashi_index
    node_type = NodeType(natal_chart.calculation_settings.get("node_type", NodeType.MEAN))
    start = ref - timedelta(days=1825)
    windows: list[dict[str, Any]] = []
    cur_label: str | None = None
    cur_start: str | None = None
    cur_retro = False

    def _phase_at(dt: datetime) -> tuple[str | None, int, bool]:
        tc = astronomy_engine.calculate_at_utc(
            dt, latitude=0.0, longitude=0.0, iana_timezone=natal_chart.iana_timezone,
            ayanamsa=natal_chart.ayanamsa_mode, house_system=natal_chart.house_system, node_type=node_type,
        )
        sat = tc.planets["Saturn"]
        h = ((sat.rashi_index - moon_rashi) % 12) + 1
        label = {
            12: "Sade Sati — Rising (1st Phase)",
            1: "Sade Sati — Peak (2nd Phase)",
            2: "Sade Sati — Setting (3rd Phase)",
            4: "Kantak Shani / Dhaiya (4th from Moon)",
            8: "Ashtama Shani / Dhaiya (8th from Moon)",
        }.get(h)
        return label, h, sat.is_retrograde

    for step in range(0, 123):  # ~10 years in 30-day steps
        dt = start + timedelta(days=step * 30)
        label, _, retro = _phase_at(dt)
        if label != cur_label:
            if cur_label is not None and cur_start is not None:
                windows.append({
                    "phase": cur_label,
                    "start_date": cur_start,
                    "end_date": dt.date().isoformat(),
                    "retrograde_overlap": cur_retro,
                })
            cur_label = label
            cur_start = dt.date().isoformat() if label else None
            cur_retro = retro
        elif retro:
            cur_retro = True
    if cur_label is not None and cur_start is not None:
        windows.append({
            "phase": cur_label,
            "start_date": cur_start,
            "end_date": (start + timedelta(days=3660)).date().isoformat(),
            "retrograde_overlap": cur_retro,
        })

    today_str = ref.date().isoformat()
    return {
        "available": True,
        "natal_moon_rashi": RASHIS[moon_rashi],
        "active_periods": [w for w in windows if w["start_date"] <= today_str <= w["end_date"]],
        "previous_periods": [w for w in windows if w["end_date"] < today_str],
        "upcoming_periods": [w for w in windows if w["start_date"] > today_str],
    }


def compute_gochar(
    natal_chart: AstronomyChartResult,
    transit_utc: datetime | None = None,
    *,
    include_sade_sati_timeline: bool = False,
) -> dict[str, Any]:
    """Evaluate planetary transits (Gochar) relative to natal Moon and natal Lagna."""
    t_utc = _utc(transit_utc or datetime.now(UTC))
    transit_chart = astronomy_engine.calculate_at_utc(
        t_utc,
        latitude=0.0,
        longitude=0.0,
        iana_timezone=natal_chart.iana_timezone,
        ayanamsa=natal_chart.ayanamsa_mode,
        house_system=natal_chart.house_system,
        node_type=NodeType(natal_chart.calculation_settings.get("node_type", NodeType.MEAN)),
        include_outer_planets="Uranus" in natal_chart.planets,
    )
    natal_moon_rashi = natal_chart.planets["Moon"].rashi_index
    natal_lagna_rashi = natal_chart.ascendant_rashi_index

    gochar_planets: dict[str, Any] = {}
    for p_name, t_data in transit_chart.planets.items():
        house_from_moon = ((t_data.rashi_index - natal_moon_rashi) % 12) + 1 if natal_chart.birth_time_known else None
        house_from_lagna = (
            ((t_data.rashi_index - natal_lagna_rashi) % 12) + 1
            if natal_lagna_rashi is not None
            else None
        )
        gochar_planets[p_name] = {
            "transit_rashi": t_data.rashi_name,
            "transit_vedic_rashi": t_data.vedic_rashi_name,
            "degree_in_rashi": t_data.degree_in_rashi,
            "nakshatra": t_data.nakshatra_name,
            "is_retrograde": t_data.is_retrograde,
            "house_from_natal_moon": house_from_moon,
            "house_from_natal_lagna": house_from_lagna,
        }

    sat_from_moon = gochar_planets["Saturn"]["house_from_natal_moon"]
    sade_sati_phase = {12: "Rising (1st Phase)", 1: "Peak (2nd Phase)", 2: "Setting (3rd Phase)"}.get(
        sat_from_moon
    )

    return {
        "transit_datetime_utc": t_utc.isoformat(),
        "natal_moon_rashi": RASHIS[natal_moon_rashi] if natal_chart.birth_time_known else None,
        "dhaiya_active": sat_from_moon in {4, 8} if sat_from_moon is not None else None,
        "dhaiya_house_from_moon": sat_from_moon if sat_from_moon in {4, 8} else None,
        "sade_sati_active": sade_sati_phase is not None if sat_from_moon is not None else None,
        "sade_sati_phase": sade_sati_phase,
        "sade_sati_timeline": (
            compute_saturn_sade_sati_timeline(natal_chart, t_utc)
            if include_sade_sati_timeline and natal_chart.birth_time_known
            else {"available": False}
        ),
        "planets": gochar_planets,
    }


def calculate_panchang(
    target_utc: datetime,
    latitude: float,
    longitude: float,
    iana_timezone: str = "Asia/Kolkata",
    *,
    ayanamsa: AyanamsaMode = AyanamsaMode.LAHIRI,
    lagna_rashi_index: int | None = None,
) -> dict[str, Any]:
    """Calculate traditional Panchang (Tithi, Vaar, Nakshatra, Yoga, Karana, Rahu Kaal)."""
    chart = astronomy_engine.calculate_at_utc(
        target_utc,
        latitude=latitude,
        longitude=longitude,
        iana_timezone=iana_timezone,
        ayanamsa=ayanamsa,
        house_system=HouseSystem.WHOLE_SIGN,
    )

    sun_lon = chart.planets["Sun"].longitude
    moon_lon = chart.planets["Moon"].longitude

    # Tithi (12° Moon-Sun elongation each)
    diff = (moon_lon - sun_lon) % 360.0
    tithi_idx = int(diff // 12.0)  # 0..29
    paksha = "Shukla Paksha" if tithi_idx < 15 else "Krishna Paksha"

    # Yoga (13°20' sum of sidereal Sun + Moon)
    yoga_span = 360.0 / 27.0
    yoga_idx = int(((sun_lon + moon_lon) % 360.0) // yoga_span) % 27

    # Karana (6° Moon-Sun elongation)
    half_tithi_idx = int(diff // 6.0)  # 0..59
    if half_tithi_idx == 0:
        karana = "Kimstughna"
    elif half_tithi_idx >= 57:
        karana = ("Shakuni", "Chatushpada", "Naga")[half_tithi_idx - 57]
    else:
        karana = MOVABLE_KARANAS[(half_tithi_idx - 1) % 7]

    local_dt = target_utc.astimezone(ZoneInfo(iana_timezone))
    weekday_idx = local_dt.weekday()  # Mon=0 .. Sun=6
    vaar_names = (
        "Somavaar (Monday)",
        "Mangalvaar (Tuesday)",
        "Budhavaar (Wednesday)",
        "Guruvaar (Thursday)",
        "Shukravaar (Friday)",
        "Shanivaar (Saturday)",
        "Ravivaar (Sunday)",
    )

    # Rahu Kaal octant index (1..8 of daytime between sunrise and sunset)
    rahu_kaal_slot = {6: 8, 0: 2, 1: 7, 2: 5, 3: 6, 4: 4, 5: 3}[weekday_idx]
    rahu_kaal: dict[str, str] | None = None
    if chart.sunrise_utc and chart.sunset_utc and chart.sunset_utc > chart.sunrise_utc:
        tz = ZoneInfo(iana_timezone)
        sr = chart.sunrise_utc.astimezone(tz)
        ss = chart.sunset_utc.astimezone(tz)
        slot_dur = (ss - sr) / 8
        rk_start = sr + slot_dur * (rahu_kaal_slot - 1)
        rk_end = rk_start + slot_dur
        rahu_kaal = {"start": rk_start.isoformat(), "end": rk_end.isoformat()}

    tz = ZoneInfo(iana_timezone)
    moon_p = chart.planets["Moon"]
    return {
        "local_datetime": local_dt.isoformat(),
        "birth_panchang_date": local_dt.date().isoformat(),
        "iana_timezone": iana_timezone,
        "tithi": {
            "number": tithi_idx + 1,
            "name": TITHI_NAMES[tithi_idx],
            "paksha": paksha,
            "progress_percent": round(((diff % 12.0) / 12.0) * 100.0, 2),
        },
        "vaar": {"name": vaar_names[weekday_idx], "lord": VAAR_LORDS[weekday_idx]},
        "civil_vs_panchang_day_note": (
            "Civil weekday changes at local 00:00 midnight; traditional Vedic Vaar runs from local sunrise to next sunrise."
        ),
        "nakshatra": {
            "name": moon_p.nakshatra_name,
            "lord": moon_p.nakshatra_lord,
            "pada": moon_p.pada,
        },
        "nakshatra_lord": moon_p.nakshatra_lord,
        "rashi_lord": moon_p.rashi_lord,
        "lagna_lord": RASHI_LORDS[lagna_rashi_index] if lagna_rashi_index is not None else None,
        "yoga": {"number": yoga_idx + 1, "name": NITYA_YOGAS[yoga_idx]},
        "karana": karana,
        "sunrise_utc": chart.sunrise_utc.isoformat() if chart.sunrise_utc else None,
        "sunset_utc": chart.sunset_utc.isoformat() if chart.sunset_utc else None,
        "sunrise_local": chart.sunrise_utc.astimezone(tz).isoformat() if chart.sunrise_utc else None,
        "sunset_local": chart.sunset_utc.astimezone(tz).isoformat() if chart.sunset_utc else None,
        "moonrise_utc": chart.moonrise_utc.isoformat() if chart.moonrise_utc else None,
        "moonset_utc": chart.moonset_utc.isoformat() if chart.moonset_utc else None,
        "rahu_kaal": rahu_kaal,
    }


def planetary_degrees(chart: AstronomyChartResult) -> dict[str, Any]:
    if not chart.birth_time_known:
        return {}
    return {name: {"longitude": p.longitude, "degree_in_rashi": p.degree_in_rashi,
                   "longitude_dms": degree_dms(p.longitude),
                   "degree_in_rashi_dms": degree_dms(p.longitude % 30)}
            for name, p in chart.planets.items()}


def run_vedic_module(
    birth_input: AstroBirthInput,
    transit_utc: datetime | None = None,
) -> AstrologyModuleResult:
    """Execute complete Vedic / Parashari astrology calculation."""
    vedic_input = birth_input.model_copy(
        update={
            "ayanamsa": (
                AyanamsaMode.LAHIRI
                if birth_input.ayanamsa == AyanamsaMode.TROPICAL
                else birth_input.ayanamsa
            ),
        }
    )
    return build_vedic_result(vedic_input, astronomy_engine.calculate_chart(vedic_input), transit_utc)


def build_vedic_result(
    birth_input: AstroBirthInput,
    chart: AstronomyChartResult,
    transit_utc: datetime | None = None,
    *,
    full_name: str | None = None,
) -> AstrologyModuleResult:
    """Derive Vedic modules from an already calculated natal chart."""
    transit_utc = transit_utc or datetime.now(UTC)
    transit_utc = transit_utc.astimezone(UTC) if transit_utc.tzinfo else transit_utc.replace(tzinfo=UTC)
    sun_lon = chart.planets["Sun"].longitude
    dignities = {
        p_name: _planet_dignity(p_name, p_data, sun_lon)
        for p_name, p_data in chart.planets.items()
    }
    shodashavarga = compute_shodashavarga(chart)
    dasha, yogini = chart_dashas(chart, transit_utc)
    ashtakavarga = compute_ashtakavarga(chart)
    shadbala = compute_shadbala(chart)
    yogas_doshas = detect_yogas_and_doshas(chart)
    gochar = compute_gochar(chart, transit_utc, include_sade_sati_timeline=True)
    panchang = calculate_panchang(
        chart.utc_datetime,
        birth_input.latitude,
        birth_input.longitude,
        birth_input.iana_timezone,
        ayanamsa=chart.ayanamsa_mode,
        lagna_rashi_index=chart.ascendant_rashi_index,
    )
    from app.modules.reports.charts.svg_charts import (
        build_east_indian_svg,
        build_north_indian_svg,
        build_south_indian_svg,
        build_varga_houses,
    )
    from app.modules.vedic.charts import build_chart_views, build_kundli_chart_layouts

    divisional_layouts = {}
    if chart.birth_time_known:
        for code in (key for key in shodashavarga if key != "D1"):
            houses, signs, asc = build_varga_houses(shodashavarga[code])
            divisional_layouts[code] = {
                "north_indian_svg": build_north_indian_svg(houses, code),
                "south_indian_svg": build_south_indian_svg(signs, asc, code),
                "east_indian_svg": build_east_indian_svg(signs, asc, code),
            }
    chart_layouts = build_kundli_chart_layouts(chart, title="D1 Rashi Kundli")

    status = ModuleStatus.COMPLETED if chart.birth_time_known else ModuleStatus.PARTIAL
    missing = [] if chart.birth_time_known else ["exact_birth_time"]

    sun = chart.planets["Sun"]
    moon = chart.planets["Moon"]
    vim_maha = (dasha.get("current_mahadasha") or {}).get("lord")
    yog_maha = (yogini.get("current_mahadasha") or {}).get("lord")
    yog_planet = (_YOGINI_PLANETS.get(yog_maha) if yog_maha else None)
    yogini_comparison = {
        "vimshottari_mahadasha": vim_maha,
        "yogini_mahadasha": yog_maha,
        "yogini_ruling_planet": yog_planet,
        "planets_align": bool(vim_maha and yog_planet and vim_maha == yog_planet),
        "note": "Agreement between two independent Dasha systems highlights overlapping planetary themes without proving predictive certainty.",
    }

    return AstrologyModuleResult(
        system=AstrologySystem.VEDIC,
        status=status,
        engine_name=chart.engine_name,
        engine_version=chart.engine_version,
        calculation_settings=chart.calculation_settings,
        data={
            "lagna": chart.ascendant_rashi,
            "avakhada": avakhada_chakra(chart, full_name=full_name),
            "planetary_degrees": planetary_degrees(chart),
            "chart_views": build_chart_views(chart, gochar),
            "yogini_dasha": yogini,
            "yogini_vimshottari_comparison": yogini_comparison,
            "janam_rashi": moon.rashi_name,
            "sun_sign": sun.rashi_name,
            "moon_sign": moon.rashi_name,
            "janam_nakshatra": moon.nakshatra_name,
            "nakshatra_pada": moon.pada,
            "chart": chart.model_dump(mode="json"),
            "chart_layouts": chart_layouts,
            "divisional_chart_layouts": divisional_layouts,
            "planetary_dignities": dignities,
            "shodashavarga": shodashavarga,
            "vimshottari_dasha": dasha,
            "shadbala": shadbala,
            "bhava_bala": compute_bhava_bala(chart, shadbala),
            "ashtakavarga": ashtakavarga,
            "yogas_and_doshas": yogas_doshas,
            "gochar": gochar,
            "birth_panchang": panchang,
        },
        warnings=chart.warnings,
        missing_inputs=missing,
        source_references=[
            "Brihat Parashara Hora Shastra",
            "Phaladeepika",
            "Saravali",
        ],
    )
