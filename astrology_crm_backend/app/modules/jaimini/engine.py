"""Jaimini Astrology calculation engine (Chara Karakas, Arudhas, Rashi Drishti, Chara Dasha)."""

from datetime import UTC, datetime, timedelta
from typing import Any

from app.core.enums import AstrologySystem, ModuleStatus
from app.engines.astronomy import (
    RASHI_LORDS,
    RASHIS,
    VEDIC_RASHIS,
    AstroBirthInput,
    AyanamsaMode,
    HouseSystem,
    astronomy_engine,
)
from app.modules.vedic.engine import compute_varga_rashi
from app.modules.vedic.schemas import AstrologyModuleResult

CHARA_KARAKA_NAMES: tuple[str, ...] = (
    "Atmakaraka (AK)",
    "Amatyakaraka (AmK)",
    "Bhratrukaraka (BK)",
    "Matrukaraka (MK)",
    "Putrakaraka (PK)",
    "Gnatikaraka (GK)",
    "Darakaraka (DK)",
)

_DUAL_SIGNS = {2, 5, 8, 11}
_MOVABLE_SIGNS = {0, 3, 6, 9}
_FIXED_SIGNS = {1, 4, 7, 10}


def _rashi_drishti_targets(rashi_idx: int) -> list[int]:
    """Return list of sign indices aspected by `rashi_idx` via Jaimini Rashi Drishti."""
    if rashi_idx in _MOVABLE_SIGNS:
        adj = (rashi_idx + 1) % 12
        return sorted(s for s in _FIXED_SIGNS if s != adj)
    if rashi_idx in _FIXED_SIGNS:
        adj = (rashi_idx - 1) % 12
        return sorted(s for s in _MOVABLE_SIGNS if s != adj)
    return sorted(s for s in _DUAL_SIGNS if s != rashi_idx)


def _compute_arudha(start_rashi: int, lord_rashi: int) -> int:
    """Compute Arudha pada with classical Jaimini 1st/7th house exceptions."""
    dist = (lord_rashi - start_rashi) % 12
    arudha = (lord_rashi + dist) % 12
    rel = (arudha - start_rashi) % 12
    if rel in (0, 6):
        arudha = (arudha + 9) % 12  # 10th from arudha
    return arudha


def _stronger_dual_lord(sign_idx: int, planets: dict[str, Any]) -> str:
    """Resolve dual lordship for Scorpio (Mars/Ketu) and Aquarius (Saturn/Rahu)."""
    if sign_idx == 7:
        return "Mars"
    if sign_idx == 10:
        return "Saturn"
    return RASHI_LORDS[sign_idx]


