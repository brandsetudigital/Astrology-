"""Report-ready, versioned projection of the existing calculation and consultation payload."""

from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

from pydantic import BaseModel

from app.engines.astronomy.schemas import RASHI_LORDS
from app.modules.customers.models import Customer
from app.modules.vedic.validation import KundliValidation
from app.utils.calendar import add_months_exact


class PersonalizedSections(BaseModel):
    customer_details: dict[str, Any]
    validation: KundliValidation
    kundli_summary: dict[str, Any]
    house_positions: list[dict[str, Any]]
    divisional_charts: dict[str, Any]
    personality_themes: list[dict[str, Any]]
    mahadasha_timeline: list[dict[str, Any]]
    antardasha_timeline: list[dict[str, Any]]
    past_life_periods: list[dict[str, Any]]
    historical_life_stages: dict[str, list[dict[str, Any]]]
    present_life_analysis: dict[str, Any]
    future_life_analysis: dict[str, Any]
    career_analysis: dict[str, Any]
    business_analysis: dict[str, Any]
    financial_analysis: dict[str, Any]
    relationship_analysis: dict[str, Any]
    education_analysis: dict[str, Any]
    family_analysis: dict[str, Any]
    property_analysis: dict[str, Any]
    yogas: list[dict[str, Any]]
    doshas: list[dict[str, Any]]
    sade_sati_analysis: dict[str, Any]
    customer_question_answers: list[dict[str, Any]]
    practical_success_roadmap: list[dict[str, Any]]
    combined_analysis: dict[str, Any]
    calculation_references: list[dict[str, Any]]
    knowledge_references: list[dict[str, Any]]


def period_for_display(period: dict[str, Any], zone: ZoneInfo) -> dict[str, Any]:
    row = {key: value for key, value in period.items() if key != "antardashas"}
    for field in ("start_date", "end_date"):
        if row.get(field):
            date = datetime.fromisoformat(row[field]).astimezone(zone)
            row[f"local_{field}"] = date.date().isoformat()
    return row


