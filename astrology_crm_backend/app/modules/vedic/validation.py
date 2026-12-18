"""Cross-check immutable Vedic chart data before customer report approval."""

from datetime import datetime, timedelta
from math import isclose, isfinite
from typing import Any, Literal

from pydantic import BaseModel, Field
from pydantic import ValidationError as SchemaError

from app.core.exceptions import ValidationError
from app.engines.astronomy.engine import (
    CALCULATION_REVISION,
    _find_house_for_longitude,
    _sign_and_nakshatra,
)
from app.engines.astronomy.schemas import RASHIS, AstronomyChartResult, HouseSystem
from app.modules.vedic.charts import build_kundli_chart_layouts
from app.modules.vedic.engine import (
    _VARGA_LIST,
    DASHA_YEARS,
    compute_varga_rashi,
    compute_vimshottari_dasha,
)


class KundliValidation(BaseModel):
    status: Literal["valid", "partial", "invalid"]
    errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


def _validate_dasha(data: dict[str, Any], chart: AstronomyChartResult) -> bool:
    try:
        year_days = float(data.get("year_days", 365.2425))
        if year_days != chart.calculation_settings.get("dasha_year_days", 365.2425):
            return False
        reference = datetime.fromisoformat(data["reference_datetime"])
        expected = compute_vimshottari_dasha(
            chart.planets["Moon"].longitude, chart.utc_datetime, reference, year_days=year_days,
            include_pratyantardashas=data.get("timeline_depth") == 3,
        )
        for field in ("birth_nakshatra", "birth_nakshatra_lord", "birth_nakshatra_pada", "balance_at_birth_years"):
            if data.get(field) != expected[field]:
                return False
        if len(data["mahadashas"]) != len(expected["mahadashas"]):
            return False
        for actual, expected_major in zip(data["mahadashas"], expected["mahadashas"], strict=True):
            pairs = [(actual, expected_major)]
            if len(actual["antardashas"]) != len(expected_major["antardashas"]):
                return False
            for period, expected_minor in zip(actual["antardashas"], expected_major["antardashas"], strict=True):
                pairs.append((period, expected_minor))
                actual_subs = period.get("pratyantardashas", [])
                expected_subs = expected_minor.get("pratyantardashas", [])
                if len(actual_subs) != len(expected_subs):
                    return False
                pairs.extend(zip(actual_subs, expected_subs, strict=True))
            for period, target in pairs:
                if period["lord"] != target["lord"] or period["lord"] not in DASHA_YEARS:
                    return False
                for field in ("start_date", "end_date"):
                    if abs(datetime.fromisoformat(period[field]) - datetime.fromisoformat(target[field])) > timedelta(seconds=1):
                        return False
        for field in ("current_mahadasha", "current_antardasha", "current_pratyantardasha"):
            actual, target = data.get(field) or {}, expected.get(field) or {}
            if actual.get("lord") != target.get("lord"):
                return False
            if target and any(abs(datetime.fromisoformat(actual[key]) - datetime.fromisoformat(target[key])) > timedelta(seconds=1)
                              for key in ("start_date", "end_date")):
                return False
    except (KeyError, ValueError, OverflowError, TypeError):
        return False
    return True


