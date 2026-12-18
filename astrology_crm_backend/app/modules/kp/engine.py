"""KP (Krishnamurti Paddhati) Astrology calculation engine."""

from datetime import datetime
from typing import Any

from app.core.enums import AstrologySystem, ModuleStatus
from app.engines.astronomy import (
    DASHA_SEQUENCE,
    DASHA_YEARS,
    NAKSHATRAS,
    RASHI_LORDS,
    RASHIS,
    AstroBirthInput,
    AyanamsaMode,
    HouseSystem,
    astronomy_engine,
    normalize_deg,
)
from app.engines.astronomy.engine import nakshatra_segment
from app.modules.vedic.charts import build_kp_bhava_chalit
from app.modules.vedic.engine import VAAR_LORDS, compute_vimshottari_dasha
from app.modules.vedic.schemas import AstrologyModuleResult


def get_kp_lords(longitude_deg: float) -> dict[str, Any]:
    """Compute Sign Lord, Star Lord, Sub Lord, and Sub-Sub Lord for a KP longitude."""
    lon = normalize_deg(longitude_deg)
    rashi_idx = int(lon // 30.0) % 12
    sign_lord = RASHI_LORDS[rashi_idx]

    nak_span = 360.0 / 27.0  # 13°20'
    nak_idx, _, pos_in_nak = nakshatra_segment(lon)
    star_lord = DASHA_SEQUENCE[nak_idx % 9]

    # Sub-lord spans proportional to Vimshottari years / 120 inside nak_span
    star_idx = DASHA_SEQUENCE.index(star_lord)
    sub_cursor = 0.0
    sub_lord = star_lord
    sub_span = nak_span * (DASHA_YEARS[star_lord] / 120.0)
    pos_in_sub = 0.0

    for offset in range(9):
        candidate = DASHA_SEQUENCE[(star_idx + offset) % 9]
        span = nak_span * (DASHA_YEARS[candidate] / 120.0)
        if pos_in_nak < sub_cursor + span + 1e-12 or offset == 8:
            sub_lord = candidate
            sub_span = span
            pos_in_sub = max(0.0, pos_in_nak - sub_cursor)
            break
        sub_cursor += span

    # Sub-sub lord inside the sub_span
    sub_idx = DASHA_SEQUENCE.index(sub_lord)
    ss_cursor = 0.0
    sub_sub_lord = sub_lord
    for offset in range(9):
        candidate = DASHA_SEQUENCE[(sub_idx + offset) % 9]
        span = sub_span * (DASHA_YEARS[candidate] / 120.0)
        if pos_in_sub < ss_cursor + span + 1e-12 or offset == 8:
            sub_sub_lord = candidate
            break
        ss_cursor += span

    return {
        "rashi": RASHIS[rashi_idx],
        "nakshatra": NAKSHATRAS[nak_idx],
        "sign_lord": sign_lord,
        "star_lord": star_lord,
        "sub_lord": sub_lord,
        "sub_sub_lord": sub_sub_lord,
    }


def _build_249_horary_table() -> list[tuple[int, float, float]]:
    """Build standard KP 249-sub lookup table mapping horary number (1..249) to start/end lon."""
    nak_span = 360.0 / 27.0
    entries: list[tuple[int, float, float]] = []
    num = 1
    for nak_idx in range(27):
        nak_start = nak_idx * nak_span
        star_lord = DASHA_SEQUENCE[nak_idx % 9]
        star_idx = DASHA_SEQUENCE.index(star_lord)
        cursor = nak_start
        for offset in range(9):
            sub_lord = DASHA_SEQUENCE[(star_idx + offset) % 9]
            span = nak_span * (DASHA_YEARS[sub_lord] / 120.0)
            seg_start = cursor
            seg_end = cursor + span
            cursor = seg_end

            rashi_start = int(seg_start // 30.0)
            rashi_end = int((seg_end - 1e-9) // 30.0)
            if rashi_start != rashi_end and (seg_end - (rashi_end * 30.0)) > 1e-9:
                boundary = rashi_end * 30.0
                entries.append((num, seg_start, boundary))
                num += 1
                entries.append((num, boundary, seg_end))
                num += 1
            else:
                entries.append((num, seg_start, seg_end))
                num += 1
    return entries


_KP_249_TABLE = _build_249_horary_table()


def run_kp_module(
    birth_input: AstroBirthInput,
    *,
    horary_number: int | None = None,
    reference_utc: datetime | None = None,
) -> AstrologyModuleResult:
    """Execute KP Astrology with KP Ayanamsa, Placidus cusps, sub-lords, and significators."""
    kp_input = birth_input.model_copy(
        update={
            "ayanamsa": AyanamsaMode.KP,
            "house_system": HouseSystem.PLACIDUS,
        }
    )
    chart = astronomy_engine.calculate_chart(kp_input)
    warnings = list(chart.warnings)

    horary_asc_longitude: float | None = None
    if horary_number is not None and 1 <= horary_number <= len(_KP_249_TABLE):
        _, h_start, _ = _KP_249_TABLE[horary_number - 1]
        horary_asc_longitude = round(h_start, 6)

    planet_details: dict[str, dict[str, Any]] = {}
    planets_by_house: dict[int, list[str]] = {h: [] for h in range(1, 13)}
    for p_name, p_data in chart.planets.items():
        lords = get_kp_lords(p_data.longitude)
        planet_details[p_name] = {
            "longitude": p_data.longitude,
            "house": p_data.house,
            "is_retrograde": p_data.is_retrograde,
            **lords,
        }
        if p_data.house is not None:
            planets_by_house[p_data.house].append(p_name)

    cuspal_sub_lords: list[dict[str, Any]] = []
    house_owners: dict[int, str] = {}
    for cusp in chart.houses:
        lords = get_kp_lords(cusp.cusp_longitude)
        house_owners[cusp.house_number] = lords["sign_lord"]
        cuspal_sub_lords.append(
            {
                "house": cusp.house_number,
                "cusp_longitude": cusp.cusp_longitude,
                "degree_in_rashi": cusp.degree_in_rashi,
                **lords,
            }
        )

    # KP 4-level Significators per House & inverse Planet Significators
    house_significators: dict[int, dict[str, list[str]]] = {}
    planet_significators: dict[str, dict[str, Any]] = {}
    if chart.birth_time_known:
        star_tenants: dict[str, list[str]] = {}
        owned_by_planet: dict[str, list[int]] = {}
        for h, owner in house_owners.items():
            owned_by_planet.setdefault(owner, []).append(h)
        for p_name, p_info in planet_details.items():
            star_tenants.setdefault(p_info["star_lord"], []).append(p_name)

        for h in range(1, 13):
            occupants = planets_by_house[h]
            owner = house_owners[h]
            level_a = sorted({p for occ in occupants for p in star_tenants.get(occ, [])})
            level_b = sorted(occupants)
            level_c = sorted(star_tenants.get(owner, []))
            level_d = [owner]
            combined = list(dict.fromkeys([*level_a, *level_b, *level_c, *level_d]))
            house_significators[h] = {
                "level_a_star_of_occupants": level_a,
                "level_b_occupants": level_b,
                "level_c_star_of_owner": level_c,
                "level_d_owner": level_d,
                "all_significators": combined,
            }

        for p_name, p_info in planet_details.items():
            star_lord = p_info["star_lord"]
            star_info = planet_details.get(star_lord) or {}
            sig_houses = sorted({
                *[h for h, sigs in house_significators.items() if p_name in sigs["all_significators"]]
            })
            planet_significators[p_name] = {
                "occupied_house": p_info.get("house"),
                "owned_houses": sorted(owned_by_planet.get(p_name, [])),
                "star_lord": star_lord,
                "star_lord_occupied": star_info.get("house"),
                "star_lord_owned": sorted(owned_by_planet.get(star_lord, [])),
                "sub_lord": p_info["sub_lord"],
                "all_signified_houses": sig_houses,
            }

    # Natal Ruling Planets vs Consultation/Query Moment Ruling Planets
    day_lord = VAAR_LORDS[chart.local_datetime.weekday()]
    moon_kp = planet_details["Moon"]
    asc_kp = (
        get_kp_lords(chart.ascendant_longitude)
        if chart.ascendant_longitude is not None
        else None
    )
    natal_ruling_planets = {
        "moment_type": "natal_birth",
        "day_lord": day_lord,
        "moon_sign_lord": moon_kp["sign_lord"],
        "moon_star_lord": moon_kp["star_lord"],
        "moon_sub_lord": moon_kp["sub_lord"],
        "lagna_sign_lord": asc_kp["sign_lord"] if asc_kp else None,
        "lagna_star_lord": asc_kp["star_lord"] if asc_kp else None,
        "lagna_sub_lord": asc_kp["sub_lord"] if asc_kp else None,
    }
    query_utc = reference_utc or datetime.now(chart.utc_datetime.tzinfo)
    query_chart = astronomy_engine.calculate_at_utc(
        query_utc,
        latitude=birth_input.latitude,
        longitude=birth_input.longitude,
        iana_timezone=birth_input.iana_timezone,
        ayanamsa=AyanamsaMode.KP,
        house_system=HouseSystem.PLACIDUS,
    )
    q_moon = get_kp_lords(query_chart.planets["Moon"].longitude)
    q_asc = (
        get_kp_lords(query_chart.ascendant_longitude)
        if query_chart.ascendant_longitude is not None
        else None
    )
    query_ruling_planets = {
        "moment_type": "consultation_query",
        "query_datetime_utc": query_chart.utc_datetime.isoformat(),
        "day_lord": VAAR_LORDS[query_chart.local_datetime.weekday()],
        "moon_sign_lord": q_moon["sign_lord"],
        "moon_star_lord": q_moon["star_lord"],
        "moon_sub_lord": q_moon["sub_lord"],
        "lagna_sign_lord": q_asc["sign_lord"] if q_asc else None,
        "lagna_star_lord": q_asc["star_lord"] if q_asc else None,
        "lagna_sub_lord": q_asc["sub_lord"] if q_asc else None,
    }

    kp_domain_analysis: dict[str, Any] = {}
    if chart.birth_time_known and cuspal_sub_lords:
        domain_rules = (
            ("career", 10, {2, 6, 10, 11}, "10th Cusp Sub Lord & Houses 2, 6, 10, 11"),
            ("job", 6, {2, 6, 10, 11}, "6th Cusp Sub Lord & Service Houses 2, 6, 10, 11"),
            ("business", 7, {2, 7, 10, 11}, "7th Cusp Sub Lord & Trade Houses 2, 7, 10, 11"),
            ("marriage", 7, {2, 7, 11}, "7th Cusp Sub Lord & Partnership Houses 2, 7, 11"),
            ("property", 4, {4, 11, 12}, "4th Cusp Sub Lord & Assets Houses 4, 11, 12"),
            ("education", 4, {4, 5, 9, 11}, "4th/5th Cusp Sub Lord & Learning Houses 4, 5, 9, 11"),
            ("foreign_travel", 12, {3, 9, 12}, "12th Cusp Sub Lord & Travel Houses 3, 9, 12"),
        )
        cusp_map = {c["house"]: c for c in cuspal_sub_lords}
        for key, primary_cusp, target_houses, basis in domain_rules:
            cusp_info = cusp_map.get(primary_cusp, {})
            sub_lord = cusp_info.get("sub_lord")
            sig_houses = (planet_significators.get(sub_lord) or {}).get("all_signified_houses", [])
            matched = sorted(set(sig_houses) & target_houses)
            kp_domain_analysis[key] = {
                "primary_cusp": primary_cusp,
                "cusp_sub_lord": sub_lord,
                "sub_lord_signifies": sig_houses,
                "supportive_houses_matched": matched,
                "basis": basis,
                "interpretation": (
                    f"{primary_cusp}th cusp sub-lord {sub_lord} signifies houses {sig_houses or '—'}; "
                    f"traditional alignment with houses {sorted(target_houses)} shows {len(matched)} supportive indicator(s). "
                    "Timing depends on Dasha-Bhukti activation without event certainty."
                ),
            }

    dasha = compute_vimshottari_dasha(
        chart.planets["Moon"].longitude, chart.utc_datetime, reference_utc, year_days=birth_input.dasha_year_days,
    ) if chart.birth_time_known else {"available": False, "reason": "Verified birth time is required."}

    is_polar_fallback = any("returned Porphyry cusps" in warning for warning in chart.warnings)
    cusp_method = {
        "system": "Porphyry (polar fallback)" if is_polar_fallback else "Placidus", "ayanamsa": "Krishnamurti",
        "verification_status": "library_calculation" if chart.engine_name == "pyswisseph" else "approximation",
        "reference": "https://www.astro.com/swisseph/swephprg.htm",
    }
    if cusp_method["verification_status"] == "approximation":
        warnings.append("KP cusp and sub-lord boundaries should be verified against Swiss Ephemeris for close cusps.")
    status = ModuleStatus.COMPLETED if chart.birth_time_known else ModuleStatus.PARTIAL
    missing = [] if chart.birth_time_known else ["exact_birth_time"]

    return AstrologyModuleResult(
        system=AstrologySystem.KP,
        status=status,
        engine_name=chart.engine_name,
        engine_version=chart.engine_version,
        calculation_settings=chart.calculation_settings,
        data={
            "ayanamsa_value": chart.ayanamsa_value,
            "cusp_method": cusp_method,
            "bhav_chalit": build_kp_bhava_chalit(chart),
            "ascendant": asc_kp,
            "horary_number": horary_number,
            "horary_ascendant_longitude": horary_asc_longitude,
            "planets": planet_details,
            "cuspal_sub_lords": cuspal_sub_lords,
            "house_significators": house_significators,
            "planet_significators": planet_significators,
            "ruling_planets": natal_ruling_planets,
            "natal_ruling_planets": natal_ruling_planets,
            "query_ruling_planets": query_ruling_planets,
            "kp_domain_analysis": kp_domain_analysis,
            "kp_dasha": dasha,
        },
        warnings=warnings,
        missing_inputs=missing,
        source_references=["KP Reader I-VI (K.S. Krishnamurti)"],
    )
