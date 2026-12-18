"""Siddhanta Astrology (Astronomical Calculations) engine."""

import math
from typing import Any

from app.core.enums import AstrologySystem, ModuleStatus
from app.engines.astronomy import astronomy_engine
from app.engines.astronomy.engine import _mean_obliquity_deg
from app.engines.astronomy.schemas import AstroBirthInput
from app.modules.vedic.schemas import AstrologyModuleResult


def run_siddhanta_module(birth_input: AstroBirthInput) -> AstrologyModuleResult:
    """Compute classical Siddhanta astronomical parameters from deterministic ephemeris."""
    chart = astronomy_engine.calculate_chart(birth_input)
    jd = chart.julian_day
    obliquity = _mean_obliquity_deg(jd)
    sun_lon = chart.planets["Sun"].longitude
    moon_lon = chart.planets["Moon"].longitude
    elongation = (moon_lon - sun_lon) % 360.0
    lunar_phase_pct = round((1.0 - math.cos(math.radians(elongation))) * 50.0, 2)

    data: dict[str, Any] = {
        "julian_day_ut": jd,
        "utc_datetime": chart.utc_datetime.isoformat(),
        "local_datetime": chart.local_datetime.isoformat(),
        "ayanamsa_mode": chart.ayanamsa_mode.value,
        "ayanamsa_degrees": chart.ayanamsa_value,
        "mean_obliquity_degrees": round(obliquity, 6),
        "sun_moon_elongation_deg": round(elongation, 4),
        "lunar_illumination_percent": lunar_phase_pct,
        "sunrise_utc": chart.sunrise_utc.isoformat() if chart.sunrise_utc else None,
        "sunset_utc": chart.sunset_utc.isoformat() if chart.sunset_utc else None,
        "planetary_ephemeris": {
            name: {
                "longitude": p.longitude,
                "latitude": p.latitude,
                "distance_au": p.distance_au,
                "speed_deg_per_day": p.speed_longitude,
                "is_retrograde": p.is_retrograde,
            }
            for name, p in chart.planets.items()
        },
    }

    return AstrologyModuleResult(
        system=AstrologySystem.SIDDHANTA,
        status=ModuleStatus.COMPLETED if chart.birth_time_known else ModuleStatus.PARTIAL,
        engine_name=chart.engine_name,
        engine_version=chart.engine_version,
        calculation_settings=chart.calculation_settings,
        data=data,
        warnings=chart.warnings,
        missing_inputs=[] if chart.birth_time_known else ["exact_birth_time"],
        source_references=["Surya Siddhanta", "Astronomical Ephemeris Calculations"],
    )
