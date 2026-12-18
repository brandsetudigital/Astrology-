"""Western / Hellenistic Astrology calculation engine (Tropical, Aspects, Progressions, Solar Return, Synastry)."""

from datetime import UTC, datetime, timedelta
from typing import Any

from app.core.enums import AstrologySystem, ModuleStatus
from app.engines.astronomy import (
    RASHIS,
    AstroBirthInput,
    AstronomyChartResult,
    AyanamsaMode,
    HouseSystem,
    angular_diff,
    astronomy_engine,
    normalize_deg,
)
from app.modules.vedic.schemas import AstrologyModuleResult

_ASPECTS: tuple[tuple[str, float, float], ...] = (
    ("Conjunction", 0.0, 8.0),
    ("Sextile", 60.0, 6.0),
    ("Square", 90.0, 7.0),
    ("Trine", 120.0, 8.0),
    ("Opposition", 180.0, 8.0),
)

_SIGN_ELEMENTS: tuple[str, ...] = (
    "Fire", "Earth", "Air", "Water",
    "Fire", "Earth", "Air", "Water",
    "Fire", "Earth", "Air", "Water",
)
_SIGN_MODALITIES: tuple[str, ...] = (
    "Cardinal", "Fixed", "Mutable",
    "Cardinal", "Fixed", "Mutable",
    "Cardinal", "Fixed", "Mutable",
    "Cardinal", "Fixed", "Mutable",
)


