"""Lal Kitab Astrology calculation engine (Fixed-House Chart, Pakka Ghar, Soya Graha, Varshphal)."""

from datetime import UTC, datetime
from typing import Any

from app.core.enums import AstrologySystem, ModuleStatus
from app.engines.astronomy import (
    RASHIS,
    AstroBirthInput,
    AyanamsaMode,
    HouseSystem,
    astronomy_engine,
)
from app.modules.vedic.schemas import AstrologyModuleResult

# Lal Kitab Pakka Ghar (permanent house of each planet)
PAKKA_GHAR: dict[str, int] = {
    "Sun": 1,
    "Moon": 4,
    "Mars": 3,
    "Mercury": 7,
    "Jupiter": 2,
    "Venus": 7,
    "Saturn": 8,
    "Rahu": 12,
    "Ketu": 6,
}

# Lal Kitab Benefic (Uchcha) and Malefic (Neech) houses
LAL_KITAB_EXALTED_HOUSES: dict[str, set[int]] = {
    "Sun": {1},
    "Moon": {2},
    "Mars": {10},
    "Mercury": {6},
    "Jupiter": {4},
    "Venus": {12},
    "Saturn": {7},
    "Rahu": {3, 6},
    "Ketu": {9, 12},
}
LAL_KITAB_DEBILITATED_HOUSES: dict[str, set[int]] = {
    "Sun": {7},
    "Moon": {8},
    "Mars": {4},
    "Mercury": {12},
    "Jupiter": {10},
    "Venus": {6},
    "Saturn": {1},
    "Rahu": {9, 12},
    "Ketu": {3, 6},
}

# Classical Lal Kitab Varshphal house progression table (age mod 12 -> target house mapping)
# Standard Lal Kitab 12-year cycle mapping natal house -> annual house
_VARSHPHAL_MATRIX: dict[int, dict[int, int]] = {
    1: {1: 1, 2: 2, 3: 3, 4: 4, 5: 5, 6: 6, 7: 7, 8: 8, 9: 9, 10: 10, 11: 11, 12: 12},
    2: {1: 4, 2: 9, 3: 5, 4: 8, 5: 10, 6: 12, 7: 3, 8: 11, 9: 7, 10: 6, 11: 1, 12: 2},
    3: {1: 9, 2: 12, 3: 10, 4: 11, 5: 6, 6: 3, 7: 1, 8: 7, 9: 4, 10: 8, 11: 2, 12: 5},
    4: {1: 10, 2: 1, 3: 4, 4: 6, 5: 3, 6: 2, 7: 9, 8: 12, 9: 5, 10: 7, 11: 8, 12: 11},
    5: {1: 11, 2: 8, 3: 9, 4: 1, 5: 7, 6: 10, 7: 4, 8: 3, 9: 12, 10: 2, 11: 5, 12: 6},
    6: {1: 3, 2: 10, 3: 7, 4: 5, 5: 2, 6: 9, 7: 12, 8: 4, 9: 6, 10: 11, 11: 12, 12: 8},
    7: {1: 8, 2: 6, 3: 12, 4: 3, 5: 1, 6: 4, 7: 5, 8: 10, 9: 2, 10: 9, 11: 7, 12: 11},
    8: {1: 6, 2: 11, 3: 1, 4: 9, 5: 8, 6: 5, 7: 2, 8: 7, 9: 3, 10: 12, 11: 4, 12: 10},
    9: {1: 7, 2: 3, 3: 6, 4: 2, 5: 12, 6: 11, 7: 8, 8: 5, 9: 1, 10: 4, 11: 10, 12: 9},
    10: {1: 5, 2: 7, 3: 2, 4: 10, 5: 11, 6: 8, 7: 6, 8: 1, 9: 9, 10: 3, 11: 12, 12: 4},
    11: {1: 12, 2: 5, 3: 8, 4: 7, 5: 4, 6: 1, 7: 11, 8: 9, 9: 10, 10: 2, 11: 6, 12: 3},
    12: {1: 2, 2: 4, 3: 11, 4: 12, 5: 9, 6: 7, 7: 10, 8: 6, 9: 8, 10: 5, 11: 3, 12: 1},
}


