"""Multi-Astrology Orchestration Engine building Section 18 Combined Analysis."""

import uuid
from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import AstrologySystem, CaseStatus, ModuleStatus, ReviewStatus
from app.engines.combined_analysis.models import CombinedAnalysis
from app.engines.knowledge_engine.service import hybrid_knowledge_search
from app.engines.question_router.service import classify_question, select_applicable_modules
from app.engines.rule_engine.service import match_verified_rules
from app.integrations.openai.service import openai_service
from app.modules.case_management.models import CaseStatusHistory
from app.modules.customer_problems.models import CustomerProblem
from app.modules.customers.models import CustomerConsent, CustomerDocument
from app.modules.remedies.service import evaluate_eligible_remedies
from app.modules.users.models import User
from app.modules.vedic.service import generate_all_astrology_for_case, get_case_astrology_results
from app.utils.access import ensure_case_access, ensure_customer_access
from app.utils.audit import record_audit_log


class StructuredAISynthesis(BaseModel):
    """Validated Pydantic schema for structured OpenAI consultation analysis output."""

    combined_summary: str
    past_period_notes: list[str] = Field(default_factory=list)
    present_period_notes: list[str] = Field(default_factory=list)
    future_traditional_themes: list[str] = Field(default_factory=list)
    common_findings: list[str] = Field(default_factory=list)
    conflicting_findings: list[str] = Field(default_factory=list)
    practical_next_steps: list[str] = Field(default_factory=list)
    system_interpretations: dict[str, str] = Field(default_factory=dict)


def _deterministic_synthesis(
    *,
    language: str,
    question: str,
    problems: list[dict[str, Any]],
    vedic_data: dict[str, Any],
    matched_rules: list[dict[str, Any]],
    numerology_data: dict[str, Any],
    individual_results: list[dict[str, Any]],
) -> StructuredAISynthesis:
    """Rule-grounded deterministic synthesis when OpenAI API key is unavailable or skipped."""
    lang = (language or "en").lower()
    dasha = vedic_data.get("vimshottari_dasha", {})
    cur_maha = (dasha.get("current_mahadasha") or {}).get("lord", "Unknown")
    cur_antar = (dasha.get("current_antardasha") or {}).get("lord", "Unknown")
    lagna = vedic_data.get("lagna") or "Unavailable (birth time unknown)"
    rashi = vedic_data.get("janam_rashi") or "Unknown"
    nak = vedic_data.get("janam_nakshatra") or "Unknown"

    if lang == "hinglish":
        summary = (
            f"Customer ke birth chart ke hisab se Lagna {lagna}, Janam Rashi {rashi}, aur Nakshatra {nak} hai. "
            f"Abhi {cur_maha} Mahadasha aur {cur_antar} Antardasha chal rahi hai. "
            f"Yeh draft analysis classical rules aur calculated data par aadharit hai; final guidance ke liye Astrologer review zaroori hai."
        )
        next_steps = [
            "Astrologer is draft analysis aur sujhaye gaye upayon ko review aur approve karein.",
            "Customer ke sawal aur current Dasha/Gochar ko dhyan mein rakhkar practical career/personal steps samjhayein.",
        ]
    elif lang == "hi":
        summary = (
            f"जातक की जन्म कुंडली के अनुसार लग्न {lagna}, जन्म राशि {rashi} तथा नक्षत्र {nak} है। "
            f"वर्तमान में {cur_maha} महादशा एवं {cur_antar} अंतरदशा सक्रिय है। "
            f"यह प्रारूप विश्लेषण केवल परिकलित ज्योतिषीय तथ्यों पर आधारित है और ज्योतिषी द्वारा समीक्षा के अधीन है।"
        )
        next_steps = [
            "ज्योतिषी द्वारा इस प्रारूप विश्लेषण एवं उपायों की समीक्षा और अनुमोदन आवश्यक है।",
            "अनुमोदन के पश्चात ग्राहक को परामर्श रिपोर्ट प्रदान की जाए।",
        ]
    else:
        summary = (
            f"Based on calculated natal positions, Lagna is {lagna}, Janam Rashi is {rashi}, and Janam Nakshatra is {nak}. "
            f"The active Vimshottari period is {cur_maha} Mahadasha / {cur_antar} Antardasha. "
            f"This draft synthesis reflects calculated charts and verified traditional rules and requires Astrologer review."
        )
        next_steps = [
            "Astrologer must review and approve interpretations and draft remedies before sharing with the customer.",
            "Discuss practical action steps alongside traditional themes during consultation.",
        ]

    # Collect common & conflicting findings across systems
    completed_systems = [r["system"] for r in individual_results if r["status"] in ("completed", "partial")]
    common: list[str] = []
    if len(completed_systems) > 1:
        common.append(
            f"Multi-system calculations completed for: {', '.join(completed_systems)} (agreement is informational, not proof of predictive certainty)."
        )
    for r in matched_rules[:3]:
        common.append(f"[{r['system']}] {r['title']}: {r['interpretation']}")

    conflicts: list[str] = []
    if not vedic_data.get("chart", {}).get("birth_time_known", True):
        conflicts.append("Exact birth time is unknown; Lagna-dependent houses and KP cusps are omitted or qualified.")

    past_notes: list[str] = []
    for maha in (dasha.get("mahadashas") or [])[:2]:
        past_notes.append(
            f"Historical/Early Mahadasha period of {maha.get('lord')} ({maha.get('start_date', '')[:10]} to {maha.get('end_date', '')[:10]})."
        )

    present_notes = [
        f"Active Vimshottari period: {cur_maha} Mahadasha / {cur_antar} Antardasha.",
        f"Customer reported {len(problems)} factual problem(s) under review.",
    ]
    future_themes = [
        "Traditional themes depend on upcoming Antardasha transitions and slow-planet Gochar (Saturn/Jupiter) without guaranteed outcomes."
    ]
    if numerology_data.get("dob_numbers"):
        dn = numerology_data["dob_numbers"]
        future_themes.append(
            f"Numerology Personal Year {dn.get('personal_year')} / Personal Month {dn.get('personal_month')} theme active."
        )

    sys_interps = {}
    for res in individual_results:
        if res["status"] in ("completed", "partial"):
            sys_interps[res["system"]] = f"Calculated {res['system']} data ready; see matched traditional rules and sources."

    return StructuredAISynthesis(
        combined_summary=summary,
        past_period_notes=past_notes,
        present_period_notes=present_notes,
        future_traditional_themes=future_themes,
        common_findings=common,
        conflicting_findings=conflicts,
        practical_next_steps=next_steps,
        system_interpretations=sys_interps,
    )


