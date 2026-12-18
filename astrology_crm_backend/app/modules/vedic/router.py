"""Astrology module endpoints and Astrologer case calculation routes."""

import uuid
from datetime import UTC, datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.core.database import get_db
from app.core.dependencies import require_any_staff, require_astrologer
from app.core.enums import AstrologySystem, ConsentType, ModuleStatus
from app.core.exceptions import ValidationError
from app.engines.astronomy import AstroBirthInput, astronomy_engine
from app.modules.chinese.engine import run_chinese_bazi_module
from app.modules.customers.service import has_active_consent
from app.modules.jaimini.engine import run_jaimini_module
from app.modules.jatak.engine import run_jatak_module
from app.modules.kp.engine import run_kp_module
from app.modules.lal_kitab.engine import run_lal_kitab_module
from app.modules.muhurat.engine import run_muhurat_module
from app.modules.numerology.engine import run_numerology_module
from app.modules.prashna.engine import run_prashna_module
from app.modules.remedies.service import build_remedy_purchase_review
from app.modules.reports.customer_life_guide import render_direct_birth_guide
from app.modules.samhita.engine import (
    run_nimitta_module,
    run_samhita_module,
    run_swapna_module,
    run_vastu_module,
)
from app.modules.siddhanta.engine import run_siddhanta_module
from app.modules.users.models import User
from app.modules.varshphal.engine import run_varshphal_module
from app.modules.vedic.chart_guidance import build_chart_guidance
from app.modules.vedic.charts import build_birth_chart
from app.modules.vedic.engine import calculate_panchang
from app.modules.vedic.pandit_pdf import render_pandit_pdf_bytes
from app.modules.vedic.pandit_service import generate_pandit_reading_svc
from app.modules.vedic.schemas import (
    AstrologyModuleCatalogItem,
    AstrologyModuleResult,
    DirectAstrologyRequest,
    DirectKundliPdfRequest,
    KundliMilanRequest,
    MuhuratRequest,
    NimittaRequest,
    NumerologyRequest,
    OptionalMethodInputs,
    SwapnaRequest,
    VastuRequest,
)
from app.modules.vedic.service import (
    MODULE_CATALOG,
    generate_all_astrology_for_case,
    generate_kundli_for_case,
    get_case_astrology_result_by_system,
    get_case_astrology_results,
    resolve_birth_input,
    run_direct_kundli_milan,
    run_direct_numerology,
    run_direct_sub_vedic,
    run_direct_transits,
    run_vedic_with_provider,
)
from app.modules.vedic.validation import KundliValidation, validate_kundli
from app.modules.western.engine import run_western_module

router = APIRouter(tags=["Astrology Engines"])


@router.get("/astrology/modules", response_model=list[AstrologyModuleCatalogItem])
async def list_astrology_modules(
    current_user: Annotated[User, Depends(require_any_staff)],
) -> list[AstrologyModuleCatalogItem]:
    """List supported astrology modules and their implementation status."""
    return MODULE_CATALOG