def validate_kundli(vedic: dict[str, Any]) -> KundliValidation:
    try:
        chart = AstronomyChartResult.model_validate(vedic.get("chart"))
    except SchemaError:
        return KundliValidation(status="invalid", errors=["The calculation does not contain a valid chart."])

    errors: list[str] = []
    warnings = list(chart.warnings)
    longitudes = [p.longitude for p in chart.planets.values()]
    longitudes.extend(h.cusp_longitude for h in chart.houses)
    if chart.ascendant_longitude is not None:
        longitudes.append(chart.ascendant_longitude)
    if not all(isfinite(value) for value in longitudes):
        return KundliValidation(status="invalid", errors=["The chart contains a non-finite longitude."], warnings=warnings)
    if chart.calculation_settings.get("calculation_revision") != CALCULATION_REVISION:
        errors.append("This calculation predates the current sidereal frame and precision fixes. Regenerate the Kundli.")
    if chart.calculation_settings.get("ayanamsa") != chart.ayanamsa_mode.value or chart.calculation_settings.get("house_system") != chart.house_system.value:
        errors.append("The chart convention differs from its calculation settings.")
    absent = set(("Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn", "Rahu", "Ketu")) - chart.planets.keys()
    if absent:
        errors.append(f"Missing calculated grahas: {', '.join(sorted(absent))}.")

    asc_index = chart.ascendant_rashi_index
    if chart.birth_time_known:
        if (
            asc_index is None or not 0 <= asc_index < 12 or chart.ascendant_longitude is None
            or asc_index != int(chart.ascendant_longitude % 360 / 30)
            or chart.ascendant_rashi != RASHIS[asc_index] or vedic.get("lagna") != chart.ascendant_rashi
        ):
            errors.append("Lagna is inconsistent with the chart longitude or summary.")
        if len(chart.houses) != 12 or {house.house_number for house in chart.houses} != set(range(1, 13)):
            errors.append("The chart does not have exactly twelve numbered houses.")
        if chart.house_system == HouseSystem.WHOLE_SIGN and asc_index is not None:
            if any(h.rashi_index != (asc_index + h.house_number - 1) % 12 for h in chart.houses):
                errors.append("Whole-sign house signs do not follow the Lagna.")
        if chart.ascendant_longitude is not None:
            *_, nakshatra, _, pada = _sign_and_nakshatra(chart.ascendant_longitude)
            if (chart.ascendant_nakshatra, chart.ascendant_pada) != (nakshatra, pada):
                errors.append("Lagna nakshatra or pada does not match its longitude.")
            for code, _, division in _VARGA_LIST:
                varga = (vedic.get("shodashavarga") or {}).get(code) or {}
                if varga.get("ascendant_rashi_index") != compute_varga_rashi(chart.ascendant_longitude, division):
                    errors.append(f"{code} Lagna does not match the divisional calculation.")
        try:
            expected = build_kundli_chart_layouts(chart)["north_indian_houses"] if asc_index is not None and 0 <= asc_index < 12 else {}
        except KeyError:
            expected = None
        if (vedic.get("chart_layouts") or {}).get("north_indian_houses") != expected:
            errors.append("D1 chart labels do not match the planetary and house table.")
    else:
        warnings.append("Birth time is unknown. Time-sensitive natal results are provisional or unavailable.")
        if vedic.get("lagna") or asc_index is not None or chart.houses or any(p.house is not None for p in chart.planets.values()):
            errors.append("A chart without birth time contains Lagna or natal house assignments.")

    for name, planet in chart.planets.items():
        longitude = planet.longitude % 360
        sign_index = int(longitude / 30)
        if not 0 <= planet.longitude < 360 or planet.rashi_index != sign_index or planet.rashi_name != RASHIS[sign_index]:
            errors.append(f"{name} sign does not match its longitude.")
        if not 0.0 <= planet.degree_in_rashi < 30.0 or not isclose(planet.degree_in_rashi, longitude % 30.0, abs_tol=0.01):
            errors.append(f"{name} degree within Rashi is inconsistent with its longitude.")
        if chart.house_system == HouseSystem.WHOLE_SIGN and asc_index is not None:
            if planet.house != (sign_index - asc_index) % 12 + 1:
                errors.append(f"{name} does not match the whole-sign house mapping.")
        elif len(chart.houses) == 12 and planet.house != _find_house_for_longitude(longitude, chart.houses, chart.house_system, asc_index):
            errors.append(f"{name} does not match the calculated house cusps.")
        for code, _, division in _VARGA_LIST:
            varga = (vedic.get("shodashavarga") or {}).get(code) or {}
            actual = (varga.get("planets") or {}).get(name, {}).get("rashi_index")
            if actual != compute_varga_rashi(longitude, division):
                errors.append(f"{code} placement for {name} does not match its longitude.")

    if not chart.birth_time_known and (vedic.get("vimshottari_dasha") or {}).get("mahadashas"):
        errors.append("A chart without a verified time contains exact Vimshottari periods.")

    moon = chart.planets.get("Moon")
    if moon:
        *_, nakshatra, _, pada = _sign_and_nakshatra(moon.longitude)
        if moon.nakshatra_name != nakshatra or moon.pada != pada:
            errors.append("Moon nakshatra or pada does not match lunar longitude.")
        if vedic.get("janam_rashi") != moon.rashi_name or vedic.get("janam_nakshatra") != moon.nakshatra_name or vedic.get("nakshatra_pada") != moon.pada:
            errors.append("Moon sign, nakshatra or pada differs between the chart and summary.")
        distance = moon.longitude % (360 / 108)
        if min(distance, 360 / 108 - distance) <= 0.1:
            warnings.append("The Moon is near a nakshatra-pada boundary. A small birth-time change can change its pada.")
        if chart.birth_time_known and not _validate_dasha(vedic.get("vimshottari_dasha") or {}, chart):
            errors.append("Vimshottari period boundaries or active lords do not match the calculation convention.")

    sun = chart.planets.get("Sun")
    panchang = vedic.get("birth_panchang") or {}
    if sun and moon and panchang:
        expected_tithi = int(((moon.longitude - sun.longitude) % 360.0) // 12.0) + 1
        actual_tithi = (panchang.get("tithi") or {}).get("number")
        if actual_tithi is not None and actual_tithi != expected_tithi:
            errors.append("Birth Panchang Tithi does not match Moon-Sun elongation.")
        expected_yoga = (int(((sun.longitude + moon.longitude) % 360.0) // (360.0 / 27.0)) % 27) + 1
        actual_yoga = (panchang.get("yoga") or {}).get("number")
        if actual_yoga is not None and actual_yoga != expected_yoga:
            errors.append("Birth Panchang Nitya Yoga does not match Sun+Moon longitude.")

    rahu, ketu = chart.planets.get("Rahu"), chart.planets.get("Ketu")
    if rahu and ketu and not isclose((rahu.longitude - ketu.longitude) % 360, 180, abs_tol=0.001):
        errors.append("Rahu and Ketu are not opposite under the recorded node convention.")
    ashtakavarga = vedic.get("ashtakavarga") or {}
    if ashtakavarga.get("available"):
        individual = ashtakavarga.get("bhinnashtakavarga") or {}
        aggregate = ashtakavarga.get("sarvashtakavarga") or {}
        if not individual or aggregate != {sign: sum(rows.get(sign, 0) for rows in individual.values()) for sign in RASHIS}:
            errors.append("Ashtakavarga totals do not match the individual bindu components.")
    if (vedic.get("shadbala") or {}).get("available"):
        warnings.append("Shadbala uses the project’s approximate traditional scoring model with six traceable components.")
    partial = not chart.birth_time_known or chart.calculation_settings.get("birth_time_accuracy") == "estimated"
    return KundliValidation(status="invalid" if errors else "partial" if partial else "valid", errors=errors, warnings=warnings)


def require_valid_kundli(vedic: dict[str, Any]) -> KundliValidation:
    report = validate_kundli(vedic)
    if report.errors:
        raise ValidationError(
            detail="Correct the calculation before approving or publishing the report",
            error_code="KUNDLI_VALIDATION_FAILED",
            details=report.model_dump(),
        )
    return report