def run_lal_kitab_module(
    birth_input: AstroBirthInput,
    target_year: int | None = None,
) -> AstrologyModuleResult:
    """Execute Lal Kitab fixed-house analysis, Pakka Ghar, Soya Hua Graha, and Annual Chart."""
    lk_input = birth_input.model_copy(
        update={
            "ayanamsa": AyanamsaMode.LAHIRI,
            "house_system": HouseSystem.WHOLE_SIGN,
        }
    )
    chart = astronomy_engine.calculate_chart(lk_input)
    if not chart.birth_time_known or chart.ascendant_rashi_index is None:
        return AstrologyModuleResult(
            system=AstrologySystem.LAL_KITAB,
            status=ModuleStatus.NEEDS_INPUT,
            engine_name=chart.engine_name,
            engine_version=chart.engine_version,
            calculation_settings=chart.calculation_settings,
            data={"reason": "Exact birth time required to map Lal Kitab fixed houses."},
            warnings=chart.warnings,
            missing_inputs=["exact_birth_time"],
            source_references=["Lal Kitab (1952 Edition)"],
        )

    fixed_houses: dict[int, dict[str, Any]] = {
        h: {
            "fixed_rashi": RASHIS[h - 1],
            "planets": [],
        }
        for h in range(1, 13)
    }

    planet_analysis: dict[str, dict[str, Any]] = {}
    occupied_houses: set[int] = set()
    for p_name, p_data in chart.planets.items():
        h = p_data.house or 1
        occupied_houses.add(h)
        fixed_houses[h]["planets"].append(p_name)

        pakka = PAKKA_GHAR[p_name]
        state = "neutral"
        if h in LAL_KITAB_EXALTED_HOUSES[p_name]:
            state = "uchcha_house"
        elif h in LAL_KITAB_DEBILITATED_HOUSES[p_name]:
            state = "neech_house"
        elif h == pakka:
            state = "pakka_ghar"

        planet_analysis[p_name] = {
            "lal_kitab_house": h,
            "fixed_sign": RASHIS[h - 1],
            "pakka_ghar": pakka,
            "in_pakka_ghar": h == pakka,
            "house_dignity": state,
        }

    # Soya Hua Graha / Dormant houses (no planet in house and no Lal Kitab 7th-aspect from opposite)
    soya_hua_houses: list[int] = []
    for h in range(1, 13):
        opp_h = ((h + 5) % 12) + 1
        if h not in occupied_houses and opp_h not in occupied_houses:
            soya_hua_houses.append(h)

    # Annual Varshphal mapping
    ref_year = target_year or datetime.now(UTC).year
    running_age = max(1, ref_year - birth_input.date_of_birth.year + 1)
    cycle_year = ((running_age - 1) % 12) + 1
    mapping = _VARSHPHAL_MATRIX[cycle_year]
    annual_chart: dict[str, int] = {
        p_name: mapping[info["lal_kitab_house"]]
        for p_name, info in planet_analysis.items()
    }

    # Traditional precautions & restrictions
    restrictions = [
        "All Lal Kitab Upay (remedies) must be reviewed by a qualified Astrologer before advising.",
        "Follow daytime execution rules (sunrise to sunset) and avoid environmental pollution.",
    ]

    return AstrologyModuleResult(
        system=AstrologySystem.LAL_KITAB,
        status=ModuleStatus.COMPLETED,
        engine_name=chart.engine_name,
        engine_version=chart.engine_version,
        calculation_settings=chart.calculation_settings,
        data={
            "fixed_house_chart": fixed_houses,
            "planet_analysis": planet_analysis,
            "soya_hua_houses": soya_hua_houses,
            "varshphal": {
                "target_year": ref_year,
                "running_age": running_age,
                "cycle_year": cycle_year,
                "annual_planet_houses": annual_chart,
            },
            "traditional_restrictions": restrictions,
        },
        warnings=chart.warnings,
        missing_inputs=[],
        source_references=["Lal Kitab (1952 Edition)"],
    )