def run_jaimini_module(
    birth_input: AstroBirthInput,
    reference_utc: datetime | None = None,
) -> AstrologyModuleResult:
    """Execute Jaimini Astrology calculations."""
    jaimini_input = birth_input.model_copy(
        update={
            "ayanamsa": (
                AyanamsaMode.LAHIRI
                if birth_input.ayanamsa == AyanamsaMode.TROPICAL
                else birth_input.ayanamsa
            ),
            "house_system": HouseSystem.WHOLE_SIGN,
        }
    )
    chart = astronomy_engine.calculate_chart(jaimini_input)

    # 1. 7 Chara Karakas sorted descending by degree in sign
    seven_planets = ("Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn")
    ranked = sorted(
        ((p, chart.planets[p].degree_in_rashi, chart.planets[p].rashi_name) for p in seven_planets),
        key=lambda item: item[1],
        reverse=True,
    )
    chara_karakas = [
        {
            "karaka": CHARA_KARAKA_NAMES[idx],
            "planet": p_name,
            "degree_in_rashi": deg,
            "rashi": r_name,
        }
        for idx, (p_name, deg, r_name) in enumerate(ranked)
    ]

    # 2. Karakamsha (D9 sign of Atmakaraka)
    ak_planet = ranked[0][0]
    ak_d9_rashi = compute_varga_rashi(chart.planets[ak_planet].longitude, 9)

    # 3. Arudha Lagna (AL) & Upapada Lagna (UL)
    arudha_lagna: dict[str, Any] | None = None
    upapada_lagna: dict[str, Any] | None = None
    chara_dasha: dict[str, Any] | None = None

    if chart.birth_time_known and chart.ascendant_rashi_index is not None:
        lagna_idx = chart.ascendant_rashi_index
        lagna_lord = _stronger_dual_lord(lagna_idx, chart.planets)
        al_idx = _compute_arudha(lagna_idx, chart.planets[lagna_lord].rashi_index)
        arudha_lagna = {
            "rashi_index": al_idx,
            "rashi": RASHIS[al_idx],
            "vedic_rashi": VEDIC_RASHIS[al_idx],
            "house_from_lagna": ((al_idx - lagna_idx) % 12) + 1,
        }

        twelfth_idx = (lagna_idx + 11) % 12
        twelfth_lord = _stronger_dual_lord(twelfth_idx, chart.planets)
        ul_idx = _compute_arudha(twelfth_idx, chart.planets[twelfth_lord].rashi_index)
        upapada_lagna = {
            "rashi_index": ul_idx,
            "rashi": RASHIS[ul_idx],
            "vedic_rashi": VEDIC_RASHIS[ul_idx],
            "house_from_lagna": ((ul_idx - lagna_idx) % 12) + 1,
        }

        # 4. Chara Dasha (KN Rao Savya/Apasavya progression from Lagna)
        ninth_from_lagna = (lagna_idx + 8) % 12
        # Direct if 9th sign is odd-footed (Aries, Taurus, Gemini, Libra, Scorpio, Sagittarius)
        direct_group = {0, 1, 2, 6, 7, 8}
        forward = ninth_from_lagna in direct_group
        ref = reference_utc or datetime.now(UTC)
        cursor = chart.utc_datetime
        periods: list[dict[str, Any]] = []
        active_period: dict[str, Any] | None = None

        for step in range(12):
            sign_idx = (lagna_idx + step) % 12 if forward else (lagna_idx - step) % 12
            lord = _stronger_dual_lord(sign_idx, chart.planets)
            lord_sign = chart.planets[lord].rashi_index
            is_sign_direct = sign_idx in direct_group
            diff = (
                (lord_sign - sign_idx) % 12
                if is_sign_direct
                else (sign_idx - lord_sign) % 12
            )
            years = 12 if diff == 0 else diff
            p_start = cursor
            p_end = cursor + timedelta(days=years * 365.2425)
            cursor = p_end
            entry = {
                "sign": RASHIS[sign_idx],
                "vedic_sign": VEDIC_RASHIS[sign_idx],
                "years": years,
                "start_date": p_start.isoformat(),
                "end_date": p_end.isoformat(),
            }
            periods.append(entry)
            if p_start <= ref < p_end:
                active_period = entry

        chara_dasha = {
            "progression": "direct" if forward else "reverse",
            "current_period": active_period,
            "periods": periods,
        }

    # 5. Rashi Drishti for each planet's sign
    rashi_drishti = {
        p_name: {
            "in_rashi": p_data.rashi_name,
            "aspects_rashis": [RASHIS[t] for t in _rashi_drishti_targets(p_data.rashi_index)],
        }
        for p_name, p_data in chart.planets.items()
    }

    status = ModuleStatus.COMPLETED if chart.birth_time_known else ModuleStatus.PARTIAL
    missing = [] if chart.birth_time_known else ["exact_birth_time"]

    return AstrologyModuleResult(
        system=AstrologySystem.JAIMINI,
        status=status,
        engine_name=chart.engine_name,
        engine_version=chart.engine_version,
        calculation_settings=chart.calculation_settings,
        data={
            "chara_karakas": chara_karakas,
            "karakamsha": {
                "atmakaraka": ak_planet,
                "karakamsha_rashi_index": ak_d9_rashi,
                "karakamsha_rashi": RASHIS[ak_d9_rashi],
                "karakamsha_vedic_rashi": VEDIC_RASHIS[ak_d9_rashi],
            },
            "arudha_lagna": arudha_lagna,
            "upapada_lagna": upapada_lagna,
            "rashi_drishti": rashi_drishti,
            "chara_dasha": chara_dasha,
        },
        warnings=chart.warnings,
        missing_inputs=missing,
        source_references=["Jaimini Sutras", "Predicting Through Jaimini's Chara Dasha"],
    )