@router.post("/astrology/pandit-reading")
async def pandit_reading_endpoint(
    payload: DirectAstrologyRequest,
    current_user: Annotated[User, Depends(require_astrologer)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """Generate a human-friendly Pandit-ji consultation reading: Rashi, Nature, Present Life, Future Outlook & Upay."""
    return await generate_pandit_reading_svc(
        db,
        payload=payload,
        language=payload.language,
        focus_question=payload.question,
        actor=current_user,
    )


@router.post("/astrology/pandit-reading/pdf")
async def pandit_reading_pdf_endpoint(
    payload: DirectAstrologyRequest,
    current_user: Annotated[User, Depends(require_astrologer)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> Response:
    """Render an ordinary-reader-friendly A4 Customer PDF directly from Pandit-ji Reading."""
    reading = await generate_pandit_reading_svc(
        db,
        payload=payload,
        language=payload.language,
        focus_question=payload.question,
        actor=current_user,
    )
    pdf_bytes = render_pandit_pdf_bytes(reading)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="Kundali_Jeevan_Darpan.pdf"'},
    )


@router.post("/astrology/vedic", response_model=AstrologyModuleResult)
async def calculate_vedic_endpoint(
    payload: DirectAstrologyRequest,
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AstrologyModuleResult:
    """Compute complete Vedic / Parashari Kundli, Shodashavarga, Dasha, Shadbala, Ashtakavarga, Yog/Dosha."""
    birth_input, customer, case = await resolve_birth_input(db, payload, current_user)
    res = await run_vedic_with_provider(
        db,
        birth_input,
        transit_utc=payload.target_datetime,
        customer_id=customer.id if customer else None,
        case_id=case.id if case else None,
        user_id=current_user.id,
    )
    await db.commit()
    return res


@router.post("/astrology/kundli", response_model=AstrologyModuleResult)
async def calculate_kundli_endpoint(
    payload: DirectAstrologyRequest,
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AstrologyModuleResult:
    """Alias endpoint computing Janam Kundli via configured primary provider + Vedic calculation engine."""
    birth_input, customer, case = await resolve_birth_input(db, payload, current_user)
    res = await run_vedic_with_provider(
        db,
        birth_input,
        transit_utc=payload.target_datetime,
        customer_id=customer.id if customer else None,
        case_id=case.id if case else None,
        user_id=current_user.id,
    )
    await db.commit()
    return res


@router.post("/astrology/kundli/chart")
async def birth_chart_endpoint(
    payload: DirectAstrologyRequest,
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """Calculate a full Kundli when a birth time is available."""
    birth, _, _ = await resolve_birth_input(db, payload, current_user)
    return await run_in_threadpool(_calculate_birth_chart_for_display, birth, payload)


def _calculate_birth_chart_for_display(birth: AstroBirthInput, payload: DirectAstrologyRequest) -> dict[str, Any]:
    result = build_birth_chart(birth, include_details=True)
    result["resolved_location"] = {
        "latitude": birth.latitude, "longitude": birth.longitude, "iana_timezone": birth.iana_timezone,
    }
    numerology = run_numerology_module(full_name=None, dob=birth.date_of_birth).data
    dob_numbers = numerology["dob_numbers"]
    result["numerology"] = {
        "mulank": dob_numbers["mulank"],
        "bhagyank": dob_numbers["bhagyank"],
        **numerology["traditional_lucky_preferences"],
    }
    topics = list(dict.fromkeys(payload.guidance_topics)) or ["general_life_analysis"]
    result["guidance"] = build_chart_guidance(result["details"] or {}, topics, payload.language)
    return result


@router.post("/astrology/kundli/chart/pdf")
async def birth_chart_pdf_endpoint(
    payload: DirectKundliPdfRequest,
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> Response:
    """Generate a localized customer PDF from the birth chart form without creating a case."""
    birth, customer, _ = await resolve_birth_input(db, payload, current_user)
    if customer and not await has_active_consent(db, customer.id, ConsentType.DATA_PROCESSING):
        raise ValidationError(detail="Customer data-processing consent is required", error_code="CONSENT_REQUIRED")
    name = (payload.full_name or (customer.full_name if customer else "")).strip()
    place = payload.birth_place or (customer.birth_place if customer else "")
    result = await run_in_threadpool(_calculate_birth_chart_for_display, birth, payload)
    details = result.get("details") or {}
    topics = list(dict.fromkeys(payload.guidance_topics)) or ["general_life_analysis"]
    purchase = await build_remedy_purchase_review(db, details) if result["birth_time_accuracy"] == "exact" else {}
    guidance = build_chart_guidance(details, topics, payload.pdf_language, require_chart_match=True)
    astro_label = (payload.astrologer_name or "").strip() or (
        current_user.full_name if getattr(current_user.role, "value", str(current_user.role)) == "astrologer" else None
    )
    pdf = await run_in_threadpool(
        render_direct_birth_guide, birth, result, name=name, place=place, topics=topics,
        reported_event=payload.reported_past_event, current_question=payload.current_concern,
        purchase_review={**purchase, "practices": guidance["practices"]},
        language=payload.pdf_language,
        edition_months=payload.edition_months,
        astrologer_name=astro_label,
        company_name=payload.company_name,
    )
    return Response(content=pdf, media_type="application/pdf", headers={
        "Content-Disposition": f'attachment; filename="janam-kundli-{payload.pdf_language}.pdf"',
        "Cache-Control": "private, no-store",
    })


@router.post("/astrology/planet-positions")
async def calculate_planet_positions_endpoint(
    payload: DirectAstrologyRequest,
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """Return calculated planetary longitudes, Nakshatras, Padas, and house placements."""
    return await run_direct_sub_vedic(db, payload, current_user, "planet_positions")


@router.post("/astrology/divisional-charts")
async def calculate_divisional_charts_endpoint(
    payload: DirectAstrologyRequest,
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """Compute all 16 Parashari Shodashavarga divisional charts (D1-D60)."""
    return await run_direct_sub_vedic(db, payload, current_user, "divisional_charts")


@router.post("/astrology/dasha")
async def calculate_dasha_endpoint(
    payload: DirectAstrologyRequest,
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """Compute Vimshottari Mahadasha, Antardasha, and Pratyantardasha timelines."""
    return await run_direct_sub_vedic(db, payload, current_user, "dasha")


@router.post("/astrology/transits")
@router.post("/astrology/gochar")
async def calculate_transits_endpoint(
    payload: DirectAstrologyRequest,
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """Compute Gochar planetary transits relative to natal Moon and Lagna."""
    return await run_direct_transits(db, payload, current_user)


@router.post("/astrology/yogas")
async def calculate_yogas_endpoint(
    payload: DirectAstrologyRequest,
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """Detect classical Parashari Yogas from calculated chart positions."""
    return await run_direct_sub_vedic(db, payload, current_user, "yogas")


@router.post("/astrology/doshas")
async def calculate_doshas_endpoint(
    payload: DirectAstrologyRequest,
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """Detect Mangal Dosha, Kemadruma Dosha, and Kaal Sarp indicators."""
    return await run_direct_sub_vedic(db, payload, current_user, "doshas")


@router.post("/astrology/panchang")
async def calculate_panchang_endpoint(
    payload: DirectAstrologyRequest,
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """Compute local Panchang (Tithi, Vaar, Nakshatra, Yoga, Karana, Rahu Kaal)."""
    birth_input, _, _ = await resolve_birth_input(db, payload, current_user)
    chart = astronomy_engine.calculate_chart(birth_input)
    target_utc = payload.target_datetime or chart.utc_datetime
    return calculate_panchang(
        target_utc,
        birth_input.latitude,
        birth_input.longitude,
        birth_input.iana_timezone,
    )


@router.post("/astrology/kp", response_model=AstrologyModuleResult)
async def calculate_kp_endpoint(
    payload: DirectAstrologyRequest,
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AstrologyModuleResult:
    """Compute KP Astrology chart, Cuspal Sub Lords, Significators, and Ruling Planets."""
    birth_input, _, _ = await resolve_birth_input(db, payload, current_user)
    return run_kp_module(
        birth_input,
        horary_number=payload.horary_number,
        reference_utc=payload.target_datetime,
    )


@router.post("/astrology/jaimini", response_model=AstrologyModuleResult)
async def calculate_jaimini_endpoint(
    payload: DirectAstrologyRequest,
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AstrologyModuleResult:
    """Compute Jaimini Chara Karakas, Karakamsha, Arudha Lagna, Upapada, and Chara Dasha."""
    birth_input, _, _ = await resolve_birth_input(db, payload, current_user)
    return run_jaimini_module(birth_input, reference_utc=payload.target_datetime)


@router.post("/astrology/lal-kitab", response_model=AstrologyModuleResult)
async def calculate_lal_kitab_endpoint(
    payload: DirectAstrologyRequest,
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AstrologyModuleResult:
    """Compute Lal Kitab fixed-house chart, Pakka Ghar, Soya Graha, and Varshphal."""
    birth_input, _, _ = await resolve_birth_input(db, payload, current_user)
    return run_lal_kitab_module(birth_input, target_year=payload.target_year)


@router.post("/astrology/western", response_model=AstrologyModuleResult)
async def calculate_western_endpoint(
    payload: DirectAstrologyRequest,
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AstrologyModuleResult:
    """Compute Western Tropical chart, aspects, transits, progressions, and Solar Return."""
    birth_input, _, _ = await resolve_birth_input(db, payload, current_user)
    return run_western_module(
        birth_input,
        transit_utc=payload.target_datetime,
        target_year=payload.target_year,
    )


@router.post("/astrology/chinese", response_model=AstrologyModuleResult)
async def calculate_chinese_endpoint(
    payload: DirectAstrologyRequest,
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AstrologyModuleResult:
    """Compute Chinese BaZi Four Pillars, Five Elements, and 10-year Luck Pillars."""
    birth_input, customer, _ = await resolve_birth_input(db, payload, current_user)
    gender = payload.gender or (customer.gender if customer else None)
    return run_chinese_bazi_module(birth_input, gender=gender)


@router.post("/astrology/nadi", response_model=AstrologyModuleResult)
async def calculate_nadi_endpoint(
    current_user: Annotated[User, Depends(require_any_staff)],
) -> AstrologyModuleResult:
    """Nadi Astrology interface returning UNAVAILABLE until licensed manuscripts are configured."""
    return AstrologyModuleResult(
        system=AstrologySystem.NADI,
        status=ModuleStatus.UNAVAILABLE,
        engine_name="nadi-interface",
        engine_version="1.0.0",
        data={
            "reason": "Nadi Astrology requires licensed palm-leaf manuscripts and qualified specialist access."
        },
        missing_inputs=["licensed_nadi_manuscript_and_thumb_impression"],
        source_references=[],
    )


@router.post("/astrology/prashna", response_model=AstrologyModuleResult)
async def calculate_prashna_endpoint(
    payload: DirectAstrologyRequest,
    current_user: Annotated[User, Depends(require_any_staff)],
) -> AstrologyModuleResult:
    """Compute Prashna question-time chart and optional KP Horary 1-249 ascendant."""
    return run_prashna_module(
        question_utc=payload.target_datetime or datetime.now(UTC),
        latitude=payload.latitude if payload.latitude is not None else 28.6139,
        longitude=payload.longitude if payload.longitude is not None else 77.2090,
        iana_timezone=payload.iana_timezone,
        horary_number=payload.horary_number,
        question=payload.question,
    )


@router.post("/astrology/muhurat", response_model=AstrologyModuleResult)
async def calculate_muhurat_endpoint(
    payload: MuhuratRequest,
    current_user: Annotated[User, Depends(require_any_staff)],
) -> AstrologyModuleResult:
    """Select auspicious Muhurat windows across a date range with Panchang exclusions."""
    return run_muhurat_module(
        event_type=payload.event_type,
        start_date=payload.start_date,
        days_ahead=payload.days_ahead,
        latitude=payload.latitude,
        longitude=payload.longitude,
        iana_timezone=payload.iana_timezone,
        person_nakshatra_index=payload.person_nakshatra_index,
        person_rashi_index=payload.person_rashi_index,
    )


@router.post("/astrology/varshphal", response_model=AstrologyModuleResult)
async def calculate_varshphal_endpoint(
    payload: DirectAstrologyRequest,
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AstrologyModuleResult:
    """Compute Tajika Varshphal Solar Return annual chart, Muntha, Varshesh, and Sahams."""
    birth_input, _, _ = await resolve_birth_input(db, payload, current_user)
    return run_varshphal_module(birth_input, target_year=payload.target_year)


@router.post("/astrology/kundli-milan", response_model=AstrologyModuleResult)
async def calculate_kundli_milan_endpoint(
    payload: KundliMilanRequest,
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AstrologyModuleResult:
    """Compute 36-point Ashtakoot Gun Milan and Mangal Dosha compatibility check."""
    return await run_direct_kundli_milan(db, payload, current_user)


@router.post("/astrology/numerology", response_model=AstrologyModuleResult)
async def calculate_numerology_endpoint(
    payload: NumerologyRequest,
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AstrologyModuleResult:
    """Compute Chaldean, Pythagorean, Personal Year/Month/Day, and Lo Shu Grid Numerology."""
    return await run_direct_numerology(db, payload, current_user)


@router.post("/astrology/siddhanta", response_model=AstrologyModuleResult)
async def calculate_siddhanta_endpoint(
    payload: DirectAstrologyRequest,
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AstrologyModuleResult:
    """Compute Siddhanta astronomical ephemeris, obliquity, and lunar phase."""
    birth_input, _, _ = await resolve_birth_input(db, payload, current_user)
    return run_siddhanta_module(birth_input)


@router.post("/astrology/jatak", response_model=AstrologyModuleResult)
async def calculate_jatak_endpoint(
    payload: DirectAstrologyRequest,
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AstrologyModuleResult:
    """Compute Jatak Shastra natal synthesis and planetary strengths."""
    birth_input, _, _ = await resolve_birth_input(db, payload, current_user)
    return run_jatak_module(birth_input)


@router.post("/astrology/samhita", response_model=AstrologyModuleResult)
async def calculate_samhita_endpoint(
    payload: DirectAstrologyRequest,
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AstrologyModuleResult:
    """Compute Samhita Shastra context and retrieve approved Brihat Samhita knowledge."""
    from app.engines.knowledge_engine.service import hybrid_knowledge_search
    birth_input, _, _ = await resolve_birth_input(db, payload, current_user)
    chunks = await hybrid_knowledge_search(
        db, query=payload.question or "samhita planetary transit", system=AstrologySystem.SAMHITA, limit=3
    )
    return run_samhita_module(birth_input, approved_chunks=chunks)


@router.post("/astrology/nimitta", response_model=AstrologyModuleResult)
async def calculate_nimitta_endpoint(
    payload: NimittaRequest,
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AstrologyModuleResult:
    """Interpret omen/sign descriptions using approved Nimitta Shastra knowledge."""
    from app.engines.knowledge_engine.service import hybrid_knowledge_search
    chunks = []
    if payload.omen_description:
        chunks = await hybrid_knowledge_search(
            db, query=payload.omen_description, system=AstrologySystem.NIMITTA, limit=3
        )
    return run_nimitta_module(omen_description=payload.omen_description, approved_chunks=chunks)


@router.post("/astrology/swapna", response_model=AstrologyModuleResult)
async def calculate_swapna_endpoint(
    payload: SwapnaRequest,
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AstrologyModuleResult:
    """Interpret dream descriptions using approved Swapna Shastra symbolic motifs."""
    from app.engines.knowledge_engine.service import hybrid_knowledge_search
    chunks = []
    if payload.dream_description:
        chunks = await hybrid_knowledge_search(
            db, query=payload.dream_description, system=AstrologySystem.SWAPNA, limit=3
        )
    return run_swapna_module(dream_description=payload.dream_description, approved_chunks=chunks)


@router.post("/astrology/vastu", response_model=AstrologyModuleResult)
async def calculate_vastu_endpoint(
    payload: VastuRequest,
    current_user: Annotated[User, Depends(require_any_staff)],
) -> AstrologyModuleResult:
    """Evaluate directional and room-zone layout compliance using Vastu Shastra rules."""
    return run_vastu_module(
        property_direction=payload.property_direction,
        room_placements=payload.room_placements,
        plot_shape=payload.plot_shape,
    )


# --- Astrologer Case Analysis Endpoints ---


@router.post("/cases/{case_id}/kundli/validate")
async def validate_case_kundli_endpoint(
    case_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_astrologer)],
    calculation_run_id: uuid.UUID | None = None,
) -> dict[str, Any]:
    result = await get_case_astrology_results(
        db, case_id=case_id, actor=current_user, calculation_run_id=calculation_run_id,
    )
    vedic = (result["individual_module_results"].get("vedic") or {}).get("data") or {}
    validation: KundliValidation = validate_kundli(vedic)
    return {"case_id": str(case_id), "calculation_run_id": result["calculation_run_id"], **validation.model_dump()}


@router.post("/cases/{case_id}/generate-kundli")
async def generate_case_kundli_endpoint(
    case_id: uuid.UUID,
    request: Request,
    current_user: Annotated[User, Depends(require_astrologer)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """Generate and persist an immutable Janam Kundli for an assigned case (Astrologer only)."""
    client_ip = request.client.host if request.client else None
    return await generate_kundli_for_case(
        db, case_id=case_id, actor=current_user, ip_address=client_ip
    )


@router.post("/cases/{case_id}/generate-all-astrology")
async def generate_case_all_astrology_endpoint(
    case_id: uuid.UUID,
    request: Request,
    current_user: Annotated[User, Depends(require_astrologer)],
    db: Annotated[AsyncSession, Depends(get_db)],
    method_inputs: OptionalMethodInputs | None = None,
) -> dict[str, Any]:
    """Execute all applicable Astrology modules for an assigned case, returning separate results per module."""
    client_ip = request.client.host if request.client else None
    return await generate_all_astrology_for_case(
        db, case_id=case_id, actor=current_user, ip_address=client_ip, method_inputs=method_inputs,
    )


@router.get("/cases/{case_id}/results")
async def get_case_results_endpoint(
    case_id: uuid.UUID,
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """Fetch all individual module calculation results for an authorized case."""
    return await get_case_astrology_results(
        db, case_id=case_id, actor=current_user
    )


@router.get("/cases/{case_id}/results/{system}")
async def get_case_result_by_system_endpoint(
    case_id: uuid.UUID,
    system: AstrologySystem,
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """Fetch the latest calculation result for a specific astrology system on a case."""
    return await get_case_astrology_result_by_system(
        db, case_id=case_id, system=system, actor=current_user
    )


async def _load_case_astrology_slice(
    db: AsyncSession, case_id: uuid.UUID, actor: User
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    res = await get_case_astrology_results(db, case_id=case_id, actor=actor)
    mods = res.get("individual_module_results") or {}
    vedic = (mods.get("vedic") or {}).get("data") or {}
    return res, mods, vedic


@router.get("/cases/{case_id}/astrology/overview")
async def get_case_astrology_overview_endpoint(
    case_id: uuid.UUID,
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    res, mods, vedic = await _load_case_astrology_slice(db, case_id, current_user)
    validation = validate_kundli(vedic).model_dump() if vedic.get("chart") else None
    return {
        "case_id": str(case_id),
        "calculation_run_id": res.get("calculation_run_id"),
        "run_version": res.get("run_version"),
        "is_invalidated": res.get("is_invalidated", False),
        "invalidated_reason": res.get("invalidated_reason"),
        "birth_time_known": res.get("birth_time_known"),
        "lagna": vedic.get("lagna"),
        "janam_rashi": vedic.get("janam_rashi"),
        "janam_nakshatra": vedic.get("janam_nakshatra"),
        "nakshatra_pada": vedic.get("nakshatra_pada"),
        "validation": validation,
        "available_systems": sorted(mods.keys()),
    }


@router.post("/cases/{case_id}/astrology/calculate")
async def calculate_case_astrology_endpoint(
    case_id: uuid.UUID,
    request: Request,
    current_user: Annotated[User, Depends(require_astrologer)],
    db: Annotated[AsyncSession, Depends(get_db)],
    method_inputs: OptionalMethodInputs | None = None,
) -> dict[str, Any]:
    return await generate_all_astrology_for_case(
        db,
        case_id=case_id,
        actor=current_user,
        ip_address=request.client.host if request.client else None,
        method_inputs=method_inputs,
    )


@router.post("/cases/{case_id}/astrology/validate")
async def validate_case_astrology_endpoint(
    case_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_astrologer)],
    calculation_run_id: uuid.UUID | None = None,
) -> dict[str, Any]:
    return await validate_case_kundli_endpoint(
        case_id=case_id,
        db=db,
        current_user=current_user,
        calculation_run_id=calculation_run_id,
    )


@router.get("/cases/{case_id}/astrology/{section}")
async def get_case_astrology_section_endpoint(
    case_id: uuid.UUID,
    section: str,
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """Serve lazy-loaded case astrology sections (panchang, avakhada, charts, shadbala, bhavabala, ashtakavarga, kp, dasha, yogini, gochar, graha-phal, bhava-phal, yogas-doshas, remedies, rudraksha, gemstones)."""
    from app.core.exceptions import NotFoundError
    from app.engines.life_analysis.kundli_extractor import (
        build_bhava_analysis,
        build_natal_phaladesh,
        compute_planetary_aspects,
    )
    from app.modules.remedies.service import (
        build_remedy_purchase_review,
        evaluate_eligible_remedies,
        format_pandit_remedy_hi,
    )

    res, mods, vedic = await _load_case_astrology_slice(db, case_id, current_user)
    if section == "panchang":
        data: Any = vedic.get("birth_panchang") or {}
    elif section == "avakhada":
        data = vedic.get("avakhada") or {}
    elif section == "charts":
        data = {
            "chart_layouts": vedic.get("chart_layouts") or {},
            "divisional_chart_layouts": vedic.get("divisional_chart_layouts") or {},
            "shodashavarga": vedic.get("shodashavarga") or {},
            "chart_views": vedic.get("chart_views") or {},
        }
    elif section == "shadbala":
        data = vedic.get("shadbala") or {}
    elif section == "bhavabala":
        data = vedic.get("bhava_bala") or {}
    elif section == "ashtakavarga":
        data = vedic.get("ashtakavarga") or {}
    elif section == "kp":
        data = (mods.get("kp") or {}).get("data") or {}
    elif section == "dasha":
        data = vedic.get("vimshottari_dasha") or {}
    elif section == "yogini":
        data = {
            "yogini_dasha": vedic.get("yogini_dasha") or {},
            "comparison": vedic.get("yogini_vimshottari_comparison") or {},
        }
    elif section == "gochar":
        data = vedic.get("gochar") or {}
    elif section == "yogas-doshas":
        data = vedic.get("yogas_and_doshas") or {}
    elif section in {"graha-phal", "bhava-phal"}:
        chart = vedic.get("chart") or {}
        dignities = vedic.get("planetary_dignities") or {}
        bhavas = build_bhava_analysis(chart, dignities, "hi") if chart.get("birth_time_known") else []
        aspects = compute_planetary_aspects(chart) if chart.get("planets") else []
        phal = build_natal_phaladesh(vedic, bhavas, aspects, res.get("calculation_run_id"), [])
        if section == "graha-phal":
            data = {
                "available": phal.get("available", False),
                "lagna": phal.get("lagna"),
                "rashi": phal.get("rashi"),
                "nakshatra": phal.get("nakshatra"),
                "grahas": phal.get("grahas", []),
            }
        else:
            data = {
                "available": phal.get("available", False),
                "bhavas": phal.get("bhavas", []),
            }
    elif section == "remedies":
        rems = await evaluate_eligible_remedies(
            db, module_results=mods, problem_categories=["general_life_analysis"], language="hi", limit=6
        )
        await db.commit()
        data = {
            "remedies": [{**r, "pandit_format_hi": format_pandit_remedy_hi(r)} for r in rems]
        }
    elif section in {"rudraksha", "gemstones"}:
        review = await build_remedy_purchase_review(db, vedic)
        data = (
            {
                "rudraksha_recommended": review.get("rudraksha_recommended", []),
                "rudraksha_catalog": review.get("rudraksha_catalog", []),
                "coverage": review.get("rudraksha_catalogue_coverage", 0),
                "slots": review.get("rudraksha_catalogue_slots", 21),
            }
            if section == "rudraksha"
            else {
                "gemstone_review": review.get("gemstone_review", []),
                "navaratna_catalogue": review.get("navaratna_catalogue", {}),
                "purchase_approved": review.get("purchase_approved", False),
            }
        )
    else:
        raise NotFoundError(detail=f"Unknown astrology section '{section}'", error_code="SECTION_NOT_FOUND")

    return {
        "case_id": str(case_id),
        "calculation_run_id": res.get("calculation_run_id"),
        "is_invalidated": res.get("is_invalidated", False),
        "section": section,
        "data": data,
    }
