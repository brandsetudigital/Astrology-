"""Read-only traditional guidance for the standalone Kundli."""

from typing import Any

from app.core.enums import RemedyCategory
from app.engines.life_analysis.kundli_extractor import norm_lang
from app.engines.rule_engine.service import extract_chart_facts
from app.modules.remedies.service import (
    SEED_REMEDIES,
    get_remedy_localized_fields,
    remedy_conditions_match,
)

# Show verified devotional & non-commercial practices mapped to verified SEED_REMEDIES.
_DEVOTIONS = {
    "MANTRA_HANUMAN_CHALISA_MARS": ("Lord Hanuman", "श्री हनुमान", "Hanuman Chalisa"),
    "MANTRA_SHANI_SEVA": ("Shani Dev", "शनि देव", "Shani mantra"),
    "MANTRA_GURU_DAAN": ("Brihaspati Dev", "बृहस्पति देव", "Brihaspati mantra"),
    "MANTRA_CHANDRA_KEMADRUMA": ("Lord Shiva", "भगवान शिव", "Om Namah Shivaya"),
    "MANTRA_RAHU_KETU_SHANTI": ("Lord Shiva", "भगवान शिव", "Om Namah Shivaya"),
    "VRAT_BUDH_GREEN_SEVA": ("Lord Ganesh", "श्री गणेश", "Ganesh mantra"),
    "HAVAN_GAYATRI_NAVGRAHA_HOME": ("Navagraha", "नवग्रह", "Navagraha remembrance"),
    "LAL_KITAB_SUN_COPPER": ("Surya Dev (Lal Kitab)", "सूर्य देव (लाल किताब)", "Morning Surya Arghya"),
    "YANTRA_SHUKRA_HARMONY": ("Shukra Harmony & Yantra", "शुक्र शांति एवं यंत्र", "Shukra mantra"),
    "RUDRAKSHA_5_MUKHI_PEACE": ("Gayatri & 5-Mukhi Rudraksha", "गायत्री एवं पंचमुखी रुद्राक्ष", "Gayatri mantra"),
}


def build_chart_guidance(
    details: dict[str, Any], topics: list[str], language: str, *, require_chart_match: bool = False,
) -> dict[str, Any]:
    """Match catalogue conditions without creating case recommendations."""
    facts = extract_chart_facts(module_results={"vedic": {"data": details}}, problem_categories=topics)
    facts["present_doshas"] = {name.split(" (", 1)[0] for name in facts["present_doshas"] if name}
    is_hindi = norm_lang(language) == "hi"
    practices = []
    ratna_review = []
    for remedy in SEED_REMEDIES:
        code = remedy["remedy_code"]
        is_ratna = remedy["remedy_type"] == RemedyCategory.RATNA
        if code not in _DEVOTIONS and not is_ratna:
            continue
        conditions = remedy["rule"]["condition_json"]
        if not remedy_conditions_match(conditions, facts, require_category=True):
            continue
        current_lords = (facts["current_mahadasha"], facts["current_antardasha"])
        matched_lords = [lord for lord in current_lords if lord in conditions.get("dasha_lord_in", ())]
        if require_chart_match:
            if is_ratna:
                continue
            if not matched_lords and not conditions.get("dosha_present"):
                matched_lords = [lord for lord in current_lords if lord and lord == remedy.get("related_planet")]
                if not matched_lords:
                    continue
        localized = get_remedy_localized_fields(code, language)
        if is_ratna:
            ratna_review.append(localized.get("remedy_name", remedy["remedy_name"]))
            continue
        deity, deity_hi, practice = _DEVOTIONS[code]
        when = localized.get("day_and_time", remedy.get("day_and_time"))
        if code == "MANTRA_RAHU_KETU_SHANTI":
            when = "रोज़, सुविधानुसार" if is_hindi else "Daily, at a convenient time"
        practices.append({
            "code": code,
            "practice": practice,
            "remedy_type": remedy["remedy_type"].value if hasattr(remedy["remedy_type"], "value") else str(remedy["remedy_type"]),
            "remedy_name": localized.get("remedy_name", remedy["remedy_name"]),
            "related_planet": remedy.get("related_planet"),
            "deity": deity_hi if is_hindi else deity,
            "mantra": "ॐ नमः शिवाय" if deity == "Lord Shiva" else remedy["mantra_text"],
            "count": "21 स्मरण" if deity == "Navagraha" else remedy.get("repetition_count"),
            "when": when,
            "duration": localized.get("duration", remedy.get("duration")),
            "materials": localized.get("materials", remedy.get("materials") or []),
            "purpose": localized.get("traditional_purpose", remedy.get("traditional_purpose")),
            "precautions": localized.get("precautions", remedy.get("precautions")),
            "alternative": localized.get("alternative_remedy", remedy.get("alternative_remedy")),
            "source": localized.get("source_reference", remedy.get("source_reference")),
            "instructions": localized.get("instructions", remedy.get("instructions")) if require_chart_match else None,
            "dasha_lords": list(dict.fromkeys(matched_lords)),
            "dosha": conditions.get("dosha_present"),
            "topics": [topic for topic in topics if topic in conditions.get("problem_category_in", ())],
        })
    practices.sort(key=lambda practice: (not bool(practice["dasha_lords"]), not bool(practice["dosha"])))
    return {"practices": practices, "ratna_review": ratna_review}