def build_personalized_sections(
    *, customer: Customer, payload: dict[str, Any], vedic: dict[str, Any],
    validation: KundliValidation, knowledge: list[dict[str, Any]],
) -> PersonalizedSections:
    chart = vedic.get("chart") or {}
    moon = (chart.get("planets") or {}).get("Moon") or {}
    zone = ZoneInfo(chart.get("iana_timezone") or customer.iana_timezone or "Asia/Kolkata")
    reference = datetime.fromisoformat(payload["reference_datetime"])
    report_day = reference.astimezone(zone).date()
    born = customer.date_of_birth
    age = report_day.year - born.year - ((report_day.month, report_day.day) < (born.month, born.day)) if born else None
    time_known = chart.get("birth_time_known", False)
    ascendant_index = chart.get("ascendant_rashi_index")
    dasha = vedic.get("vimshottari_dasha") or {} if time_known else {}
    majors = dasha.get("mahadashas") or []
    major_rows = [period_for_display(item, zone) for item in majors]
    minor_rows = [
        {"mahadasha": major["lord"], **period_for_display(minor, zone)}
        for major in majors for minor in major["antardashas"]
    ]
    saturn_house = (((vedic.get("gochar") or {}).get("planets") or {}).get("Saturn") or {}).get("house_from_natal_moon") if time_known else None
    numerology = (payload.get("numerology") or {}).get("dob_numbers") or {}
    areas = payload["life_area_analysis"]
    recorded_facts = [fact for fact in payload["customer_reported_facts"] if fact.get("value")]
    past_periods = []
    for period in major_rows:
        start = datetime.fromisoformat(period["start_date"])
        if start >= reference:
            break
        past_periods.append({
            **period,
            "observed_through": min(datetime.fromisoformat(period["end_date"]), reference).astimezone(zone).date().isoformat(),
            "basis": "Calculated Vimshottari period",
        })
    stages = {"childhood": [], "education_years": []}
    if born:
        # These age bands group calculated periods for consultation, independent of actual schooling.
        for key, first, last in (("childhood", 0, 12), ("education_years", 5, 22)):
            stage_start = add_months_exact(born, 12 * first).isoformat()
            stage_end = min(add_months_exact(born, 12 * last), report_day).isoformat()
            if stage_end <= stage_start:
                continue
            stages[key] = [
                {**row, "stage_start": max(row["local_start_date"], stage_start),
                 "stage_end": min(row["local_end_date"], stage_end),
                 "natal_lord": (chart.get("planets") or {}).get(row["lord"])}
                for row in major_rows
                if row["local_start_date"] < stage_end and stage_start < row["local_end_date"]
            ]
    settings = dict(chart.get("calculation_settings") or {})
    return PersonalizedSections(
        customer_details={
            "name": customer.full_name, "date_of_birth": born.isoformat() if born else None,
            "birth_time": customer.birth_time.isoformat() if time_known and customer.birth_time else None,
            "birth_time_accuracy": customer.birth_time_accuracy.value, "birth_place": customer.birth_place,
            "latitude": customer.latitude, "longitude": customer.longitude,
            "occupation": customer.occupation, "education": customer.education, "marital_status": customer.marital_status,
            "timezone": zone.key,
            "ayanamsa": settings.get("ayanamsa"),
            "ayanamsa_value": chart.get("ayanamsa_value"),
            "birth_datetime_utc": chart.get("utc_datetime"),
            "birth_datetime_local": chart.get("local_datetime"),
        },
        validation=validation,
        kundli_summary={
            "age": age, "birth_weekday": born.strftime("%A") if born else None,
            "moon_sign": vedic.get("janam_rashi"), "moon_sign_lord": moon.get("rashi_lord") if time_known else None,
            "possible_moon_signs": vedic.get("possible_moon_signs") or [],
            "moon_sign_is_provisional": not time_known,
            "ascendant": vedic.get("lagna") if time_known else None,
            "ascendant_longitude": chart.get("ascendant_longitude") if time_known else None,
            "ascendant_nakshatra": chart.get("ascendant_nakshatra") if time_known else None,
            "ascendant_pada": chart.get("ascendant_pada") if time_known else None,
            "ascendant_lord": RASHI_LORDS[ascendant_index] if time_known and isinstance(ascendant_index, int) and 0 <= ascendant_index < 12 else None,
            "nakshatra": moon.get("nakshatra_name") if time_known else None,
            "nakshatra_lord": moon.get("nakshatra_lord") if time_known else None,
            "nakshatra_pada": moon.get("pada") if time_known else None,
            "sun_sign": vedic.get("sun_sign"), "mulank": numerology.get("mulank"), "bhagyank": numerology.get("bhagyank"),
            "mahadasha": period_for_display(dasha.get("current_mahadasha") or {}, zone),
            "antardasha": period_for_display(dasha.get("current_antardasha") or {}, zone),
            "pratyantardasha": period_for_display(dasha.get("current_pratyantardasha") or {}, zone),
        },
        house_positions=chart.get("houses", []) if time_known else [],
        divisional_charts=vedic.get("shodashavarga", {}) if time_known else {},
        personality_themes=[rule for rule in knowledge if rule.get("category") in {"personality", "general_life_analysis"}],
        mahadasha_timeline=major_rows, antardasha_timeline=minor_rows,
        past_life_periods=past_periods, historical_life_stages=stages,
        present_life_analysis={
            "customer_reported_facts": recorded_facts,
            "traditional_rules": knowledge,
            "calculation_evidence": payload["current_dasha"] if time_known else {},
            "transits": payload["current_transits"] if time_known else [],
        },
        future_life_analysis=payload["future_analysis"] if time_known else {},
        career_analysis=areas.get("career", {}), business_analysis=areas.get("business", {}),
        financial_analysis=areas.get("finance", {}), relationship_analysis=areas.get("relationship", {}),
        education_analysis=areas.get("education", {}), family_analysis=areas.get("family", {}),
        property_analysis=areas.get("property", {}), yogas=payload["detected_yogas"], doshas=payload["detected_doshas"],
        sade_sati_analysis={
            "saturn_house_from_moon": saturn_house, "sade_sati_active": saturn_house in (12, 1, 2) if saturn_house else None,
            "phase": {12: "Rising", 1: "Peak", 2: "Setting"}.get(saturn_house),
            "dhaiya_active": saturn_house in (4, 8) if saturn_house else None,
            "ashtam_shani_active": saturn_house == 8 if saturn_house else None,
            "as_of": (vedic.get("gochar") or {}).get("transit_datetime_utc"),
        },
        customer_question_answers=payload["question_answers"],
        practical_success_roadmap=payload["practical_action_plan"],
        combined_analysis={
            "common_findings": payload["common_findings"], "different_interpretations": payload["conflicting_findings"],
            "missing_inputs": payload["missing_inputs"], "traditional_timing_windows": payload["traditional_timing_windows"] if time_known else [],
            "reported_problems": payload["customer_reported_problems"], "practical_next_steps": payload["practical_next_steps"],
        },
        calculation_references=[{
            "calculation_run_id": payload["calculation_run_id"], "engine": chart.get("engine_name"),
            "engine_version": chart.get("engine_version"), "settings": settings,
            "julian_day": chart.get("julian_day"), "birth_datetime_utc": chart.get("utc_datetime"),
            "reference_datetime": payload["reference_datetime"], "warnings": validation.warnings,
        }],
        knowledge_references=knowledge,
    )
