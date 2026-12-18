"""Service layer orchestrating Sampoorna Jeevan Vishleshan — Complete Life Analysis Engine."""

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import AstrologySystem, CaseStatus, ConsentType, ReviewStatus
from app.core.exceptions import NotFoundError, ValidationError
from app.engines.astronomy import AstronomyChartResult, angular_diff, astronomy_engine
from app.engines.combined_analysis.models import CombinedAnalysis
from app.engines.knowledge_engine.service import hybrid_knowledge_search
from app.engines.life_analysis.combined_engine import (
    build_general_and_life_area_analysis,
    generate_life_ai_synthesis,
)
from app.engines.life_analysis.future_engine import run_future_period_engine
from app.engines.life_analysis.kundli_extractor import (
    build_bhava_analysis,
    build_calculation_settings_summary,
    build_natal_phaladesh,
    compute_planetary_aspects,
    enrich_yogas_and_doshas,
    norm_lang,
)
from app.engines.life_analysis.past_engine import run_past_period_engine
from app.engines.life_analysis.present_engine import run_present_period_engine
from app.engines.life_analysis.timeline_engine import build_traditional_timing_windows
from app.engines.problem_engine.service import analyze_customer_problems
from app.engines.question_router.service import classify_question, select_applicable_modules
from app.engines.rule_engine.service import match_verified_rules
from app.engines.success_engine.service import build_success_guidance
from app.modules.birth_profiles.models import CustomerBirthProfile
from app.modules.case_management.models import CaseStatusHistory
from app.modules.consultation.models import AstrologerReview
from app.modules.customer_problems.models import CustomerProblem
from app.modules.customers.models import CustomerDocument
from app.modules.customers.service import has_active_consent
from app.modules.life_analysis.models import (
    AnalysisSource,
    CustomerProblemAnalysis,
    CustomerQuestionAnswer,
    FuturePeriodAnalysis,
    LifeAnalysisRun,
    LifeAreaAnalysis,
    PastPeriodAnalysis,
    PresentPeriodAnalysis,
    SuccessGuidance,
    TraditionalTimingWindow,
)
from app.modules.life_analysis.result import build_personalized_sections
from app.modules.life_analysis.schemas import ConfirmedPastEvent
from app.modules.remedies.models import CustomerRemedy
from app.modules.remedies.service import build_remedy_purchase_review, evaluate_eligible_remedies
from app.modules.reports.charts.svg_charts import (
    build_east_indian_svg,
    build_north_indian_svg,
    build_south_indian_svg,
    build_varga_houses,
    build_western_circular_svg,
)
from app.modules.users.models import User
from app.modules.vedic.charts import build_birth_chart
from app.modules.vedic.schemas import OptionalMethodInputs
from app.modules.vedic.service import (
    _hash_input,
    customer_to_birth_input,
    generate_all_astrology_for_case,
    get_case_astrology_results,
)
from app.modules.vedic.validation import KundliValidation, require_valid_kundli, validate_kundli
from app.utils.access import ensure_case_access, ensure_customer_access
from app.utils.audit import record_audit_log

_ALLOWED_LIFE_CORRECTIONS = {
    "general_life_analysis",
    "combined_summary",
    "common_findings",
    "conflicting_findings",
    "present_analysis",
    "practical_action_plan",
    "astrologer_consultation_script",
}


async def _ensure_case_calculations(
    db: AsyncSession, case_id: uuid.UUID, actor: User, ip_address: str | None
) -> dict[str, Any]:
    existing = await get_case_astrology_results(db, case_id=case_id, actor=actor)
    if not existing.get("calculation_run_id"):
        existing = await generate_all_astrology_for_case(
            db, case_id=case_id, actor=actor, ip_address=ip_address
        )
    return existing


def _build_question_answer_record(
    *,
    question_text: str,
    language: str,
    customer_facts: list[Any],
    vedic_data: dict[str, Any],
    individual_results: list[dict[str, Any]],
    matched_rules: list[dict[str, Any]],
    timing_windows: list[dict[str, Any]],
    action_plan: list[dict[str, Any]],
    eligible_remedies: list[dict[str, Any]],
    sources: list[str],
    limitations: list[str],
) -> dict[str, Any]:
    lang = norm_lang(language)
    cls = classify_question(question_text)
    domains = cls.get("domains") or ["general_life_analysis"]
    dasha = vedic_data.get("vimshottari_dasha") or {}
    cur_maha = (dasha.get("current_mahadasha") or {}).get("lord", "Unknown")
    cur_antar = (dasha.get("current_antardasha") or {}).get("lord", "Unknown")
    lagna = vedic_data.get("lagna") or "Omitted"
    rashi = vedic_data.get("janam_rashi") or "Unknown"

    dom_windows = [w for w in timing_windows if w.get("domain") in domains] or timing_windows[:2]
    dom_rules = [r for r in matched_rules if r.get("category") in domains or r.get("system") == "vedic"][:6]

    if lang == "hi":
        interp = (
            f"प्रश्न ('{question_text}'): श्रेणी {', '.join(domains)} के अनुसार लग्न {lagna}, जन्म राशि {rashi} "
            f"एवं सक्रिय दशा ({cur_maha}/{cur_antar}) का विश्लेषण किया गया। "
            f"{len(dom_rules)} सत्यापित पारंपरिक नियमों तथा आगामी अंतरदशा अवधियों के अनुरूप चरणबद्ध प्रगति व व्यावहारिक योजना अनुशंसित है।"
        )
        script_txt = (
            f"ग्राहक के प्रश्न पर शांत शब्दों में समझाएं कि सक्रिय {cur_maha}/{cur_antar} दशा और कुंडली के संकेतों के साथ "
            f"नियमित प्रयास व अनुमोदित उपाय सहायक रहेंगे; कोई निश्चित तिथि या गारंटी न दें।"
        )
    else:
        interp = (
            f"For question ('{question_text}') in domain(s) {', '.join(domains)}, Lagna {lagna}, Rashi {rashi}, and "
            f"active {cur_maha}/{cur_antar} Dasha were evaluated against {len(dom_rules)} verified rules."
        )
        script_txt = (
            f"Explain calmly during consultation how {cur_maha}/{cur_antar} Dasha interacts with practical steps, avoiding guaranteed dates."
        )

    plan_steps = []
    for block in action_plan[:3]:
        for s in block.get("practical_steps", [])[:2]:
            plan_steps.append(f"[{block.get('horizon_label')}] {s}")

    return {
        "original_question": question_text,
        "question_category": domains[0],
        "reported_facts": customer_facts,
        "calculated_data": {
            "lagna": lagna,
            "janam_rashi": rashi,
            "janam_nakshatra": vedic_data.get("janam_nakshatra"),
            "current_mahadasha": cur_maha,
            "current_antardasha": cur_antar,
        },
        "individual_results": [
            {"system": r["system"], "status": r["status"], "interpretation": r.get("traditional_interpretation")}
            for r in individual_results
            if r.get("status") in ("completed", "partial")
        ],
        "matched_rules": dom_rules,
        "combined_interpretation": interp,
        "timing_windows": dom_windows,
        "practical_action_plan": plan_steps,
        "eligible_remedies": eligible_remedies[:4],
        "source_references": sources[:8],
        "limitations": limitations,
        "consultation_explanation": script_txt,
    }


