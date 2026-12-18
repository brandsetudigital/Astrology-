"""Muhurat Shastra (Electional Auspicious Timing) calculation engine."""

from datetime import UTC, date, datetime, time, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from app.core.enums import AstrologySystem, ModuleStatus
from app.engines.astronomy import AyanamsaMode, HouseSystem, astronomy_engine
from app.modules.vedic.engine import calculate_panchang
from app.modules.vedic.schemas import AstrologyModuleResult

_FAVORABLE_TARAS = {1, 2, 4, 6, 8, 9}  # Janma, Sampat, Kshema, Sadhana, Mitra, Param Mitra


def _tara_bala(day_nak_idx: int, birth_nak_idx: int | None) -> dict[str, Any] | None:
    if birth_nak_idx is None:
        return None
    tara_num = ((day_nak_idx - birth_nak_idx) % 27) % 9 + 1
    return {"tara_number": tara_num, "favorable": tara_num in _FAVORABLE_TARAS}


def _chandra_bala(day_rashi_idx: int, birth_rashi_idx: int | None) -> dict[str, Any] | None:
    if birth_rashi_idx is None:
        return None
    house = ((day_rashi_idx - birth_rashi_idx) % 12) + 1
    return {"house_from_natal_moon": house, "favorable": house in {1, 3, 6, 7, 10, 11}}


def run_muhurat_module(
    *,
    event_type: str,
    start_date: date,
    days_ahead: int,
    latitude: float,
    longitude: float,
    iana_timezone: str = "Asia/Kolkata",
    person_nakshatra_index: int | None = None,
    person_rashi_index: int | None = None,
) -> AstrologyModuleResult:
    """Evaluate Panchang, Tara Bala, Chandra Bala, and Rahu Kaal exclusions over a date window."""
    tz = ZoneInfo(iana_timezone)
    candidates: list[dict[str, Any]] = []

    for offset in range(days_ahead):
        d = start_date + timedelta(days=offset)
        # Check morning auspicious window at 09:30 local time
        local_dt = datetime.combine(d, time(9, 30), tzinfo=tz)
        utc_dt = local_dt.astimezone(UTC)

        chart = astronomy_engine.calculate_at_utc(
            utc_dt,
            latitude=latitude,
            longitude=longitude,
            iana_timezone=iana_timezone,
            ayanamsa=AyanamsaMode.LAHIRI,
            house_system=HouseSystem.WHOLE_SIGN,
        )
        panchang = calculate_panchang(utc_dt, latitude, longitude, iana_timezone)
        moon = chart.planets["Moon"]

        exclusions: list[str] = []
        if panchang["karana"] == "Vishti":
            exclusions.append("Bhadra (Vishti Karana)")
        if panchang["tithi"]["number"] in {4, 9, 14, 30}:
            exclusions.append(f"Rikta/Amavasya Tithi ({panchang['tithi']['name']})")

        tara = _tara_bala(moon.nakshatra_index, person_nakshatra_index)
        if tara is not None and not tara["favorable"]:
            exclusions.append(f"Unfavorable Tara Bala ({tara['tara_number']})")

        chandra = _chandra_bala(moon.rashi_index, person_rashi_index)
        if chandra is not None and not chandra["favorable"]:
            exclusions.append(f"Unfavorable Chandra Bala (house {chandra['house_from_natal_moon']})")

        candidates.append(
            {
                "date": d.isoformat(),
                "sample_time_local": local_dt.isoformat(),
                "vaar": panchang["vaar"],
                "tithi": panchang["tithi"],
                "nakshatra": panchang["nakshatra"],
                "yoga": panchang["yoga"],
                "karana": panchang["karana"],
                "rahu_kaal_avoid": panchang["rahu_kaal"],
                "tara_bala": tara,
                "chandra_bala": chandra,
                "exclusions": exclusions,
                "recommended": len(exclusions) == 0,
            }
        )

    return AstrologyModuleResult(
        system=AstrologySystem.MUHURAT,
        status=ModuleStatus.COMPLETED,
        engine_name=astronomy_engine.engine_name,
        engine_version=astronomy_engine.engine_version,
        calculation_settings={"event_type": event_type, "days_ahead": days_ahead},
        data={
            "event_type": event_type,
            "candidates": candidates,
            "recommended_dates": [c["date"] for c in candidates if c["recommended"]],
        },
        warnings=[],
        missing_inputs=[],
        source_references=["Muhurta Chintamani"],
    )
