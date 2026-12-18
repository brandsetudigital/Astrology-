"""Tajika / Varshphal (Solar Return Annual Horoscope) calculation engine."""

from datetime import UTC, datetime
from typing import Any

from app.core.enums import AstrologySystem, ModuleStatus
from app.engines.astronomy import (
    RASHI_LORDS,
    RASHIS,
    VEDIC_RASHIS,
    AstroBirthInput,
    AyanamsaMode,
    HouseSystem,
    angular_diff,
    astronomy_engine,
    normalize_deg,
)
from app.modules.vedic.engine import VAAR_LORDS
from app.modules.vedic.schemas import AstrologyModuleResult


def run_varshphal_module(
    birth_input: AstroBirthInput,
    target_year: int | None = None,
) -> AstrologyModuleResult:
    """Calculate Tajika Solar Return chart, Muntha, Varshesh, Tajika Yogas, and Sahams."""
    natal_input = birth_input.model_copy(
        update={
            "ayanamsa": AyanamsaMode.LAHIRI,
            "house_system": HouseSystem.WHOLE_SIGN,
        }
    )
    natal_chart = astronomy_engine.calculate_chart(natal_input)
    if not natal_chart.birth_time_known or natal_chart.ascendant_rashi_index is None:
        return AstrologyModuleResult(
            system=AstrologySystem.VARSHPHAL,
            status=ModuleStatus.NEEDS_INPUT,
            engine_name=natal_chart.engine_name,
            engine_version=natal_chart.engine_version,
            calculation_settings=natal_chart.calculation_settings,
            data={"reason": "Exact birth time required for Solar Return Ascendant and Muntha."},
            warnings=natal_chart.warnings,
            missing_inputs=["exact_birth_time"],
            source_references=["Tajika Neelakanthi"],
        )

    yr = target_year or datetime.now(UTC).year
    natal_sun_lon = natal_chart.planets["Sun"].longitude
    sr_utc = astronomy_engine.find_solar_return_utc(
        natal_sun_lon,
        yr,
        birth_input.date_of_birth.month,
        birth_input.date_of_birth.day,
        ayanamsa=AyanamsaMode.LAHIRI,
    )
    sr_chart = astronomy_engine.calculate_at_utc(
        sr_utc,
        latitude=natal_input.latitude,
        longitude=natal_input.longitude,
        iana_timezone=natal_input.iana_timezone,
        ayanamsa=AyanamsaMode.LAHIRI,
        house_system=HouseSystem.WHOLE_SIGN,
    )

    # Muntha = (Natal Lagna Rashi + Completed Years) mod 12
    completed_years = max(0, yr - birth_input.date_of_birth.year)
    muntha_rashi_idx = (natal_chart.ascendant_rashi_index + completed_years) % 12
    sr_lagna_idx = sr_chart.ascendant_rashi_index or 0
    muntha_house = ((muntha_rashi_idx - sr_lagna_idx) % 12) + 1

    # Varshesh candidates (Muntha lord, Year Lagna lord, Natal Lagna lord, Tri-rashi lord, Din-ratri lord)
    muntha_lord = RASHI_LORDS[muntha_rashi_idx]
    varsha_lagna_lord = RASHI_LORDS[sr_lagna_idx]
    natal_lagna_lord = RASHI_LORDS[natal_chart.ascendant_rashi_index]
    day_lord = VAAR_LORDS[sr_chart.local_datetime.weekday()]
    # Primary Varshesh: Varsha Lagna lord if strong/aspecting lagna, else Muntha lord
    varshesh = varsha_lagna_lord

    # Tajika Yogas (Ithasala / Ishrafa based on Tajika orbs between Varsha Lagna lord & key planets)
    tajika_yogas: list[dict[str, Any]] = []
    seven = ("Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn")
    for i, p1 in enumerate(seven):
        for p2 in seven[i + 1 :]:
            d1 = sr_chart.planets[p1]
            d2 = sr_chart.planets[p2]
            diff = abs(angular_diff(d1.longitude, d2.longitude))
            for asp_name, asp_deg in (("Conjunction", 0.0), ("Sextile", 60.0), ("Square", 90.0), ("Trine", 120.0), ("Opposition", 180.0)):
                if abs(diff - asp_deg) <= 9.0:
                    yoga_type = "Ithasala" if abs(d1.speed_longitude) >= abs(d2.speed_longitude) else "Ishrafa"
                    tajika_yogas.append(
                        {
                            "type": yoga_type,
                            "aspect": asp_name,
                            "planet_1": p1,
                            "planet_2": p2,
                            "orb": round(abs(diff - asp_deg), 2),
                        }
                    )
                    break

    # Key Sahams (Punya Saham, Vidya Saham, Vivaha Saham, Karma Saham)
    is_day = (sr_chart.planets["Sun"].house or 1) in {7, 8, 9, 10, 11, 12}
    asc_lon = sr_chart.ascendant_longitude or 0.0
    sun_lon = sr_chart.planets["Sun"].longitude
    moon_lon = sr_chart.planets["Moon"].longitude
    ven_lon = sr_chart.planets["Venus"].longitude
    sat_lon = sr_chart.planets["Saturn"].longitude
    mars_lon = sr_chart.planets["Mars"].longitude
    merc_lon = sr_chart.planets["Mercury"].longitude

    def _saham(a: float, b: float, c: float) -> dict[str, Any]:
        lon = normalize_deg(a - b + c)
        r_idx = int(lon // 30.0) % 12
        return {"longitude": round(lon, 4), "rashi": RASHIS[r_idx], "house": ((r_idx - sr_lagna_idx) % 12) + 1}

    sahams = {
        "punya_saham": _saham(moon_lon, sun_lon, asc_lon) if is_day else _saham(sun_lon, moon_lon, asc_lon),
        "vidya_saham": _saham(sun_lon, moon_lon, asc_lon) if is_day else _saham(moon_lon, sun_lon, asc_lon),
        "vivaha_saham": _saham(ven_lon, sat_lon, asc_lon),
        "karma_saham": _saham(mars_lon, merc_lon, asc_lon) if is_day else _saham(merc_lon, mars_lon, asc_lon),
    }

    return AstrologyModuleResult(
        system=AstrologySystem.VARSHPHAL,
        status=ModuleStatus.COMPLETED,
        engine_name=sr_chart.engine_name,
        engine_version=sr_chart.engine_version,
        calculation_settings={"target_year": yr, "completed_years": completed_years},
        data={
            "target_year": yr,
            "completed_years": completed_years,
            "solar_return_utc": sr_utc.isoformat(),
            "varsha_lagna": sr_chart.ascendant_rashi,
            "muntha": {
                "rashi": RASHIS[muntha_rashi_idx],
                "vedic_rashi": VEDIC_RASHIS[muntha_rashi_idx],
                "house": muntha_house,
                "lord": muntha_lord,
            },
            "varshesh": {
                "year_lord": varshesh,
                "candidates": {
                    "varsha_lagna_lord": varsha_lagna_lord,
                    "muntha_lord": muntha_lord,
                    "natal_lagna_lord": natal_lagna_lord,
                    "day_lord": day_lord,
                },
            },
            "annual_chart": sr_chart.model_dump(mode="json"),
            "tajika_yogas": tajika_yogas[:20],
            "sahams": sahams,
        },
        warnings=sr_chart.warnings,
        missing_inputs=[],
        source_references=["Tajika Neelakanthi"],
    )