async def generate_complete_life_analysis(
    db: AsyncSession,
    *,
    case_id: uuid.UUID,
    actor: User,
    language: str | None = None,
    question: str | None = None,
    analysis_mode: str = "all_applicable",
    ip_address: str | None = None,
    reference_utc: datetime | None = None,
    dasha_year_days: float = 365.25,
    method_inputs: OptionalMethodInputs | None = None,
) -> dict[str, Any]:
    """Execute full Sampoorna Jeevan Vishleshan workflow & persist normalized tables as DRAFT."""
    case = await ensure_case_access(db, case_id, actor)
    customer = await ensure_customer_access(db, case.customer_id, actor)
    eff_lang = norm_lang(language or case.consultation_language or customer.preferred_language)
    birth_input = customer_to_birth_input(customer).model_copy(update={
        "dasha_year_days": dasha_year_days,
        "include_outer_planets": bool(method_inputs and method_inputs.include_outer_planets),
    })
    now_utc = (reference_utc or datetime.now(UTC)).astimezone(UTC)

    # Latest birth profile version (explicit async query, never lazy-load!)
    latest_bp = (
        await db.execute(
            select(CustomerBirthProfile)
            .where(CustomerBirthProfile.customer_id == customer.id)
            .order_by(CustomerBirthProfile.version.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    bp_version = latest_bp.version if latest_bp else 1
    bp_id = latest_bp.id if latest_bp else None

    calc_res = await generate_all_astrology_for_case(
        db, case_id=case.id, actor=actor, ip_address=ip_address,
        reference_utc=now_utc, dasha_year_days=dasha_year_days, method_inputs=method_inputs,
    )
    calc_run_id = uuid.UUID(calc_res["calculation_run_id"]) if calc_res.get("calculation_run_id") else None
    raw_modules = calc_res.get("individual_module_results") or {}
    vedic_data = (raw_modules.get(AstrologySystem.VEDIC.value) or {}).get("data") or {}
    validation = validate_kundli(vedic_data)
    time_known = bool((vedic_data.get("chart") or {}).get("birth_time_known"))
    if not time_known:
        partial = build_birth_chart(birth_input)
        moon_signs = partial["moon_signs"]
        vedic_data = {
            **vedic_data,
            "janam_rashi": moon_signs[0] if len(moon_signs) == 1 else None,
            "moon_sign": moon_signs[0] if len(moon_signs) == 1 else None,
            "possible_moon_signs": moon_signs, "janam_nakshatra": None, "nakshatra_pada": None,
            "vimshottari_dasha": {}, "gochar": {},
        }
        raw_modules = {**raw_modules, "vedic": {**raw_modules.get("vedic", {}), "data": vedic_data}}

    problem_rows = (
        await db.execute(select(CustomerProblem).where(CustomerProblem.customer_id == customer.id))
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
    questions_list = [p["question"] for p in customer_problems if p.get("question")]
    if question and question not in questions_list:
        questions_list.insert(0, question)
    primary_question = questions_list[0] if questions_list else case.problem_summary or "Complete Life Analysis"

    # Documents & consents
    docs = (await db.execute(select(CustomerDocument).where(CustomerDocument.customer_id == customer.id))).scalars().all()
    has_img_consent = await has_active_consent(db, customer.id, ConsentType.IMAGE_PROCESSING)
    allow_external = not validation.errors and await has_active_consent(db, customer.id, ConsentType.DATA_PROCESSING)
    has_imgs = any(d.document_type.value in ("left_palm", "right_palm", "palm_closeup", "front_face") for d in docs)

    classification = classify_question(primary_question, existing_categories=[p["category"] for p in customer_problems])
    module_plan = select_applicable_modules(
        classification=classification,
        analysis_mode=analysis_mode,
        has_birth_time=bool(calc_res.get("birth_time_known", True)),
        has_palm_or_face_images=has_imgs,
        has_image_consent=has_img_consent,
    )

    matched_rules = await match_verified_rules(db, module_results=raw_modules, problem_categories=classification["domains"])
    rag_passages = await hybrid_knowledge_search(db, query=primary_question, system=None, limit=6) if allow_external else []
    eligible_remedies = await evaluate_eligible_remedies(
        db,
        module_results=raw_modules,
        problem_categories=classification["domains"] or ["general_life_analysis"],
        language=eff_lang,
        limit=8,
    )

    purchase_review = await build_remedy_purchase_review(db, vedic_data)
    for purchase_candidate in purchase_review["gemstone_review"]:
        entry = purchase_candidate.pop("catalogue_entry")
        purchase_candidate["source_entry_available"] = bool(entry)
    chart_data = vedic_data.get("chart") or {}
    planets_map = chart_data.get("planets") or {}
    dignities = vedic_data.get("planetary_dignities") or {}
    lordships: dict[str, list[int]] = {}
    for house in chart_data.get("houses") or []:
        lordships.setdefault(house["rashi_lord"], []).append(house["house_number"])
    planetary_positions = [
        {"planet": k, **(v if isinstance(v, dict) else {}), **(dignities.get(k) or {}),
         "house_lordships": lordships.get(k, [])}
        for k, v in planets_map.items()
    ]
    if not time_known:
        planetary_positions = [
            {"planet": name, "possible_signs": signs, "rashi_name": signs[0] if len(signs) == 1 else None}
            for name, signs in partial["planets"].items()
        ]
    bhavas = build_bhava_analysis(chart_data, dignities, eff_lang)
    aspects = compute_planetary_aspects(planets_map)
    yogas_list, doshas_list = enrich_yogas_and_doshas(vedic_data, lang=eff_lang)
    calc_settings = build_calculation_settings_summary(calc_res, vedic_data)

    # All 4 SVG chart formats for D1 + Divisional D2, D4, D7, D9, D10, D24
    d1_layouts = vedic_data.get("chart_layouts") or {}
    north_d1 = d1_layouts.get("north_indian_houses") or {}
    shoda = vedic_data.get("shodashavarga") or {}
    western_data = (raw_modules.get(AstrologySystem.WESTERN.value) or {}).get("data") or {}
    charts_bundle: dict[str, Any] = {
        "D1": {
            "north_indian_svg": d1_layouts.get("north_indian_svg"),
            "south_indian_svg": d1_layouts.get("south_indian_svg"),
            "east_indian_svg": build_east_indian_svg(
                {s: [] for s in range(12)} if not d1_layouts.get("north_indian_houses") else build_varga_houses({"ascendant_rashi_index": chart_data.get("ascendant_rashi_index"), "planets": planets_map})[1],
                chart_data.get("ascendant_rashi_index"),
                "D1 East",
            ),
            "western_circular_svg": build_western_circular_svg(western_data, "Western Tropical"),
            "north_indian_houses": north_d1,
        }
    }
    for vcode in (code for code in shoda if code != "D1"):
        if time_known and vcode in shoda:
            v_north, v_signs, v_asc = build_varga_houses(shoda[vcode])
            charts_bundle[vcode] = {
                "name": shoda[vcode].get("name"),
                "ascendant_rashi": shoda[vcode].get("ascendant_rashi"),
                "north_indian_houses": v_north,
                "north_indian_svg": build_north_indian_svg(v_north, f"{vcode} {shoda[vcode].get('name', '')}"),
                "south_indian_svg": build_south_indian_svg(v_signs, v_asc, f"{vcode} South"),
                "east_indian_svg": build_east_indian_svg(v_signs, v_asc, f"{vcode} East"),
            }

    if time_known:
        charts_bundle.update(vedic_data.get("chart_views") or {})

    # Build normalized 19 individual results
    individual_results: list[dict[str, Any]] = []
    missing_inputs_all: list[str] = []
    for system in AstrologySystem:
        plan_entry = module_plan.get(system, {"run": False, "reason_status": "not_applicable", "missing_inputs": []})
        stored = raw_modules.get(system.value)
        sys_rules = [r for r in matched_rules if r["system"] == system.value]
        if stored is not None:
            st = stored.get("status")
            lims = list(stored.get("warnings") or [])
            individual_results.append(
                {
                    "system": system.value,
                    "provider": calc_res.get("engine_name") or "local_astronomy",
                    "status": st,
                    "calculated_data": stored.get("data") or {},
                    "matched_rules": sys_rules,
                    "traditional_interpretation": (
                        f"{system.value.upper()} module status: {st}."
                    ),
                    "sources": stored.get("source_references") or [],
                    "limitations": lims,
                }
            )
            if stored.get("missing_inputs"):
                missing_inputs_all.extend(stored["missing_inputs"])
        else:
            st = plan_entry["reason_status"]
            miss = plan_entry.get("missing_inputs") or []
            if st == "applicable":
                miss = miss or {
                    AstrologySystem.MUHURAT: ["event_type", "date_range"],
                    AstrologySystem.KUNDLI_MILAN: ["partner_birth_details"],
                }.get(system, [])
                st = "needs_input" if miss else "unavailable"
            missing_inputs_all.extend(miss)
            individual_results.append(
                {
                    "system": system.value,
                    "provider": None,
                    "status": st,
                    "calculated_data": {},
                    "matched_rules": [],
                    "traditional_interpretation": plan_entry.get("note", f"{system.value} is {st}."),
                    "sources": [],
                    "limitations": [plan_entry.get("note", f"{system.value} unavailable.")],
                }
            )

    # Run all dedicated engines
    past_analysis = run_past_period_engine(
        vedic_data=vedic_data,
        customer_problems=customer_problems,
        customer_notes=customer.customer_notes,
        reference_utc=now_utc,
        language=eff_lang,
    )
    present_analysis = run_present_period_engine(
        vedic_data=vedic_data,
        customer_problems=customer_problems,
        yogas=yogas_list,
        doshas=doshas_list,
        language=eff_lang,
    )
    future_res = run_future_period_engine(
        birth_input=birth_input, reference_utc=now_utc, language=eff_lang,
        natal_chart=AstronomyChartResult.model_validate(vedic_data["chart"]),
    ) if time_known else {"future_analysis": {}, "all_windows": []}
    for window in future_res["all_windows"]:
        window["calculation_run_id"] = str(calc_run_id) if calc_run_id else None
    timing_windows = build_traditional_timing_windows(vedic_data=vedic_data, language=eff_lang, reference_utc=now_utc)
    problem_analyses = analyze_customer_problems(
        customer_problems=customer_problems,
        raw_modules=raw_modules,
        timing_windows=timing_windows,
        language=eff_lang,
    )
    success_res = build_success_guidance(
        vedic_data=vedic_data,
        problem_categories=[p["category"] for p in customer_problems] or classification["domains"],
        language=eff_lang,
    )
    if customer.occupation and any(p["category"] in {"career", "business", "education"} for p in customer_problems):
        step = (
            f"अपने मौजूदा काम ({customer.occupation}) के लिए एक कौशल चुनें और इस महीने उसका मापने योग्य अभ्यास तय करें।"
            if eff_lang == "hi" else
            f"Choose one skill for your current work ({customer.occupation}) and set a measurable practice goal for the next month."
        )
        success_res["practical_action_plan"][1]["practical_steps"].insert(0, step)
    general_life, life_areas = build_general_and_life_area_analysis(
        raw_modules=raw_modules,
        bhavas=bhavas,
        dignities=dignities,
        yogas=yogas_list,
        doshas=doshas_list,
        customer_problems=customer_problems,
        language=eff_lang,
        calculation_run_id=str(calc_run_id) if calc_run_id else None,
        approved_rules=[rule for rule in matched_rules if rule.get("verification_status") == "approved"],
    )
    ai_synth, ai_meta = await generate_life_ai_synthesis(
        language=eff_lang,
        vedic_data=vedic_data,
        customer_problems=customer_problems,
        matched_rules=[rule for rule in matched_rules if rule.get("verification_status") == "approved"],
        yogas=yogas_list,
        doshas=doshas_list,
        individual_results=individual_results,
        rag_passages=rag_passages,
        eligible_remedies=eligible_remedies,
        allow_external=allow_external,
    )

    all_sources = sorted(
        {
            *(s for ir in individual_results for s in (ir.get("sources") or [])),
            *(r.get("source") for r in matched_rules if r.get("source")),
            *(y.get("source_reference") for y in yogas_list if y.get("source_reference")),
            *(rem.get("source_reference") for rem in eligible_remedies if rem.get("source_reference")),
            "Brihat Parashara Hora Shastra",
            "Phaladeepika",
        }
    )
    limitations_list = list(calc_settings.get("limitations") or [])
    if not has_imgs:
        limitations_list.append("Palmistry/Samudrik images not uploaded; Hastrekha section omitted unless consented photographs are provided.")
    limitations_list.append("Nadi Astrology requires licensed palm-leaf manuscripts and remains marked UNAVAILABLE.")
    if ai_meta.get("status") != "completed":
        limitations_list.append("OpenAI LLM unavailable/quota-exceeded; deterministic rule-grounded synthesis used cleanly.")

    question_answers = [
        _build_question_answer_record(
            question_text=q_txt,
            language=eff_lang,
            customer_facts=customer_problems,
            vedic_data=vedic_data,
            individual_results=individual_results,
            matched_rules=matched_rules,
            timing_windows=timing_windows,
            action_plan=success_res["practical_action_plan"],
            eligible_remedies=eligible_remedies,
            sources=all_sources,
            limitations=limitations_list,
        )
        for q_txt in questions_list
    ]

    dasha_data = vedic_data.get("vimshottari_dasha") or {}
    customer_facts_list = [
        {"type": "occupation", "value": customer.occupation},
        {"type": "education", "value": customer.education},
        {"type": "marital_status", "value": customer.marital_status},
        {"type": "current_location", "value": customer.current_location},
        {"type": "problems", "value": customer_problems},
    ]

    # Create paired CombinedAnalysis (keeps /approve and existing PDF routes seamlessly compatible)
    max_comb_ver = (
        await db.execute(select(func.coalesce(func.max(CombinedAnalysis.analysis_version), 0)).where(CombinedAnalysis.case_id == case.id))
    ).scalar_one()
    combined_id = uuid.uuid4()
    life_run_id = uuid.uuid4()
    max_life_ver = (
        await db.execute(select(func.coalesce(func.max(LifeAnalysisRun.version), 0)).where(LifeAnalysisRun.case_id == case.id))
    ).scalar_one()
    next_life_ver = int(max_life_ver) + 1

    # Section 15 standard JSON response payload + rich embedded calculation bundles
    payload: dict[str, Any] = {
        "analysis_id": str(life_run_id),
        "combined_analysis_id": str(combined_id),
        "case_id": str(case.id),
        "customer_id": str(customer.id),
        "reference_datetime": now_utc.isoformat(),
        "calculation_run_id": str(calc_run_id) if calc_run_id else None,
        "validation": validation.model_dump(),
        "version": next_life_ver,
        "status": ReviewStatus.DRAFT.value,
        "analysis_language": eff_lang,
        "language": eff_lang,
        "question": primary_question,
        "customer_reported_facts": customer_facts_list,
        "customer_reported_problems": customer_problems,
        "customer_questions": questions_list,
        "birth_chart": {
            "lagna": vedic_data.get("lagna"),
            "janam_rashi": vedic_data.get("janam_rashi"),
            "moon_sign": vedic_data.get("moon_sign"),
            "sun_sign": vedic_data.get("sun_sign"),
            "janam_nakshatra": vedic_data.get("janam_nakshatra"),
            "nakshatra_pada": vedic_data.get("nakshatra_pada"),
            "birth_time_known": chart_data.get("birth_time_known"),
            "chart_layouts": d1_layouts,
            "charts_svg": charts_bundle,
            "birth_panchang": vedic_data.get("birth_panchang"),
        },
        "kundli": {
            "lagna": vedic_data.get("lagna"),
            "janam_rashi": vedic_data.get("janam_rashi"),
            "moon_sign": vedic_data.get("moon_sign"),
            "sun_sign": vedic_data.get("sun_sign"),
            "janam_nakshatra": vedic_data.get("janam_nakshatra"),
            "nakshatra_pada": vedic_data.get("nakshatra_pada"),
            "birth_time_known": chart_data.get("birth_time_known"),
            "chart_layouts": d1_layouts,
            "charts_svg": charts_bundle,
            "shodashavarga": shoda,
            "bhavas": bhavas,
            "planetary_aspects": aspects,
            "shadbala": vedic_data.get("shadbala"),
            "bhava_bala": vedic_data.get("bhava_bala"),
            "avakhada": vedic_data.get("avakhada"),
            "planetary_degrees": vedic_data.get("planetary_degrees"),
            "yogini_dasha": vedic_data.get("yogini_dasha"),
            "ashtakavarga": vedic_data.get("ashtakavarga"),
            "birth_panchang": vedic_data.get("birth_panchang"),
        },
        "calculation_settings": calc_settings,
        "planetary_positions": planetary_positions,
        "current_dasha": {
            "current_mahadasha": dasha_data.get("current_mahadasha"),
            "current_antardasha": dasha_data.get("current_antardasha"),
            "current_pratyantardasha": dasha_data.get("current_pratyantardasha"),
            "mahadashas": dasha_data.get("mahadashas") or [],
        },
        "current_mahadasha": dasha_data.get("current_mahadasha"),
        "current_antardasha": dasha_data.get("current_antardasha"),
        "current_transits": present_analysis["current_transits"],
        "general_life_analysis": {
            **general_life,
            "general_themes_ai": ai_synth.general_themes,
            "strengths_ai": ai_synth.strengths_and_opportunities,
            "challenges_ai": ai_synth.recurring_challenges,
        },
        "combined_summary": ai_synth.executive_summary,
        "past_analysis": past_analysis,
        "past_period_analysis": [p["traditional_interpretation"] for p in past_analysis[:4]],
        "present_analysis": present_analysis,
        "present_period_analysis": present_analysis["traditional_themes"],
        "future_analysis": future_res["future_analysis"],
        "future_traditional_themes": [
            f"{w['horizon_label']}: {'; '.join(w['traditional_opportunities'])}"
            for w in future_res["all_windows"][:5]
        ],
        "life_area_analysis": life_areas,
        "traditional_phaladesh": build_natal_phaladesh(
            vedic_data, bhavas, aspects, str(calc_run_id) if calc_run_id else None,
            [rule for rule in matched_rules if rule.get("verification_status") == "approved"],
        ),
        "problem_analyses": problem_analyses,
        "individual_astrology_results": individual_results,
        "individual_results": individual_results,
        "numerology": (raw_modules.get(AstrologySystem.NUMEROLOGY.value) or {}).get("data") or {},
        "detected_yogas": yogas_list,
        "detected_doshas": doshas_list,
        "common_findings": ai_synth.common_findings,
        "conflicting_findings": ai_synth.conflicting_findings,
        "traditional_timing_windows": timing_windows,
        "success_guidance": success_res["success_guidance"],
        "practical_action_plan": success_res["practical_action_plan"],
        "practical_next_steps": [s for b in success_res["practical_action_plan"][:2] for s in b["practical_steps"]],
        "question_answers": question_answers,
        "remedies": eligible_remedies,
        "remedy_purchase_review": purchase_review,
        "astrologer_consultation_script": ai_synth.spiritual_and_personal_note,
        "missing_inputs": sorted(set(missing_inputs_all)),
        "sources": all_sources,
        "limitations": limitations_list,
        "ai_metadata": ai_meta,
        "review_status": "pending",
        "approved_by": None,
        "report_url": None,
    }
    payload.update(build_personalized_sections(
        customer=customer, payload=payload, vedic=vedic_data, validation=validation,
        knowledge=[rule for rule in matched_rules if rule.get("verification_status") == "approved"],
    ).model_dump(mode="json"))

    combined_row = CombinedAnalysis(
        id=combined_id,
        case_id=case.id,
        customer_id=customer.id,
        calculation_run_id=calc_run_id,
        analysis_version=int(max_comb_ver) + 1,
        question=primary_question,
        language=eff_lang,
        analysis_mode=analysis_mode,
        response_payload=payload,
        review_status=ReviewStatus.DRAFT,
        created_by=actor.id,
    )
    db.add(combined_row)
    await db.flush()

    life_run = LifeAnalysisRun(
        id=life_run_id,
        case_id=case.id,
        customer_id=customer.id,
        birth_profile_id=bp_id,
        birth_profile_version=bp_version,
        calculation_run_id=calc_run_id,
        combined_analysis_id=combined_id,
        version=next_life_ver,
        language=eff_lang,
        astrology_module="sampoorna_jeevan_vishleshan",
        rule_version="v2.0",
        knowledge_source=", ".join(all_sources[:3]),
        response_payload=payload,
        review_status=ReviewStatus.DRAFT,
        created_by=actor.id,
    )
    db.add(life_run)
    await db.flush()

    # Persist relational child rows for normalized SQL querying & versioning
    for p_item in past_analysis:
        db.add(
            PastPeriodAnalysis(
                life_analysis_run_id=life_run.id,
                customer_id=customer.id,
                case_id=case.id,
                birth_profile_version=bp_version,
                calculation_run_id=calc_run_id,
                astrology_module="past_engine",
                period_type=p_item["period_type"],
                lord_or_cycle=p_item["lord_or_cycle"],
                start_date=p_item.get("start_date"),
                end_date=p_item.get("end_date"),
                traditional_interpretation=p_item["traditional_interpretation"],
                customer_reported_event=p_item.get("customer_reported_event"),
                comparison_notes=p_item.get("comparison_notes"),
                review_status=ReviewStatus.DRAFT,
            )
        )

    db.add(
        PresentPeriodAnalysis(
            life_analysis_run_id=life_run.id,
            customer_id=customer.id,
            case_id=case.id,
            birth_profile_version=bp_version,
            calculation_run_id=calc_run_id,
            astrology_module="present_engine",
            active_mahadasha=(dasha_data.get("current_mahadasha") or {}).get("lord"),
            active_antardasha=(dasha_data.get("current_antardasha") or {}).get("lord"),
            active_pratyantardasha=(dasha_data.get("current_pratyantardasha") or {}).get("lord"),
            current_transits=present_analysis["current_transits"],
            reported_difficulties=customer_problems,
            life_area_themes=present_analysis["life_area_themes"],
            practical_priorities=present_analysis["practical_priorities"],
            summary=present_analysis["summary"],
            review_status=ReviewStatus.DRAFT,
        )
    )

    for f_item in future_res["all_windows"]:
        db.add(
            FuturePeriodAnalysis(
                life_analysis_run_id=life_run.id,
                customer_id=customer.id,
                case_id=case.id,
                birth_profile_version=bp_version,
                calculation_run_id=calc_run_id,
                astrology_module="future_engine",
                horizon_key=f_item["horizon_key"],
                start_date=f_item["start_date"],
                end_date=f_item["end_date"],
                applicable_dasha=f_item["applicable_dasha"],
                applicable_transits=f_item["applicable_transits"],
                matched_rules=f_item["matched_rules"],
                traditional_opportunities=f_item["traditional_opportunities"],
                traditional_challenges=f_item["traditional_challenges"],
                practical_guidance=f_item["practical_guidance"],
                limitations=f_item["limitations"],
                review_status=ReviewStatus.DRAFT,
            )
        )

    for area_key, area_val in life_areas.items():
        db.add(
            LifeAreaAnalysis(
                life_analysis_run_id=life_run.id,
                customer_id=customer.id,
                case_id=case.id,
                birth_profile_version=bp_version,
                calculation_run_id=calc_run_id,
                astrology_module="combined_engine",
                area_key=area_key,
                relevant_houses=area_val["relevant_houses"],
                relevant_planets=area_val["relevant_planets"],
                divisional_factors=area_val["divisional_factors"],
                traditional_themes=area_val["traditional_themes"],
                opportunities=area_val["opportunities"],
                challenges=area_val["challenges"],
                practical_guidance=area_val["practical_guidance"],
                summary=area_val["summary"],
                review_status=ReviewStatus.DRAFT,
            )
        )

    for pa in problem_analyses:
        db.add(
            CustomerProblemAnalysis(
                life_analysis_run_id=life_run.id,
                problem_id=uuid.UUID(pa["problem_id"]) if pa.get("problem_id") else None,
                customer_id=customer.id,
                case_id=case.id,
                birth_profile_version=bp_version,
                calculation_run_id=calc_run_id,
                astrology_module="problem_engine",
                problem_category=pa["problem_category"],
                problem_title=pa["problem_title"],
                reported_facts=pa["reported_facts"],
                analyzed_factors=pa["analyzed_factors"],
                traditional_interpretation=pa["traditional_interpretation"],
                opportunity_windows=pa["opportunity_windows"],
                practical_guidance=pa["practical_guidance"],
                medical_disclaimer=pa.get("medical_disclaimer"),
                review_status=ReviewStatus.DRAFT,
            )
        )

    for sg in success_res["success_guidance"]:
        db.add(
            SuccessGuidance(
                life_analysis_run_id=life_run.id,
                customer_id=customer.id,
                case_id=case.id,
                birth_profile_version=bp_version,
                calculation_run_id=calc_run_id,
                astrology_module="success_engine",
                category=sg["category"],
                horizon="90_days",
                practical_actions=sg["practical_actions"],
                traditional_practices=sg["traditional_practices"],
                challenges_to_consider=sg["challenges_to_consider"],
                priority_level=sg["priority_level"],
                review_status=ReviewStatus.DRAFT,
            )
        )

    for tw in timing_windows:
        db.add(
            TraditionalTimingWindow(
                life_analysis_run_id=life_run.id,
                customer_id=customer.id,
                case_id=case.id,
                birth_profile_version=bp_version,
                calculation_run_id=calc_run_id,
                astrology_module="timeline_engine",
                domain=tw["domain"],
                window_label=tw["window_label"],
                start_date=tw["start_date"],
                end_date=tw["end_date"],
                dasha_combination=tw["dasha_combination"],
                transit_support=tw["transit_support"],
                traditional_theme=tw["traditional_theme"],
                limitations=tw["limitations"],
                review_status=ReviewStatus.DRAFT,
            )
        )

    for qa in question_answers:
        db.add(
            CustomerQuestionAnswer(
                life_analysis_run_id=life_run.id,
                customer_id=customer.id,
                case_id=case.id,
                birth_profile_version=bp_version,
                calculation_run_id=calc_run_id,
                astrology_module="question_engine",
                question_text=qa["original_question"],
                question_category=qa["question_category"],
                language=eff_lang,
                reported_facts=qa["reported_facts"],
                calculated_data=qa["calculated_data"],
                individual_results=qa["individual_results"],
                matched_rules=qa["matched_rules"],
                combined_interpretation=qa["combined_interpretation"],
                timing_windows=qa["timing_windows"],
                practical_action_plan=qa["practical_action_plan"],
                eligible_remedies=qa["eligible_remedies"],
                sources=qa["source_references"],
                limitations=qa["limitations"],
                consultation_explanation=qa["consultation_explanation"],
                review_status=ReviewStatus.DRAFT,
            )
        )

    for src in all_sources:
        db.add(
            AnalysisSource(
                life_analysis_run_id=life_run.id,
                customer_id=customer.id,
                case_id=case.id,
                birth_profile_version=bp_version,
                calculation_run_id=calc_run_id,
                astrology_module="multi_system",
                knowledge_source=src,
                source_type="classical_or_verified_rule",
                review_status=ReviewStatus.DRAFT,
            )
        )

    if case.case_status in (CaseStatus.ASSIGNED, CaseStatus.ANALYSIS_IN_PROGRESS, CaseStatus.ANALYSIS_COMPLETED):
        prev = case.case_status
        case.case_status = CaseStatus.REVIEW_PENDING
        case.analysis_completed_at = case.analysis_completed_at or now_utc
        db.add(
            CaseStatusHistory(
                case_id=case.id,
                from_status=prev,
                to_status=CaseStatus.REVIEW_PENDING,
                changed_by=actor.id,
                reason="Complete Life Analysis draft generated; awaiting Astrologer review",
            )
        )

    await record_audit_log(
        db,
        actor_user_id=actor.id,
        action="life_analysis.generated",
        resource_type="life_analysis_run",
        resource_id=life_run.id,
        ip_address=ip_address,
        details={"case_id": str(case.id), "version": next_life_ver, "language": eff_lang},
    )
    await db.commit()
    return payload


async def _get_latest_life_run(db: AsyncSession, case_id: uuid.UUID, actor: User, run_id: uuid.UUID | None = None) -> LifeAnalysisRun:
    await ensure_case_access(db, case_id, actor)
    stmt = select(LifeAnalysisRun).where(LifeAnalysisRun.case_id == case_id)
    if run_id is not None:
        stmt = stmt.where(LifeAnalysisRun.id == run_id)
    else:
        stmt = stmt.order_by(LifeAnalysisRun.version.desc()).limit(1)
    row = (await db.execute(stmt)).scalar_one_or_none()
    if row is None:
        raise NotFoundError(
            detail="No Complete Life Analysis found for this case",
            error_code="LIFE_ANALYSIS_NOT_FOUND",
        )
    return row


async def get_latest_life_analysis(db: AsyncSession, *, case_id: uuid.UUID, actor: User) -> dict[str, Any]:
    row = await _get_latest_life_run(db, case_id, actor)
    return row.response_payload


async def get_life_analysis_past(db: AsyncSession, *, case_id: uuid.UUID, actor: User) -> dict[str, Any]:
    row = await _get_latest_life_run(db, case_id, actor)
    return {
        "analysis_id": str(row.id),
        "case_id": str(case_id),
        "review_status": row.review_status.value,
        "past_analysis": row.response_payload.get("past_analysis") or [],
    }


async def get_life_analysis_present(db: AsyncSession, *, case_id: uuid.UUID, actor: User) -> dict[str, Any]:
    row = await _get_latest_life_run(db, case_id, actor)
    return {
        "analysis_id": str(row.id),
        "case_id": str(case_id),
        "review_status": row.review_status.value,
        "present_analysis": row.response_payload.get("present_analysis") or {},
    }


async def get_life_analysis_future(db: AsyncSession, *, case_id: uuid.UUID, actor: User) -> dict[str, Any]:
    row = await _get_latest_life_run(db, case_id, actor)
    return {
        "analysis_id": str(row.id),
        "case_id": str(case_id),
        "review_status": row.review_status.value,
        "future_analysis": row.response_payload.get("future_analysis") or {},
    }


async def get_life_analysis_timeline(db: AsyncSession, *, case_id: uuid.UUID, actor: User) -> dict[str, Any]:
    row = await _get_latest_life_run(db, case_id, actor)
    p = row.response_payload
    return {
        "analysis_id": str(row.id),
        "case_id": str(case_id),
        "review_status": row.review_status.value,
        "current_dasha": p.get("current_dasha") or {},
        "traditional_timing_windows": p.get("traditional_timing_windows") or [],
        "past_analysis": p.get("past_analysis") or [],
        "future_analysis": p.get("future_analysis") or {},
    }


async def get_life_analysis_history(db: AsyncSession, *, case_id: uuid.UUID, actor: User) -> dict[str, Any]:
    await ensure_case_access(db, case_id, actor)
    rows = (
        await db.execute(
            select(LifeAnalysisRun)
            .where(LifeAnalysisRun.case_id == case_id)
            .order_by(LifeAnalysisRun.version.desc())
        )
    ).scalars().all()
    return {
        "case_id": str(case_id),
        "count": len(rows),
        "versions": [
            {
                "analysis_id": str(r.id),
                "version": r.version,
                "language": r.language,
                "review_status": r.review_status.value,
                "approved_by": str(r.approved_by) if r.approved_by else None,
                "approved_at": r.approved_at.isoformat() if r.approved_at else None,
                "created_at": r.created_at.isoformat(),
            }
            for r in rows
        ],
    }


async def analyze_case_problems_standalone(
    db: AsyncSession, *, case_id: uuid.UUID, actor: User, language: str | None = None, ip_address: str | None = None
) -> dict[str, Any]:
    case = await ensure_case_access(db, case_id, actor)
    customer = await ensure_customer_access(db, case.customer_id, actor)
    eff_lang = norm_lang(language or case.consultation_language or customer.preferred_language)
    calc_res = await _ensure_case_calculations(db, case.id, actor, ip_address)
    raw_modules = calc_res.get("individual_module_results") or {}
    vedic_data = (raw_modules.get(AstrologySystem.VEDIC.value) or {}).get("data") or {}
    problems = (
        await db.execute(select(CustomerProblem).where(CustomerProblem.customer_id == customer.id))
    ).scalars().all()
    prob_list = [
        {
            "id": str(p.id),
            "category": p.category.value,
            "title": p.problem_title,
            "description": p.detailed_description,
            "question": p.customer_question,
            "start_date": p.problem_start_date.isoformat() if p.problem_start_date else None,
        }
        for p in problems
    ]
    timing_windows = build_traditional_timing_windows(vedic_data=vedic_data, language=eff_lang)
    analyzed = analyze_customer_problems(
        customer_problems=prob_list,
        raw_modules=raw_modules,
        timing_windows=timing_windows,
        language=eff_lang,
    )
    calc_run_id = uuid.UUID(calc_res["calculation_run_id"]) if calc_res.get("calculation_run_id") else None
    for pa in analyzed:
        db.add(
            CustomerProblemAnalysis(
                problem_id=uuid.UUID(pa["problem_id"]) if pa.get("problem_id") else None,
                customer_id=customer.id,
                case_id=case.id,
                calculation_run_id=calc_run_id,
                astrology_module="problem_engine",
                problem_category=pa["problem_category"],
                problem_title=pa["problem_title"],
                reported_facts=pa["reported_facts"],
                analyzed_factors=pa["analyzed_factors"],
                traditional_interpretation=pa["traditional_interpretation"],
                opportunity_windows=pa["opportunity_windows"],
                practical_guidance=pa["practical_guidance"],
                medical_disclaimer=pa.get("medical_disclaimer"),
                review_status=ReviewStatus.DRAFT,
            )
        )
    await db.commit()
    return {"case_id": str(case.id), "language": eff_lang, "problem_analyses": analyzed}


async def get_case_problems_analysis_svc(db: AsyncSession, *, case_id: uuid.UUID, actor: User) -> dict[str, Any]:
    await ensure_case_access(db, case_id, actor)
    rows = (
        await db.execute(
            select(CustomerProblemAnalysis)
            .where(CustomerProblemAnalysis.case_id == case_id)
            .order_by(CustomerProblemAnalysis.created_at.desc())
        )
    ).scalars().all()
    return {
        "case_id": str(case_id),
        "count": len(rows),
        "problem_analyses": [
            {
                "id": str(r.id),
                "problem_category": r.problem_category,
                "problem_title": r.problem_title,
                "reported_facts": r.reported_facts,
                "analyzed_factors": r.analyzed_factors,
                "traditional_interpretation": r.traditional_interpretation,
                "opportunity_windows": r.opportunity_windows,
                "practical_guidance": r.practical_guidance,
                "medical_disclaimer": r.medical_disclaimer,
                "review_status": r.review_status.value,
            }
            for r in rows
        ],
    }


async def analyze_case_questions_svc(
    db: AsyncSession,
    *,
    case_id: uuid.UUID,
    actor: User,
    questions: list[str],
    language: str | None = None,
    analysis_mode: str = "all_applicable",
    ip_address: str | None = None,
) -> dict[str, Any]:
    case = await ensure_case_access(db, case_id, actor)
    customer = await ensure_customer_access(db, case.customer_id, actor)
    eff_lang = norm_lang(language or case.consultation_language or customer.preferred_language)
    calc_res = await _ensure_case_calculations(db, case.id, actor, ip_address)
    raw_modules = calc_res.get("individual_module_results") or {}
    vedic_data = (raw_modules.get(AstrologySystem.VEDIC.value) or {}).get("data") or {}
    calc_run_id = uuid.UUID(calc_res["calculation_run_id"]) if calc_res.get("calculation_run_id") else None

    problem_rows = (
        await db.execute(select(CustomerProblem).where(CustomerProblem.customer_id == customer.id))
    ).scalars().all()
    customer_facts = [{"category": p.category.value, "title": p.problem_title, "question": p.customer_question} for p in problem_rows]

    individual_results = [
        {
            "system": s_key,
            "status": (val or {}).get("status", "unavailable"),
            "traditional_interpretation": f"{s_key.upper()} calculation ready.",
        }
        for s_key, val in raw_modules.items()
    ]
    timing_windows = build_traditional_timing_windows(vedic_data=vedic_data, language=eff_lang)
    success_res = build_success_guidance(
        vedic_data=vedic_data,
        problem_categories=[p["category"] for p in customer_facts],
        language=eff_lang,
    )

    out_answers: list[dict[str, Any]] = []
    for q_txt in questions:
        cls = classify_question(q_txt, existing_categories=[p["category"] for p in customer_facts])
        matched_rules = await match_verified_rules(db, module_results=raw_modules, problem_categories=cls["domains"])
        rems = await evaluate_eligible_remedies(
            db, module_results=raw_modules, problem_categories=cls["domains"], language=eff_lang, limit=4
        )
        ans = _build_question_answer_record(
            question_text=q_txt,
            language=eff_lang,
            customer_facts=customer_facts,
            vedic_data=vedic_data,
            individual_results=individual_results,
            matched_rules=matched_rules,
            timing_windows=timing_windows,
            action_plan=success_res["practical_action_plan"],
            eligible_remedies=rems,
            sources=["Brihat Parashara Hora Shastra", "Phaladeepika"],
            limitations=build_calculation_settings_summary(calc_res, vedic_data).get("limitations") or [],
        )
        db.add(
            CustomerQuestionAnswer(
                customer_id=customer.id,
                case_id=case.id,
                calculation_run_id=calc_run_id,
                astrology_module="question_engine",
                question_text=ans["original_question"],
                question_category=ans["question_category"],
                language=eff_lang,
                reported_facts=ans["reported_facts"],
                calculated_data=ans["calculated_data"],
                individual_results=ans["individual_results"],
                matched_rules=ans["matched_rules"],
                combined_interpretation=ans["combined_interpretation"],
                timing_windows=ans["timing_windows"],
                practical_action_plan=ans["practical_action_plan"],
                eligible_remedies=ans["eligible_remedies"],
                sources=ans["source_references"],
                limitations=ans["limitations"],
                consultation_explanation=ans["consultation_explanation"],
                review_status=ReviewStatus.DRAFT,
            )
        )
        out_answers.append(ans)
    await db.commit()
    return {"case_id": str(case.id), "language": eff_lang, "question_answers": out_answers}


async def get_case_questions_results_svc(db: AsyncSession, *, case_id: uuid.UUID, actor: User) -> dict[str, Any]:
    await ensure_case_access(db, case_id, actor)
    rows = (
        await db.execute(
            select(CustomerQuestionAnswer)
            .where(CustomerQuestionAnswer.case_id == case_id)
            .order_by(CustomerQuestionAnswer.created_at.desc())
        )
    ).scalars().all()
    return {
        "case_id": str(case_id),
        "count": len(rows),
        "question_answers": [
            {
                "id": str(r.id),
                "original_question": r.question_text,
                "question_category": r.question_category,
                "language": r.language,
                "reported_facts": r.reported_facts,
                "calculated_data": r.calculated_data,
                "individual_results": r.individual_results,
                "matched_rules": r.matched_rules,
                "combined_interpretation": r.combined_interpretation,
                "timing_windows": r.timing_windows,
                "practical_action_plan": r.practical_action_plan,
                "eligible_remedies": r.eligible_remedies,
                "source_references": r.sources,
                "limitations": r.limitations,
                "consultation_explanation": r.consultation_explanation,
                "review_status": r.review_status.value,
            }
            for r in rows
        ],
    }


async def get_case_success_guidance_svc(db: AsyncSession, *, case_id: uuid.UUID, actor: User) -> dict[str, Any]:
    case = await ensure_case_access(db, case_id, actor)
    customer = await ensure_customer_access(db, case.customer_id, actor)
    latest_run = (
        await db.execute(
            select(LifeAnalysisRun)
            .where(LifeAnalysisRun.case_id == case.id)
            .order_by(LifeAnalysisRun.version.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    if latest_run is not None:
        return {
            "case_id": str(case.id),
            "analysis_id": str(latest_run.id),
            "success_guidance": latest_run.response_payload.get("success_guidance") or [],
            "practical_action_plan": latest_run.response_payload.get("practical_action_plan") or [],
        }

    eff_lang = norm_lang(case.consultation_language or customer.preferred_language)
    calc_res = await _ensure_case_calculations(db, case.id, actor, None)
    vedic_data = ((calc_res.get("individual_module_results") or {}).get(AstrologySystem.VEDIC.value) or {}).get("data") or {}
    problems = (await db.execute(select(CustomerProblem).where(CustomerProblem.customer_id == customer.id))).scalars().all()
    sg = build_success_guidance(
        vedic_data=vedic_data,
        problem_categories=[p.category.value for p in problems] or ["general_life_analysis"],
        language=eff_lang,
    )
    return {"case_id": str(case.id), "analysis_id": None, **sg}


async def verify_life_run_calculation(db: AsyncSession, *, run: LifeAnalysisRun, actor: User) -> KundliValidation:
    from app.modules.vedic.models import CalculationRun

    if run.is_invalidated:
        raise ValidationError(
            detail=run.invalidated_reason or "Birth details changed after this analysis was generated. Recalculate before approval.",
            error_code="STALE_KUNDLI",
        )
    if run.calculation_run_id is None:
        raise ValidationError(detail="Generate a versioned Kundli before approval", error_code="KUNDLI_RUN_REQUIRED")
    calc_run_row = await db.get(CalculationRun, run.calculation_run_id)
    if calc_run_row is not None and calc_run_row.is_invalidated:
        raise ValidationError(
            detail=calc_run_row.invalidated_reason or "The underlying Kundli calculation is stale after a birth-profile update.",
            error_code="STALE_KUNDLI",
        )
    calculation = await get_case_astrology_results(
        db, case_id=run.case_id, actor=actor, calculation_run_id=run.calculation_run_id,
    )
    customer = await ensure_customer_access(db, run.customer_id, actor)
    year_days = (calculation.get("calculation_settings") or {}).get("dasha_year_days", 365.2425)
    vedic = (calculation.get("individual_module_results", {}).get("vedic") or {}).get("data") or {}
    stored_planets = (vedic.get("chart") or {}).get("planets") or {}
    current_birth = customer_to_birth_input(customer).model_copy(update={
        "dasha_year_days": year_days, "include_outer_planets": "Uranus" in stored_planets,
    })
    original = current_birth.model_dump(mode="json")
    legacy = {key: value for key, value in original.items() if key != "dasha_year_days"}
    if calculation.get("input_hash") not in (_hash_input(original), _hash_input(legacy)):
        raise ValidationError(detail="The birth profile changed. Generate and review a fresh analysis", error_code="STALE_KUNDLI")
    verdict = require_valid_kundli(vedic)
    stored = AstronomyChartResult.model_validate(vedic["chart"])
    fresh = astronomy_engine.calculate_chart(current_birth)
    same_engine = (stored.engine_name, stored.engine_version) == (fresh.engine_name, fresh.engine_version)
    tolerance = 1e-7 if same_engine else 0.002
    errors = []
    if stored.utc_datetime != fresh.utc_datetime or stored.birth_time_known != fresh.birth_time_known:
        errors.append("The stored birth instant differs from the current timezone calculation.")
    if stored.ascendant_longitude is not None and fresh.ascendant_longitude is not None:
        if abs(angular_diff(stored.ascendant_longitude, fresh.ascendant_longitude)) > tolerance:
            errors.append("The stored Lagna differs from the recalculated birth profile.")
    for name, planet in stored.planets.items():
        recalculated = fresh.planets.get(name)
        if not recalculated or abs(angular_diff(planet.longitude, recalculated.longitude)) > tolerance:
            errors.append(f"The stored longitude for {name} differs from the recalculated birth profile.")
    if errors:
        raise ValidationError(
            detail="Regenerate the Kundli from the current birth profile before approving or publishing the report",
            error_code="KUNDLI_VALIDATION_FAILED", details={**verdict.model_dump(), "status": "invalid", "errors": errors},
        )
    return verdict


async def review_life_analysis_svc(
    db: AsyncSession,
    *,
    case_id: uuid.UUID,
    actor: User,
    decision: ReviewStatus,
    life_analysis_run_id: uuid.UUID | None = None,
    manual_corrections: dict[str, Any] | None = None,
    confirmed_past_events: list[ConfirmedPastEvent] | None = None,
    review_notes: str | None = None,
    ip_address: str | None = None,
) -> dict[str, Any]:
    """Review and apply human-editable prose adjustments without mutating calculated astronomy data."""
    run = await _get_latest_life_run(db, case_id, actor, life_analysis_run_id)
    if decision == ReviewStatus.APPROVED:
        validation = await verify_life_run_calculation(db, run=run, actor=actor)
    if manual_corrections:
        disallowed = set(manual_corrections.keys()) - _ALLOWED_LIFE_CORRECTIONS
        if disallowed:
            raise ValidationError(
                detail=f"Cannot modify immutable calculated fields: {sorted(disallowed)}",
                error_code="IMMUTABLE_CALCULATION_FIELDS",
            )

    updated = dict(run.response_payload)
    if confirmed_past_events is not None:
        customer = await ensure_customer_access(db, run.customer_id, actor)
        if any(
            event.occurred_on > datetime.now(UTC).date()
            or (customer.date_of_birth is not None and event.occurred_on < customer.date_of_birth)
            or not event.description.strip()
            for event in confirmed_past_events
        ):
            raise ValidationError(detail="Confirmed events require a description and a date within the customer's lifetime")
        updated["confirmed_past_events"] = [
            {**event.model_dump(mode="json"), "confirmed_by": str(actor.id)} for event in confirmed_past_events
        ]
    if manual_corrections:
        updated["manual_corrections"] = manual_corrections
        for k, v in manual_corrections.items():
            updated[k] = v
    updated["review_status"] = decision.value
    updated["status"] = decision.value
    if decision == ReviewStatus.APPROVED:
        updated["validation"] = validation.model_dump()
        updated["approved_by"] = str(actor.id)
        run.approved_by = actor.id
        run.approved_at = datetime.now(UTC)

    run.reviewed_by = actor.id
    run.review_status = decision
    run.response_payload = updated

    # Mirror review decision onto paired CombinedAnalysis & log AstrologerReview
    if run.combined_analysis_id:
        comb = (await db.execute(select(CombinedAnalysis).where(CombinedAnalysis.id == run.combined_analysis_id))).scalar_one_or_none()
        if comb is not None:
            orig_snap = dict(comb.response_payload)
            comb.review_status = decision
            comb.response_payload = updated
            if decision == ReviewStatus.APPROVED:
                comb.approved_by = actor.id
                comb.approved_at = run.approved_at
            db.add(
                AstrologerReview(
                    case_id=run.case_id,
                    combined_analysis_id=comb.id,
                    reviewer_id=actor.id,
                    decision=decision,
                    original_ai_snapshot=orig_snap,
                    manual_corrections=manual_corrections,
                    review_notes=review_notes,
                    reviewed_at=datetime.now(UTC),
                )
            )

    await record_audit_log(
        db,
        actor_user_id=actor.id,
        action="life_analysis.reviewed",
        resource_type="life_analysis_run",
        resource_id=run.id,
        ip_address=ip_address,
        details={"case_id": str(case_id), "decision": decision.value},
    )
    await db.commit()
    return {
        "analysis_id": str(run.id),
        "case_id": str(case_id),
        "decision": decision.value,
        "approved_by": str(run.approved_by) if run.approved_by else None,
        "reviewed_at": datetime.now(UTC).isoformat(),
    }


async def approve_life_analysis_svc(
    db: AsyncSession,
    *,
    case_id: uuid.UUID,
    actor: User,
    life_analysis_run_id: uuid.UUID | None = None,
    approve_draft_remedies: bool = True,
    review_notes: str | None = None,
    ip_address: str | None = None,
) -> dict[str, Any]:
    """Approve LifeAnalysisRun, all child tables, paired CombinedAnalysis, and optionally draft remedies."""
    res = await review_life_analysis_svc(
        db,
        case_id=case_id,
        actor=actor,
        decision=ReviewStatus.APPROVED,
        life_analysis_run_id=life_analysis_run_id,
        review_notes=review_notes or "Approved by Astrologer",
        ip_address=ip_address,
    )
    case = await ensure_case_access(db, case_id, actor)
    now = datetime.now(UTC)
    run_uuid = uuid.UUID(res["analysis_id"])

    # Cascade approval status to child records of this run
    for model_cls in (
        PastPeriodAnalysis,
        PresentPeriodAnalysis,
        FuturePeriodAnalysis,
        LifeAreaAnalysis,
        CustomerProblemAnalysis,
        SuccessGuidance,
        TraditionalTimingWindow,
        CustomerQuestionAnswer,
        AnalysisSource,
    ):
        rows = (await db.execute(select(model_cls).where(model_cls.life_analysis_run_id == run_uuid))).scalars().all()
        for r in rows:
            r.review_status = ReviewStatus.APPROVED
            r.reviewed_by = actor.id
            r.approved_at = now

    approved_remedies = 0
    if approve_draft_remedies and res.get("combined_analysis_id"):
        eligible_codes = [item["remedy_code"] for item in res.get("remedies", []) if item.get("matched_rule_id")]
        rem_rows = (
            await db.execute(
                select(CustomerRemedy).where(
                    CustomerRemedy.case_id == case.id,
                    CustomerRemedy.combined_analysis_id == uuid.UUID(res["combined_analysis_id"]),
                    CustomerRemedy.remedy_code.in_(eligible_codes),
                    CustomerRemedy.approval_status == ReviewStatus.DRAFT,
                )
            )
        ).scalars().all()
        for rr in rem_rows:
            rr.approval_status = ReviewStatus.APPROVED
            rr.reviewed_by = actor.id
            rr.reviewed_at = now
            approved_remedies += 1

    case.reviewed_at = now
    if approved_remedies and case.case_status in (CaseStatus.ANALYSIS_COMPLETED, CaseStatus.REVIEW_PENDING, CaseStatus.ANALYSIS_IN_PROGRESS):
        prev = case.case_status
        case.case_status = CaseStatus.REMEDIES_APPROVED
        db.add(
            CaseStatusHistory(
                case_id=case.id,
                from_status=prev,
                to_status=CaseStatus.REMEDIES_APPROVED,
                changed_by=actor.id,
                reason="Astrologer approved Complete Life Analysis and remedies",
            )
        )
    await db.commit()
    return {**res, "approved_remedies_count": approved_remedies}
