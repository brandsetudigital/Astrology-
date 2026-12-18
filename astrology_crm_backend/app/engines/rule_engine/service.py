"""Deterministic Astrology Rule Engine matching calculated chart factors to verified rules."""

from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import AstrologySystem, KnowledgeApprovalStatus
from app.engines.knowledge_engine.models import AstrologyRule, KnowledgeSource


def _evaluate_condition(cond: dict[str, Any], facts: dict[str, Any]) -> bool:
    """Evaluate a structured JSON rule condition against extracted astrological facts."""
    supported = {"dosha_present", "yoga_present", "planet_house", "dasha_lord_in", "problem_category_in"}
    if not cond or set(cond) - supported:
        return False
    if "dosha_present" in cond:
        if cond["dosha_present"] not in facts.get("present_doshas", set()):
            return False
    if "yoga_present" in cond:
        if cond["yoga_present"] not in facts.get("present_yogas", set()):
            return False
    if "planet_house" in cond:
        p = cond["planet_house"].get("planet")
        houses = cond["planet_house"].get("houses", [])
        p_house = facts.get("planet_houses", {}).get(p)
        if p_house not in houses:
            return False
    if "dasha_lord_in" in cond:
        if facts.get("current_mahadasha") not in cond["dasha_lord_in"]:
            return False
    if "problem_category_in" in cond:
        cats = set(cond["problem_category_in"])
        if not (cats & facts.get("problem_categories", set())):
            return False
    return True


def extract_chart_facts(
    *,
    module_results: dict[str, dict[str, Any]],
    problem_categories: list[str],
) -> dict[str, Any]:
    """Extract normalized deterministic facts from calculated individual module results."""
    vedic_data = module_results.get(AstrologySystem.VEDIC.value, {}).get("data", {})
    chart = vedic_data.get("chart", {})
    planets = chart.get("planets", {})
    planet_houses = {
        p_name: p_val.get("house")
        for p_name, p_val in planets.items()
        if isinstance(p_val, dict) and p_val.get("house") is not None
    }
    yd = vedic_data.get("yogas_and_doshas", {})
    present_yogas = {y.get("name") for y in yd.get("yogas", []) if y.get("present", True)}
    present_doshas = {d.get("name") for d in yd.get("doshas", []) if d.get("present")}

    dasha = vedic_data.get("vimshottari_dasha", {})
    cur_maha = dasha.get("current_mahadasha", {}).get("lord") if isinstance(dasha.get("current_mahadasha"), dict) else None
    cur_antar = dasha.get("current_antardasha", {}).get("lord") if isinstance(dasha.get("current_antardasha"), dict) else None

    return {
        "birth_time_known": chart.get("birth_time_known", False),
        "lagna": vedic_data.get("lagna") or chart.get("ascendant_rashi"),
        "janam_rashi": vedic_data.get("janam_rashi"),
        "janam_nakshatra": vedic_data.get("janam_nakshatra"),
        "planet_houses": planet_houses,
        "present_yogas": present_yogas,
        "present_doshas": present_doshas,
        "current_mahadasha": cur_maha,
        "current_antardasha": cur_antar,
        "problem_categories": set(problem_categories),
    }