async def generate_combined_analysis_for_case(
    db: AsyncSession,
    *,
    case_id: uuid.UUID,
    actor: User,
    question: str | None = None,
    language: str = "en",
    analysis_mode: str = "all_applicable",
    ip_address: str | None = None,
) -> tuple[CombinedAnalysis, dict[str, Any]]:
    """Execute Section 12/13/18 multi-astrology orchestration and persist DRAFT CombinedAnalysis."""
    case = await ensure_case_access(db, case_id, actor)
    customer = await ensure_customer_access(db, case.customer_id, actor)

    # Retrieve factual customer problems
    problem_rows = (
        await db.execute(
            select(CustomerProblem).where(CustomerProblem.customer_id == customer.id)
        )
    ).scalars().all()
    customer_problems = [
        {
            "id": str(p.id),
            "category": p.category.value,
            "title": p.problem_title,
            "description": p.detailed_description,
            "question": p.customer_question,
            "start_date": p.problem_start_date.isoformat() if p.problem_start_date else None,
        }
        for p in problem_rows
    ]
    effective_question = (
        question
        or (problem_rows[0].customer_question if problem_rows else None)
        or case.problem_summary
        or "General life & career consultation"
    )

    # Check existing valid calculations to avoid redundant API calls (Section 21)
    existing_calc = await get_case_astrology_results(db, case_id=case.id, actor=actor)
    if not existing_calc.get("calculation_run_id"):
        existing_calc = await generate_all_astrology_for_case(
            db, case_id=case.id, actor=actor, ip_address=ip_address
        )

    calc_run_id = (
        uuid.UUID(existing_calc["calculation_run_id"])
        if existing_calc.get("calculation_run_id")
        else None
    )
    raw_modules = existing_calc.get("individual_module_results", {})

    # Check optional documents & image consent
    docs = (
        await db.execute(select(CustomerDocument).where(CustomerDocument.customer_id == customer.id))
    ).scalars().all()
    consents = (
        await db.execute(select(CustomerConsent).where(CustomerConsent.customer_id == customer.id))
    ).scalars().all()
    has_image_consent = any(
        c.consent_type.value == "image_processing" and c.granted and c.revoked_at is None
        for c in consents
    )
    has_images = any(
        d.document_type.value in ("left_palm", "right_palm", "palm_closeup", "front_face")
        for d in docs
    )

    classification = classify_question(
        effective_question,
        existing_categories=[p["category"] for p in customer_problems],
    )
    module_plan = select_applicable_modules(
        classification=classification,
        analysis_mode=analysis_mode,
        has_birth_time=bool(existing_calc.get("birth_time_known", True)),
        has_palm_or_face_images=has_images,
        has_image_consent=has_image_consent,
    )

    matched_rules = await match_verified_rules(
        db,
        module_results=raw_modules,
        problem_categories=classification["domains"],
    )
    rag_passages = await hybrid_knowledge_search(
        db, query=effective_question, system=None, limit=4
    )
    eligible_remedies = await evaluate_eligible_remedies(
        db,
        module_results=raw_modules,
        problem_categories=classification["domains"],
        limit=5,
    )

    vedic_data = raw_modules.get(AstrologySystem.VEDIC.value, {}).get("data", {})
    chart_data = vedic_data.get("chart", {})
    planets_map = chart_data.get("planets", {})
    planetary_positions = [
        {"planet": k, **(v if isinstance(v, dict) else {})}
        for k, v in planets_map.items()
    ]
    dasha_data = vedic_data.get("vimshottari_dasha", {})
    current_maha = dasha_data.get("current_mahadasha")
    current_antar = dasha_data.get("current_antardasha")
    yogas_doshas = vedic_data.get("yogas_and_doshas", {})
    numerology_data = raw_modules.get(AstrologySystem.NUMEROLOGY.value, {}).get("data", {})

    # Build normalized per-system individual_results list (all 19 modules accounted for)
    individual_results: list[dict[str, Any]] = []
    missing_inputs_all: list[str] = []
    for system in AstrologySystem:
        plan_entry = module_plan.get(system, {"run": False, "reason_status": "not_applicable", "missing_inputs": []})
        stored = raw_modules.get(system.value)
        sys_rules = [r for r in matched_rules if r["system"] == system.value]

        if not plan_entry["run"]:
            st = plan_entry["reason_status"]
            miss = plan_entry.get("missing_inputs", [])
            missing_inputs_all.extend(miss)
            individual_results.append(
                {
                    "system": system.value,
                    "provider": None,
                    "status": st,
                    "calculated_data": {},
                    "matched_rules": [],
                    "traditional_interpretation": None,
                    "timing_windows": [],
                    "sources": [],
                    "limitations": [plan_entry.get("note", f"{system.value} is {st}")],
                }
            )
            continue

        if stored is not None:
            st = stored.get("status", ModuleStatus.COMPLETED.value)
            limitations = list(stored.get("warnings") or [])
            individual_results.append(
                {
                    "system": system.value,
                    "provider": existing_calc.get("engine_name") or "local_astronomy",
                    "status": st,
                    "calculated_data": stored.get("data", {}),
                    "matched_rules": sys_rules,
                    "traditional_interpretation": None,  # Populated below after synthesis
                    "timing_windows": (
                        [current_maha, current_antar]
                        if system == AstrologySystem.VEDIC and (current_maha or current_antar)
                        else []
                    ),
                    "sources": stored.get("source_references") or [],
                    "limitations": limitations,
                }
            )
        else:
            individual_results.append(
                {
                    "system": system.value,
                    "provider": None,
                    "status": ModuleStatus.UNAVAILABLE.value,
                    "calculated_data": {},
                    "matched_rules": [],
                    "traditional_interpretation": None,
                    "timing_windows": [],
                    "sources": [],
                    "limitations": [f"{system.value} calculation not executed in run."],
                }
            )

    # OpenAI structured grounded synthesis (NO PII sent!)
    system_prompt = (
        "You are a senior Vedic & Multi-System Astrology Analyst assisting a human Astrologer. "
        "ONLY use the supplied calculated astrology data, customer-reported problems, verified rules, and approved knowledge passages. "
        "NEVER fabricate planetary positions, dates, citations, or guaranteed future events. "
        "Respond in the requested language: " + language
    )
    ai_input = {
        "language": language,
        "question": effective_question,
        "customer_reported_problems": customer_problems,
        "lagna": vedic_data.get("lagna"),
        "janam_rashi": vedic_data.get("janam_rashi"),
        "janam_nakshatra": vedic_data.get("janam_nakshatra"),
        "current_mahadasha": current_maha,
        "current_antardasha": current_antar,
        "detected_yogas": yogas_doshas.get("yogas", []),
        "detected_doshas": yogas_doshas.get("doshas", []),
        "numerology_summary": numerology_data.get("dob_numbers"),
        "matched_rules": matched_rules,
        "approved_knowledge_passages": rag_passages,
    }
    parsed_ai, ai_meta = await openai_service.generate_structured_analysis(
        system_prompt=system_prompt,
        user_payload=ai_input,
        response_model=StructuredAISynthesis,
    )
    if parsed_ai is None:
        parsed_ai = _deterministic_synthesis(
            language=language,
            question=effective_question,
            problems=customer_problems,
            vedic_data=vedic_data,
            matched_rules=matched_rules,
            numerology_data=numerology_data,
            individual_results=individual_results,
        )

    for item in individual_results:
        if item["status"] in ("completed", "partial"):
            item["traditional_interpretation"] = parsed_ai.system_interpretations.get(
                item["system"],
                f"Grounded {item['system']} calculation completed; review matched rules and citations.",
            )

    max_ver = (
        await db.execute(
            select(func.coalesce(func.max(CombinedAnalysis.analysis_version), 0)).where(
                CombinedAnalysis.case_id == case.id
            )
        )
    ).scalar_one()

    analysis_id = uuid.uuid4()
    response_payload: dict[str, Any] = {
        "case_id": str(case.id),
        "analysis_id": str(analysis_id),
        "customer_reported_problems": customer_problems,
        "question": effective_question,
        "language": language,
        "question_classification": classification,
        "ai_metadata": ai_meta,
        "kundli": {
            "lagna": vedic_data.get("lagna"),
            "janam_rashi": vedic_data.get("janam_rashi"),
            "sun_sign": vedic_data.get("sun_sign"),
            "moon_sign": vedic_data.get("moon_sign"),
            "janam_nakshatra": vedic_data.get("janam_nakshatra"),
            "nakshatra_pada": vedic_data.get("nakshatra_pada"),
            "birth_time_known": chart_data.get("birth_time_known"),
            "chart_layouts": vedic_data.get("chart_layouts"),
        },
        "planetary_positions": planetary_positions,
        "current_mahadasha": current_maha,
        "current_antardasha": current_antar,
        "individual_results": individual_results,
        "past_period_analysis": parsed_ai.past_period_notes,
        "present_period_analysis": parsed_ai.present_period_notes,
        "future_traditional_themes": parsed_ai.future_traditional_themes,
        "detected_yogas": yogas_doshas.get("yogas", []),
        "detected_doshas": yogas_doshas.get("doshas", []),
        "numerology": numerology_data,
        "knowledge_citations": rag_passages,
        "common_findings": parsed_ai.common_findings,
        "conflicting_findings": parsed_ai.conflicting_findings,
        "combined_summary": parsed_ai.combined_summary,
        "remedies": eligible_remedies,
        "missing_inputs": sorted(set(missing_inputs_all)),
        "practical_next_steps": parsed_ai.practical_next_steps,
        "review_status": ReviewStatus.DRAFT.value,
        "approved_by": None,
        "report_url": None,
    }

    analysis_row = CombinedAnalysis(
        id=analysis_id,
        case_id=case.id,
        customer_id=customer.id,
        calculation_run_id=calc_run_id,
        analysis_version=int(max_ver) + 1,
        question=effective_question,
        language=language,
        analysis_mode=analysis_mode,
        response_payload=response_payload,
        review_status=ReviewStatus.DRAFT,
        created_by=actor.id,
    )
    db.add(analysis_row)

    if case.case_status in (CaseStatus.ASSIGNED, CaseStatus.ANALYSIS_IN_PROGRESS, CaseStatus.ANALYSIS_COMPLETED):
        prev = case.case_status
        case.case_status = CaseStatus.REVIEW_PENDING
        case.analysis_completed_at = case.analysis_completed_at or datetime.now(UTC)
        if prev != CaseStatus.REVIEW_PENDING:
            db.add(
                CaseStatusHistory(
                    case_id=case.id,
                    from_status=prev,
                    to_status=CaseStatus.REVIEW_PENDING,
                    changed_by=actor.id,
                    reason="Combined analysis draft generated; awaiting Astrologer review",
                )
            )

    await record_audit_log(
        db,
        actor_user_id=actor.id,
        action="analysis.combined_generated",
        resource_type="combined_analysis",
        resource_id=analysis_row.id,
        ip_address=ip_address,
        details={"case_id": str(case.id), "version": analysis_row.analysis_version},
    )
    await db.commit()
    await db.refresh(analysis_row)
    return analysis_row, response_payload
