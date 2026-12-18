"""Prashna Shastra (Horary Astrology) calculation engine."""

from datetime import UTC, datetime
from typing import Any

from app.core.enums import AstrologySystem, ModuleStatus
from app.engines.astronomy import AyanamsaMode, HouseSystem, astronomy_engine
from app.modules.kp.engine import get_kp_lords, run_kp_module
from app.modules.vedic.engine import calculate_panchang
from app.modules.vedic.schemas import AstrologyModuleResult


def run_prashna_module(
    *,
    question_utc: datetime | None,
    latitude: float,
    longitude: float,
    iana_timezone: str = "Asia/Kolkata",
    horary_number: int | None = None,
    question: str | None = None,
) -> AstrologyModuleResult:
    """Calculate Prashna (question-time) Sidereal chart + optional KP Horary 1-249."""
    q_utc = question_utc or datetime.now(UTC)
    chart = astronomy_engine.calculate_at_utc(
        q_utc,
        latitude=latitude,
        longitude=longitude,
        iana_timezone=iana_timezone,
        ayanamsa=AyanamsaMode.LAHIRI,
        house_system=HouseSystem.WHOLE_SIGN,
    )
    panchang = calculate_panchang(q_utc, latitude, longitude, iana_timezone)

    kp_horary: dict[str, Any] | None = None
    if horary_number is not None:
        from app.engines.astronomy import AstroBirthInput

        local_dt = q_utc.astimezone(chart.local_datetime.tzinfo)
        kp_res = run_kp_module(
            AstroBirthInput(
                date_of_birth=local_dt.date(),
                birth_time=local_dt.time().replace(tzinfo=None),
                latitude=latitude,
                longitude=longitude,
                iana_timezone=iana_timezone,
            ),
            horary_number=horary_number,
            reference_utc=q_utc,
        )
        kp_horary = {
            "horary_number": horary_number,
            "horary_ascendant_longitude": kp_res.data["horary_ascendant_longitude"],
            "ruling_planets": kp_res.data["ruling_planets"],
        }

    moon = chart.planets["Moon"]
    lagna_lord = (
        get_kp_lords(chart.ascendant_longitude)["sign_lord"]
        if chart.ascendant_longitude is not None
        else None
    )

    return AstrologyModuleResult(
        system=AstrologySystem.PRASHNA,
        status=ModuleStatus.COMPLETED,
        engine_name=chart.engine_name,
        engine_version=chart.engine_version,
        calculation_settings={"ayanamsa": "lahiri", "horary_number": horary_number},
        data={
            "question": question,
            "question_utc": q_utc.isoformat(),
            "prashna_lagna": chart.ascendant_rashi,
            "prashna_lagna_lord": lagna_lord,
            "moon_position": moon.model_dump(mode="json"),
            "panchang": panchang,
            "kp_horary": kp_horary,
            "planets": {k: v.model_dump(mode="json") for k, v in chart.planets.items()},
        },
        warnings=chart.warnings,
        missing_inputs=[],
        source_references=["Prashna Marga", "Krishnamurti Horary Astrology"],
    )