async def match_verified_rules(
    db: AsyncSession,
    *,
    module_results: dict[str, dict[str, Any]],
    problem_categories: list[str],
) -> list[dict[str, Any]]:
    """Match approved DB rules plus built-in classical deterministic rules against calculated data."""
    facts = extract_chart_facts(module_results=module_results, problem_categories=problem_categories)
    matched: list[dict[str, Any]] = []

    # 1. Approved custom rules from DB
    db_rules = (
        await db.execute(
            select(AstrologyRule, KnowledgeSource)
            .outerjoin(KnowledgeSource, KnowledgeSource.id == AstrologyRule.source_id)
            .where(
                AstrologyRule.approval_status == KnowledgeApprovalStatus.APPROVED
            )
        )
    ).all()
    for rule, source in db_rules:
        if source and (not source.is_authorized or source.approval_status != KnowledgeApprovalStatus.APPROVED):
            continue
        if _evaluate_condition(rule.condition_json, facts):
            matched.append(
                {
                    "rule_code": rule.rule_code,
                    "system": rule.astrology_system.value,
                    "category": rule.category,
                    "title": rule.title,
                    "interpretation": rule.interpretation_template,
                    "source": source.title if source else "Approved Rule Database",
                    "reference_book": source.title if source else None,
                    "edition": (source.license_metadata or {}).get("edition") if source else None,
                    "rule_id": str(rule.id),
                    "source_id": str(rule.source_id) if rule.source_id else None,
                    "reference_location": rule.chapter_verse,
                    "rule_version": rule.version,
                    "approved_by": str(rule.approved_by) if rule.approved_by else None,
                    "verification_status": "approved" if source and rule.chapter_verse else "source_review_required",
                    "conditions": rule.condition_json,
                }
            )

    # 2. Deterministic classical rule evaluations grounded strictly in calculated data
    vedic_data = module_results.get(AstrologySystem.VEDIC.value, {}).get("data", {})
    if vedic_data:
        cur_maha = facts.get("current_mahadasha")
        cur_antar = facts.get("current_antardasha")
        if cur_maha:
            matched.append(
                {
                    "rule_code": "VEDIC_ACTIVE_DASHA",
                    "system": "vedic",
                    "category": "timing",
                    "title": f"Active Vimshottari Mahadasha of {cur_maha}" + (f" / Antardasha {cur_antar}" if cur_antar else ""),
                    "interpretation": (
                        f"Current Mahadasha lord is {cur_maha}"
                        + (f" with Antardasha lord {cur_antar}" if cur_antar else "")
                        + ". Classical Parashari principles evaluate results by examining their natal house placement, lordship, and transit strength."
                    ),
                    "source": "Brihat Parashara Hora Shastra (Vimshottari Dasha Adhyaya)",
                }
            )

        for dosha in vedic_data.get("yogas_and_doshas", {}).get("doshas", []):
            if dosha.get("present"):
                matched.append(
                    {
                        "rule_code": f"DOSHA_{dosha.get('name', 'UNKNOWN').upper().replace(' ', '_')}",
                        "system": "vedic",
                        "category": "dosha",
                        "title": f"{dosha.get('name')} Detected",
                        "interpretation": dosha.get("description") or f"{dosha.get('name')} indicators present in natal chart.",
                        "source": "Phaladeepika / Classical Vedic Compendium",
                    }
                )

        for yoga in vedic_data.get("yogas_and_doshas", {}).get("yogas", []):
            if yoga.get("present", True):
                matched.append(
                    {
                        "rule_code": f"YOGA_{yoga.get('name', 'UNKNOWN').upper().replace(' ', '_')}",
                        "system": "vedic",
                        "category": "yoga",
                        "title": f"{yoga.get('name')} Yoga",
                        "interpretation": yoga.get("description") or f"{yoga.get('name')} formed in natal chart.",
                        "source": "Brihat Parashara Hora Shastra",
                    }
                )

    kp_data = module_results.get(AstrologySystem.KP.value, {}).get("data", {})
    if kp_data and kp_data.get("cuspal_sub_lords"):
        matched.append(
            {
                "rule_code": "KP_CUSPAL_SUBLORD",
                "system": "kp",
                "category": "cuspal_signification",
                "title": "KP Placidus Cuspal Sub-Lord Significators Evaluated",
                "interpretation": "KP system evaluates house promise via the Star Lord and Sub Lord of the relevant house cusp (10th for career, 7th for marriage, 2nd/11th for wealth).",
                "source": "KP Reader IV (K.S. Krishnamurti)",
            }
        )

    num_data = module_results.get(AstrologySystem.NUMEROLOGY.value, {}).get("data", {})
    dob_nums = num_data.get("dob_numbers", {})
    if dob_nums:
        matched.append(
            {
                "rule_code": "NUMEROLOGY_MULANK_BHAGYANK",
                "system": "numerology",
                "category": "numerology",
                "title": f"Mulank {dob_nums.get('mulank')} / Bhagyank {dob_nums.get('bhagyank')} / Personal Year {dob_nums.get('personal_year')}",
                "interpretation": f"Ruling birth planet: {dob_nums.get('birth_number_planet')}; Life path planet: {dob_nums.get('life_path_planet')}.",
                "source": "Chaldean & Pythagorean Numerology Standards",
            }
        )

    return matched