def compute_aspects(
    planets_a: dict[str, Any],
    planets_b: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Compute major Ptolemaic aspects within one chart or between two charts (synastry)."""
    same_chart = planets_b is None
    other = planets_a if same_chart else planets_b
    names_a = list(planets_a.keys())
    names_b = list(other.keys())
    found: list[dict[str, Any]] = []

    for i, p1 in enumerate(names_a):
        start_j = i + 1 if same_chart else 0
        for p2 in names_b[start_j:]:
            diff = abs(angular_diff(planets_a[p1].longitude, other[p2].longitude))
            for aspect_name, exact_angle, max_orb in _ASPECTS:
                orb = abs(diff - exact_angle)
                if orb <= max_orb:
                    found.append(
                        {
                            "planet_1": p1,
                            "planet_2": p2,
                            "aspect": aspect_name,
                            "exact_angle": exact_angle,
                            "orb": round(orb, 3),
                        }
                    )
                    break
    return found


def compute_western_synastry(
    chart_a: AstronomyChartResult,
    chart_b: AstronomyChartResult,
) -> dict[str, Any]:
    """Compute Western synastry cross-aspects and composite midpoint planets."""
    cross_aspects = compute_aspects(chart_a.planets, chart_b.planets)
    composite_planets: dict[str, dict[str, Any]] = {}
    for p_name, pa in chart_a.planets.items():
        if p_name in chart_b.planets:
            pb = chart_b.planets[p_name]
            # Shorter arc midpoint
            diff = angular_diff(pb.longitude, pa.longitude)
            mid = normalize_deg(pa.longitude + diff / 2.0)
            r_idx = int(mid // 30.0) % 12
            composite_planets[p_name] = {
                "longitude": round(mid, 6),
                "sign": RASHIS[r_idx],
                "degree_in_sign": round(mid % 30.0, 4),
            }
    return {
        "cross_aspects": cross_aspects,
        "composite_planets": composite_planets,
    }


def run_western_module(
    birth_input: AstroBirthInput,
    *,
    transit_utc: datetime | None = None,
    target_year: int | None = None,
) -> AstrologyModuleResult:
    """Execute Tropical Western / Hellenistic Astrology calculations."""
    west_input = birth_input.model_copy(
        update={
            "ayanamsa": AyanamsaMode.TROPICAL,
            "house_system": (
                HouseSystem.PLACIDUS
                if birth_input.house_system == HouseSystem.WHOLE_SIGN
                else birth_input.house_system
            ),
            "include_outer_planets": True,
        }
    )
    chart = astronomy_engine.calculate_chart(west_input)

    element_counts = {"Fire": 0, "Earth": 0, "Air": 0, "Water": 0}
    modality_counts = {"Cardinal": 0, "Fixed": 0, "Mutable": 0}
    for p_name, p_data in chart.planets.items():
        if p_name in {"Rahu", "Ketu"}:
            continue
        element_counts[_SIGN_ELEMENTS[p_data.rashi_index]] += 1
        modality_counts[_SIGN_MODALITIES[p_data.rashi_index]] += 1

    natal_aspects = compute_aspects(chart.planets)

    # Current Transits
    t_utc = transit_utc or datetime.now(UTC)
    transit_chart = astronomy_engine.calculate_at_utc(
        t_utc,
        latitude=west_input.latitude,
        longitude=west_input.longitude,
        iana_timezone=west_input.iana_timezone,
        ayanamsa=AyanamsaMode.TROPICAL,
        house_system=west_input.house_system,
        include_outer_planets=True,
    )
    transit_aspects = compute_aspects(transit_chart.planets, chart.planets)

    # Secondary Progressions (1 day after birth = 1 year of life)
    age_years = (t_utc - chart.utc_datetime).total_seconds() / (365.2425 * 86400.0)
    progressed_utc = chart.utc_datetime + timedelta(days=max(0.0, age_years))
    progressed_chart = astronomy_engine.calculate_at_utc(
        progressed_utc,
        latitude=west_input.latitude,
        longitude=west_input.longitude,
        iana_timezone=west_input.iana_timezone,
        ayanamsa=AyanamsaMode.TROPICAL,
        house_system=west_input.house_system,
        include_outer_planets=True,
    )

    # Solar Return
    sr_year = target_year or t_utc.year
    sr_utc = astronomy_engine.find_solar_return_utc(
        chart.planets["Sun"].longitude,
        sr_year,
        birth_input.date_of_birth.month,
        birth_input.date_of_birth.day,
        ayanamsa=AyanamsaMode.TROPICAL,
    )
    sr_chart = astronomy_engine.calculate_at_utc(
        sr_utc,
        latitude=west_input.latitude,
        longitude=west_input.longitude,
        iana_timezone=west_input.iana_timezone,
        ayanamsa=AyanamsaMode.TROPICAL,
        house_system=west_input.house_system,
        include_outer_planets=True,
    )

    status = ModuleStatus.COMPLETED if chart.birth_time_known else ModuleStatus.PARTIAL
    missing = [] if chart.birth_time_known else ["exact_birth_time"]

    return AstrologyModuleResult(
        system=AstrologySystem.WESTERN,
        status=status,
        engine_name=chart.engine_name,
        engine_version=chart.engine_version,
        calculation_settings=chart.calculation_settings,
        data={
            "big_three": {
                "sun_sign": chart.planets["Sun"].rashi_name,
                "moon_sign": chart.planets["Moon"].rashi_name,
                "rising_sign": chart.ascendant_rashi,
            },
            "elements": element_counts,
            "modalities": modality_counts,
            "natal_chart": chart.model_dump(mode="json"),
            "natal_aspects": natal_aspects,
            "transit_aspects": transit_aspects[:30],
            "secondary_progressions": {
                "age_years": round(age_years, 2),
                "progressed_sun": progressed_chart.planets["Sun"].model_dump(mode="json"),
                "progressed_moon": progressed_chart.planets["Moon"].model_dump(mode="json"),
            },
            "solar_return": {
                "target_year": sr_year,
                "solar_return_utc": sr_utc.isoformat(),
                "ascendant_sign": sr_chart.ascendant_rashi,
                "moon_sign": sr_chart.planets["Moon"].rashi_name,
            },
        },
        warnings=chart.warnings,
        missing_inputs=missing,
        source_references=["Hellenistic / Modern Tropical Astrology Standards"],
    )
