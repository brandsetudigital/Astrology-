"""Service layer orchestrating Phase 2-3 Astrology calculations and immutable persistence."""

import hashlib
import json
import uuid
from datetime import UTC, datetime
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.enums import AstrologySystem, CaseStatus, ModuleStatus
from app.core.exceptions import NotFoundError, ValidationError
from app.engines.astronomy import (
    CALCULATION_REVISION,
    AstroBirthInput,
    AstronomyChartResult,
    AyanamsaMode,
    HouseSystem,
    astronomy_engine,
)
from app.integrations.astrology.capabilities import AstrologyFeature
from app.integrations.astrology.models import AstrologyCalculationCache
from app.integrations.astrology.registry import provider_registry
from app.integrations.geocoding.service import resolve_location
from app.modules.case_management.models import CaseStatusHistory, CustomerCase
from app.modules.chinese.engine import run_chinese_bazi_module
from app.modules.customers.models import Customer
from app.modules.jaimini.engine import run_jaimini_module
from app.modules.jatak.engine import run_jatak_module
from app.modules.kp.engine import run_kp_module
from app.modules.kundli_milan.engine import run_kundli_milan_module
from app.modules.lal_kitab.engine import run_lal_kitab_module
from app.modules.muhurat.engine import run_muhurat_module
from app.modules.numerology.engine import run_numerology_module
from app.modules.prashna.engine import run_prashna_module
from app.modules.samhita.engine import (
    run_nimitta_module,
    run_samhita_module,
    run_swapna_module,
    run_vastu_module,
)
from app.modules.siddhanta.engine import run_siddhanta_module
from app.modules.users.models import User
from app.modules.varshphal.engine import run_varshphal_module
from app.modules.vedic.charts import build_chart_views
from app.modules.vedic.engine import (
    chart_dashas,
    compute_gochar,
    compute_shodashavarga,
    detect_yogas_and_doshas,
    planetary_degrees,
    run_vedic_module,
)
from app.modules.vedic.models import (
    CalculationRun,
    CompatibilityReport,
    DashaPeriod,
    DivisionalChart,
    HousePosition,
    IndividualAstrologyResult,
    KundliChart,
    NumerologyReport,
    PlanetPosition,
    TransitRecord,
)
from app.modules.vedic.schemas import (
    AstrologyModuleCatalogItem,
    AstrologyModuleResult,
    DirectAstrologyRequest,
    KundliMilanRequest,
    NumerologyRequest,
    OptionalMethodInputs,
)
from app.modules.western.engine import run_western_module
from app.utils.access import ensure_case_access, ensure_customer_access
from app.utils.audit import record_audit_log

MODULE_CATALOG: list[AstrologyModuleCatalogItem] = [
    AstrologyModuleCatalogItem(
        system=AstrologySystem.VEDIC,
        display_name="Vedic / Parashari Astrology",
        category="Core System",
        implemented=True,
        requires_birth_time=True,
        notes="D1, Shodashavarga, Vimshottari Dasha, Shadbala, Ashtakavarga, Gochar, Yog & Dosha",
    ),
    AstrologyModuleCatalogItem(
        system=AstrologySystem.KP,
        display_name="KP Astrology",
        category="Core System",
        implemented=True,
        requires_birth_time=True,
        notes="KP Ayanamsa, Placidus cusps, Cuspal Sub Lords, Significators, Ruling Planets",
    ),
    AstrologyModuleCatalogItem(
        system=AstrologySystem.JAIMINI,
        display_name="Jaimini Astrology",
        category="Core System",
        implemented=True,
        requires_birth_time=True,
        notes="Chara Karakas, Karakamsha, Arudha Lagna, Upapada Lagna, Rashi Drishti, Chara Dasha",
    ),
    AstrologyModuleCatalogItem(
        system=AstrologySystem.LAL_KITAB,
        display_name="Lal Kitab Astrology",
        category="Core System",
        implemented=True,
        requires_birth_time=True,
        notes="Fixed-house chart, Pakka Ghar, Soya Hua Graha, Annual Varshphal",
    ),
    AstrologyModuleCatalogItem(
        system=AstrologySystem.WESTERN,
        display_name="Western / Hellenistic Astrology",
        category="Core System",
        implemented=True,
        requires_birth_time=True,
        notes="Tropical chart, Aspects, Transits, Secondary Progressions, Solar Return",
    ),
    AstrologyModuleCatalogItem(
        system=AstrologySystem.CHINESE,
        display_name="Chinese Astrology / BaZi",
        category="Core System",
        implemented=True,
        requires_birth_time=False,
        notes="Four Pillars (Solar Jieqi), Sexagenary Cycle, Five Elements, Luck Pillars",
    ),
    AstrologyModuleCatalogItem(
        system=AstrologySystem.NADI,
        display_name="Nadi Astrology",
        category="Core System",
        implemented=False,
        requires_birth_time=False,
        notes="Requires licensed Nadi manuscripts and specialist lookup (UNAVAILABLE until configured)",
    ),
    AstrologyModuleCatalogItem(
        system=AstrologySystem.SIDDHANTA,
        display_name="Siddhanta Astrology",
        category="Core System",
        implemented=True,
        requires_birth_time=False,
        notes="Julian Day, Ayanamsa, Obliquity, Lunar Phase, Planetary Ephemeris",
    ),
    AstrologyModuleCatalogItem(
        system=AstrologySystem.SAMHITA,
        display_name="Samhita Astrology",
        category="Core System",
        implemented=True,
        requires_birth_time=False,
        notes="Source-based Brihat Samhita knowledge retrieval & planetary context",
    ),
    AstrologyModuleCatalogItem(
        system=AstrologySystem.JATAK,
        display_name="Jatak Shastra",
        category="Core System",
        implemented=True,
        requires_birth_time=True,
        notes="Natal Lagna, Moon/Sun Sign, Nakshatra, Dignities, Shadbala, Yogas & Doshas",
    ),
    AstrologyModuleCatalogItem(
        system=AstrologySystem.PRASHNA,
        display_name="Prashna Shastra",
        category="Functional Module",
        implemented=True,
        requires_birth_time=False,
        notes="Question-time chart, Panchang, and KP 1-249 Horary support",
    ),
    AstrologyModuleCatalogItem(
        system=AstrologySystem.MUHURAT,
        display_name="Muhurat Shastra",
        category="Functional Module",
        implemented=True,
        requires_birth_time=False,
        notes="Event-specific Panchang, Tara Bala, Chandra Bala, and Rahu Kaal exclusions",
    ),
    AstrologyModuleCatalogItem(
        system=AstrologySystem.VARSHPHAL,
        display_name="Tajika / Varshphal",
        category="Functional Module",
        implemented=True,
        requires_birth_time=True,
        notes="Exact Solar Return, Muntha, Varshesh, Tajika Yogas, Sahams",
    ),
    AstrologyModuleCatalogItem(
        system=AstrologySystem.NIMITTA,
        display_name="Nimitta Shastra",
        category="Functional Module",
        implemented=True,
        requires_birth_time=False,
        notes="Omen & sign knowledge database interpretation",
    ),
    AstrologyModuleCatalogItem(
        system=AstrologySystem.SWAPNA,
        display_name="Swapna Shastra",
        category="Functional Module",
        implemented=True,
        requires_birth_time=False,
        notes="Symbolic dream knowledge database interpretation",
    ),
    AstrologyModuleCatalogItem(
        system=AstrologySystem.KUNDLI_MILAN,
        display_name="Kundli Milan",
        category="Related Service",
        implemented=True,
        requires_birth_time=False,
        notes="36-point Ashtakoot Gun Milan and Mangal Dosha compatibility check",
    ),
    AstrologyModuleCatalogItem(
        system=AstrologySystem.NUMEROLOGY,
        display_name="Numerology",
        category="Related Service",
        implemented=True,
        requires_birth_time=False,
        notes="Chaldean, Pythagorean, Personal Year/Month/Day, Business Name, Lo Shu Grid",
    ),
    AstrologyModuleCatalogItem(
        system=AstrologySystem.SAMUDRIK,
        display_name="Samudrik Shastra / Palmistry",
        category="Related Service",
        implemented=True,
        requires_birth_time=False,
        notes="OpenCV + MediaPipe palm/face landmark pipeline with consent check; optional PyTorch crease model",
    ),
    AstrologyModuleCatalogItem(
        system=AstrologySystem.VASTU,
        display_name="Vastu Shastra",
        category="Related Service",
        implemented=True,
        requires_birth_time=False,
        notes="Directional and layout rule engine",
    ),
]


def _hash_input(payload: dict[str, Any]) -> str:
    serialized = json.dumps(payload, sort_keys=True, default=str)
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


def customer_to_birth_input(
    customer: Customer,
    *,
    ayanamsa: AyanamsaMode = AyanamsaMode.LAHIRI,
    house_system: HouseSystem = HouseSystem.WHOLE_SIGN,
) -> AstroBirthInput:
    """Convert a Customer master record into an AstroBirthInput, validating required fields."""
    missing: list[str] = []
    if customer.date_of_birth is None:
        missing.append("date_of_birth")
    if customer.latitude is None or customer.longitude is None:
        missing.append("latitude_longitude")

    if missing:
        raise ValidationError(
            detail="Customer profile is missing required birth data for astronomical calculation",
            error_code="MISSING_BIRTH_DATA",
            details={"missing_fields": missing},
        )

    return AstroBirthInput(
        date_of_birth=customer.date_of_birth,
        birth_time=customer.birth_time,
        birth_time_accuracy=customer.birth_time_accuracy,
        latitude=customer.latitude,
        longitude=customer.longitude,
        iana_timezone=customer.iana_timezone or "Asia/Kolkata",
        ayanamsa=ayanamsa,
        house_system=house_system,
    )


async def resolve_birth_input(
    db: AsyncSession,
    request: DirectAstrologyRequest,
    actor: User,
) -> tuple[AstroBirthInput, Customer | None, CustomerCase | None]:
    """Resolve AstroBirthInput from either a case_id, customer_id, or direct coordinates."""
    case: CustomerCase | None = None
    customer: Customer | None = None

    if request.case_id is not None:
        case = await ensure_case_access(db, request.case_id, actor)
        customer = await ensure_customer_access(db, case.customer_id, actor)
    elif request.customer_id is not None:
        customer = await ensure_customer_access(db, request.customer_id, actor)

    if customer is not None and request.date_of_birth is None:
        birth_input = customer_to_birth_input(
            customer,
            ayanamsa=request.ayanamsa,
            house_system=request.house_system,
        )
        return birth_input.model_copy(update={"dasha_year_days": request.dasha_year_days, "node_type": request.node_type,
                                              "include_outer_planets": request.include_outer_planets}), customer, case

    latitude, longitude, timezone = request.latitude, request.longitude, request.iana_timezone
    if request.date_of_birth is not None and latitude is None and request.birth_place:
        location = await resolve_location(request.birth_place.strip())
        if not location["resolved"] or location["ambiguous"]:
            raise ValidationError(
                detail="Choose the birth city with its state and country",
                error_code="BIRTH_PLACE_UNRESOLVED",
                details={"candidates": location["candidates"]},
            )
        latitude = location["latitude"]
        longitude = location["longitude"]
        timezone = location["iana_timezone"]

    if request.date_of_birth is None or latitude is None or longitude is None:
        raise ValidationError(
            detail="Provide either a valid case_id/customer_id with birth data, or date_of_birth, latitude, and longitude",
            error_code="MISSING_BIRTH_DATA",
        )

    birth_input = AstroBirthInput(
        date_of_birth=request.date_of_birth,
        birth_time=request.birth_time,
        birth_time_accuracy=request.birth_time_accuracy,
        latitude=latitude,
        longitude=longitude,
        iana_timezone=timezone,
        ayanamsa=request.ayanamsa,
        house_system=request.house_system,
        node_type=request.node_type,
        include_outer_planets=request.include_outer_planets,
        dasha_year_days=request.dasha_year_days,
    )
    return birth_input, customer, case


async def _create_calculation_run(
    db: AsyncSession,
    *,
    actor: User,
    birth_input: AstroBirthInput,
    chart: AstronomyChartResult,
    customer_id: uuid.UUID | None = None,
    case_id: uuid.UUID | None = None,
) -> CalculationRun:
    """Create a new immutable, versioned CalculationRun record."""
    version = 1
    if case_id is not None:
        max_ver = (
            await db.execute(
                select(func.coalesce(func.max(CalculationRun.run_version), 0)).where(
                    CalculationRun.case_id == case_id
                )
            )
        ).scalar_one()
        version = int(max_ver) + 1

    run = CalculationRun(
        customer_id=customer_id,
        case_id=case_id,
        requested_by=actor.id,
        run_version=version,
        input_hash=_hash_input(birth_input.model_dump(mode="json")),
        engine_name=chart.engine_name,
        engine_version=chart.engine_version,
        calculation_settings=chart.calculation_settings,
        julian_day=chart.julian_day,
        birth_time_known=chart.birth_time_known,
    )
    db.add(run)
    await db.flush()
    return run


async def _persist_kundli_chart(
    db: AsyncSession,
    *,
    run: CalculationRun,
    vedic_result: AstrologyModuleResult,
    customer_id: uuid.UUID | None,
    case_id: uuid.UUID | None,
) -> KundliChart:
    """Persist normalized KundliChart, PlanetPosition, HousePosition, DivisionalChart, and DashaPeriod rows."""
    chart_dict = vedic_result.data["chart"]
    moon_data = chart_dict["planets"]["Moon"]

    kundli = KundliChart(
        calculation_run_id=run.id,
        customer_id=customer_id,
        case_id=case_id,
        ayanamsa_mode=chart_dict["ayanamsa_mode"],
        ayanamsa_value=chart_dict["ayanamsa_value"],
        house_system=chart_dict["house_system"],
        ascendant_longitude=chart_dict.get("ascendant_longitude"),
        ascendant_rashi=chart_dict.get("ascendant_rashi"),
        moon_rashi=moon_data["rashi_name"],
        moon_nakshatra=moon_data["nakshatra_name"],
        chart_json=vedic_result.data,
    )
    db.add(kundli)
    await db.flush()

    for p_name, p_val in chart_dict["planets"].items():
        db.add(
            PlanetPosition(
                kundli_chart_id=kundli.id,
                planet_name=p_name,
                longitude=p_val["longitude"],
                latitude=p_val["latitude"],
                speed_longitude=p_val["speed_longitude"],
                is_retrograde=p_val["is_retrograde"],
                rashi_name=p_val["rashi_name"],
                degree_in_rashi=p_val["degree_in_rashi"],
                nakshatra_name=p_val["nakshatra_name"],
                nakshatra_pada=p_val["pada"],
                house_number=p_val.get("house"),
            )
        )

    for h_val in chart_dict.get("houses", []):
        db.add(
            HousePosition(
                kundli_chart_id=kundli.id,
                house_number=h_val["house_number"],
                cusp_longitude=h_val["cusp_longitude"],
                rashi_name=h_val["rashi_name"],
                rashi_lord=h_val["rashi_lord"],
            )
        )

    for v_code, v_data in vedic_result.data.get("shodashavarga", {}).items():
        db.add(
            DivisionalChart(
                kundli_chart_id=kundli.id,
                division_code=v_code,
                division_name=v_data["name"],
                chart_data=v_data,
            )
        )

    for maha in vedic_result.data.get("vimshottari_dasha", {}).get("mahadashas", []):
        db.add(
            DashaPeriod(
                kundli_chart_id=kundli.id,
                dasha_system="Vimshottari",
                level=1,
                lord=maha["lord"],
                parent_lord=None,
                start_date=datetime.fromisoformat(maha["start_date"]),
                end_date=datetime.fromisoformat(maha["end_date"]),
            )
        )

    return kundli


async def run_vedic_with_provider(
    db: AsyncSession,
    birth_input: AstroBirthInput,
    *,
    transit_utc: datetime | None = None,
    customer_id: uuid.UUID | None = None,
    case_id: uuid.UUID | None = None,
    user_id: uuid.UUID | None = None,
) -> AstrologyModuleResult:
    """Compute Vedic Kundli and enrich with configured external Astrology API provider when enabled."""
    vedic_res = run_vedic_module(birth_input, transit_utc=transit_utc)
    configured_name = (settings.ASTROLOGY_PROVIDER or "local_astronomy").strip().lower()
    provider_obj = provider_registry.get_provider(configured_name)
    vedic_res.data["local_engine"] = {
        "name": vedic_res.engine_name,
        "version": vedic_res.engine_version,
        "requested_provider": configured_name,
    }

    if (
        configured_name not in ("local_astronomy", "swiss_ephemeris", "")
        and provider_obj is not None
        and provider_obj.is_configured()
    ):
        ext_data: dict[str, Any] = {"provider": configured_name}
        for key, feature in (
            ("planets", AstrologyFeature.PLANET_POSITIONS),
            ("astro_details", AstrologyFeature.NAKSHATRA),
            ("dasha", AstrologyFeature.DASHA),
            ("doshas", AstrologyFeature.DOSHAS),
            ("panchang", AstrologyFeature.PANCHANG),
        ):
            if not provider_obj.supports(feature):
                continue
            try:
                res = await provider_registry.execute_feature(
                    feature,
                    birth_input=birth_input,
                    db=db,
                    case_id=case_id,
                    user_id=user_id,
                    provider_override=configured_name,
                )
                ext_data[key] = res.get("normalized")
            except Exception as exc:
                ext_data[f"{key}_error"] = type(exc).__name__

        vedic_res.data["external_provider_data"] = ext_data
        if any(key in ext_data for key in ("planets", "astro_details", "dasha", "doshas")):
            vedic_res.data["external_enrichment_provider"] = configured_name
        if any(key.endswith("_error") for key in ext_data):
            vedic_res.warnings.append("Some external provider enrichments failed. Calculated positions use the recorded local engine.")
    elif configured_name not in ("local_astronomy", "swiss_ephemeris"):
        vedic_res.warnings.append("The configured external provider is unavailable. Calculated positions use the recorded local engine.")
    elif configured_name == "swiss_ephemeris" and vedic_res.engine_name != "pyswisseph":
        vedic_res.warnings.append("Swiss Ephemeris was requested but is unavailable. The recorded local astronomy engine was used.")

    return vedic_res


async def get_or_compute_cached_vedic(
    db: AsyncSession,
    *,
    birth_input: AstroBirthInput,
    customer_id: uuid.UUID | None = None,
    case_id: uuid.UUID | None = None,
    user_id: uuid.UUID | None = None,
    reference_utc: datetime | None = None,
) -> tuple[AstrologyModuleResult, bool]:
    """Return cached Vedic Kundli if valid for normalized birth input & settings, else compute & cache."""
    configured_name = (settings.ASTROLOGY_PROVIDER or "local_astronomy").strip().lower()
    cache_key = f"vedic:advanced-v3:{CALCULATION_REVISION}:{configured_name}:{astronomy_engine.engine_name}:{astronomy_engine.engine_version}:" + _hash_input(birth_input.model_dump(mode="json"))
    cached = (
        await db.execute(
            select(AstrologyCalculationCache).where(AstrologyCalculationCache.cache_key == cache_key)
        )
    ).scalar_one_or_none()
    if cached is not None:
        result = AstrologyModuleResult.model_validate(cached.normalized_result)
        chart = AstronomyChartResult.model_validate(result.data["chart"])
        when = reference_utc or datetime.now(UTC)
        result.data["vimshottari_dasha"], result.data["yogini_dasha"] = chart_dashas(chart, when)
        result.data["gochar"] = compute_gochar(chart, when)
        result.data["chart_views"] = build_chart_views(chart, result.data["gochar"])
        return result, True

    vedic_res = await run_vedic_with_provider(
        db,
        birth_input,
        transit_utc=reference_utc,
        customer_id=customer_id,
        case_id=case_id,
        user_id=user_id,
    )
    db.add(
        AstrologyCalculationCache(
            cache_key=cache_key,
            customer_id=customer_id,
            case_id=case_id,
            provider_name=vedic_res.engine_name,
            system_key=AstrologySystem.VEDIC.value,
            feature_key="kundli",
            calculation_settings=vedic_res.calculation_settings,
            location_timezone_data={
                "latitude": birth_input.latitude,
                "longitude": birth_input.longitude,
                "iana_timezone": birth_input.iana_timezone,
            },
            normalized_result=vedic_res.model_dump(mode="json"),
        )
    )
    await db.flush()
    return vedic_res, False


async def generate_kundli_for_case(
    db: AsyncSession,
    *,
    case_id: uuid.UUID,
    actor: User,
    ip_address: str | None = None,
) -> dict[str, Any]:
    """Generate and persist an immutable Janam Kundli for an assigned case (reusing valid cache)."""
    case = await ensure_case_access(db, case_id, actor)
    customer = await ensure_customer_access(db, case.customer_id, actor)
    birth_input = customer_to_birth_input(customer)

    vedic_res, cache_hit = await get_or_compute_cached_vedic(
        db, birth_input=birth_input, customer_id=customer.id, case_id=case.id, user_id=actor.id
    )
    from app.modules.vedic.attributes import infer_naam_rashi

    if isinstance(vedic_res.data.get("avakhada"), dict) and vedic_res.data["avakhada"].get("available"):
        vedic_res.data["avakhada"]["naam_rashi"] = infer_naam_rashi(customer.full_name)
    chart_obj = AstronomyChartResult.model_validate(vedic_res.data["chart"])
    run = await _create_calculation_run(
        db,
        actor=actor,
        birth_input=birth_input,
        chart=chart_obj,
        customer_id=customer.id,
        case_id=case.id,
    )
    kundli = await _persist_kundli_chart(
        db,
        run=run,
        vedic_result=vedic_res,
        customer_id=customer.id,
        case_id=case.id,
    )

    if case.case_status == CaseStatus.ASSIGNED:
        prev = case.case_status
        case.case_status = CaseStatus.ANALYSIS_IN_PROGRESS
        case.analysis_started_at = case.analysis_started_at or datetime.now(UTC)
        db.add(
            CaseStatusHistory(
                case_id=case.id,
                from_status=prev,
                to_status=CaseStatus.ANALYSIS_IN_PROGRESS,
                changed_by=actor.id,
                reason="Janam Kundli generated",
            )
        )

    await record_audit_log(
        db,
        actor_user_id=actor.id,
        action="astrology.kundli_generated",
        resource_type="customer_case",
        resource_id=case.id,
        ip_address=ip_address,
        details={"calculation_run_id": str(run.id), "run_version": run.run_version},
    )
    await db.commit()

    return {
        "calculation_run_id": str(run.id),
        "run_version": run.run_version,
        "kundli_chart_id": str(kundli.id),
        "case_id": str(case.id),
        "customer_id": str(customer.id),
        "cache_hit": cache_hit,
        "result": vedic_res.model_dump(mode="json"),
    }


async def generate_all_astrology_for_case(
    db: AsyncSession,
    *,
    case_id: uuid.UUID,
    actor: User,
    ip_address: str | None = None,
    reference_utc: datetime | None = None,
    dasha_year_days: float = 365.25,
    method_inputs: OptionalMethodInputs | None = None,
) -> dict[str, Any]:
    """Execute all applicable Astrology modules for a case independently."""
    case = await ensure_case_access(db, case_id, actor)
    customer = await ensure_customer_access(db, case.customer_id, actor)
    inputs = method_inputs or OptionalMethodInputs()
    birth_input = customer_to_birth_input(customer).model_copy(update={
        "dasha_year_days": dasha_year_days, "include_outer_planets": inputs.include_outer_planets,
    })

    base_chart = astronomy_engine.calculate_chart(birth_input)
    run = await _create_calculation_run(
        db,
        actor=actor,
        birth_input=birth_input,
        chart=base_chart,
        customer_id=customer.id,
        case_id=case.id,
    )

    cached_vedic_res, _ = await get_or_compute_cached_vedic(
        db, birth_input=birth_input, customer_id=customer.id, case_id=case.id, reference_utc=reference_utc,
    )
    from app.modules.vedic.attributes import infer_naam_rashi

    if isinstance(cached_vedic_res.data.get("avakhada"), dict) and cached_vedic_res.data["avakhada"].get("available"):
        cached_vedic_res.data["avakhada"]["naam_rashi"] = infer_naam_rashi(customer.full_name)

    module_runners: list[tuple[AstrologySystem, Any]] = [
        (AstrologySystem.VEDIC, lambda: cached_vedic_res),
        (AstrologySystem.KP, lambda: run_kp_module(birth_input, reference_utc=reference_utc)),
        (AstrologySystem.JAIMINI, lambda: run_jaimini_module(birth_input)),
        (AstrologySystem.LAL_KITAB, lambda: run_lal_kitab_module(birth_input)),
        (AstrologySystem.WESTERN, lambda: run_western_module(birth_input)),
        (
            AstrologySystem.CHINESE,
            lambda: run_chinese_bazi_module(birth_input, gender=customer.gender),
        ),
        (AstrologySystem.SIDDHANTA, lambda: run_siddhanta_module(birth_input)),
        (AstrologySystem.JATAK, lambda: run_jatak_module(birth_input)),
        (AstrologySystem.SAMHITA, lambda: run_samhita_module(birth_input)),
        (AstrologySystem.VARSHPHAL, lambda: run_varshphal_module(birth_input)),
        (
            AstrologySystem.NUMEROLOGY,
            lambda: run_numerology_module(
                full_name=customer.full_name, dob=customer.date_of_birth,
                business_name=inputs.business_name,
                target_date=reference_utc.astimezone(ZoneInfo(birth_input.iana_timezone)).date() if reference_utc else None,
            ),
        ),
        (
            AstrologySystem.PRASHNA,
            lambda: run_prashna_module(
                question_utc=case.created_at,
                latitude=birth_input.latitude,
                longitude=birth_input.longitude,
                iana_timezone=birth_input.iana_timezone,
                question=case.problem_summary,
            ),
        ),
        (AstrologySystem.NIMITTA, lambda: run_nimitta_module(omen_description=inputs.omen_description)),
        (AstrologySystem.SWAPNA, lambda: run_swapna_module(dream_description=inputs.dream_description)),
        (AstrologySystem.VASTU, lambda: run_vastu_module(
            property_direction=inputs.vastu.property_direction if inputs.vastu else None,
            room_placements=inputs.vastu.room_placements if inputs.vastu else None,
        )),
    ]
    if inputs.muhurat:
        muhurat_args = inputs.muhurat.model_dump()
        module_runners.append((AstrologySystem.MUHURAT, lambda: run_muhurat_module(**muhurat_args)))
    if inputs.kundli_milan:
        bride, groom = inputs.kundli_milan.bride, inputs.kundli_milan.groom
        module_runners.append((AstrologySystem.KUNDLI_MILAN, lambda: run_kundli_milan_module(bride, groom)))

    individual_results: dict[str, dict[str, Any]] = {}
    for system, runner in module_runners:
        try:
            mod_res: AstrologyModuleResult = runner()
        except Exception as exc:
            mod_res = AstrologyModuleResult(
                system=system,
                status=ModuleStatus.FAILED,
                engine_name="module-runner",
                engine_version="1.0.0",
                data={"error": str(exc)},
                warnings=[f"{system.value} calculation failed: {exc}"],
            )

        if system == AstrologySystem.VEDIC and mod_res.status in (
            ModuleStatus.COMPLETED,
            ModuleStatus.PARTIAL,
        ):
            await _persist_kundli_chart(
                db,
                run=run,
                vedic_result=mod_res,
                customer_id=customer.id,
                case_id=case.id,
            )

        db.add(
            IndividualAstrologyResult(
                calculation_run_id=run.id,
                case_id=case.id,
                customer_id=customer.id,
                astrology_system=system,
                module_status=mod_res.status,
                version=run.run_version,
                result_data=mod_res.data,
                warnings=mod_res.warnings,
                source_references=mod_res.source_references,
            )
        )
        individual_results[system.value] = mod_res.model_dump(mode="json")

    # Explicitly record Nadi as UNAVAILABLE (never fabricate manuscripts)
    nadi_res = AstrologyModuleResult(
        system=AstrologySystem.NADI,
        status=ModuleStatus.UNAVAILABLE,
        engine_name="nadi-interface",
        engine_version="1.0.0",
        data={
            "reason": "Nadi Astrology requires licensed palm-leaf manuscripts and qualified specialist lookup."
        },
        missing_inputs=["licensed_nadi_manuscript_and_thumb_impression"],
        source_references=[],
    )
    db.add(
        IndividualAstrologyResult(
            calculation_run_id=run.id,
            case_id=case.id,
            customer_id=customer.id,
            astrology_system=AstrologySystem.NADI,
            module_status=nadi_res.status,
            version=run.run_version,
            result_data=nadi_res.data,
            warnings=[],
            source_references=[],
        )
    )
    individual_results[AstrologySystem.NADI.value] = nadi_res.model_dump(mode="json")

    if case.case_status in (CaseStatus.ASSIGNED, CaseStatus.ANALYSIS_IN_PROGRESS):
        prev = case.case_status
        now = datetime.now(UTC)
        case.case_status = CaseStatus.ANALYSIS_COMPLETED
        case.analysis_started_at = case.analysis_started_at or now
        case.analysis_completed_at = now
        db.add(
            CaseStatusHistory(
                case_id=case.id,
                from_status=prev,
                to_status=CaseStatus.ANALYSIS_COMPLETED,
                changed_by=actor.id,
                reason="Executed all applicable Phase 2-3 astrology modules",
            )
        )

    await record_audit_log(
        db,
        actor_user_id=actor.id,
        action="astrology.all_modules_executed",
        resource_type="customer_case",
        resource_id=case.id,
        ip_address=ip_address,
        details={
            "calculation_run_id": str(run.id),
            "run_version": run.run_version,
            "systems_executed": sorted(individual_results.keys()),
        },
    )
    await db.commit()

    return {
        "calculation_run_id": str(run.id),
        "run_version": run.run_version,
        "case_id": str(case.id),
        "customer_id": str(customer.id),
        "birth_time_known": base_chart.birth_time_known,
        "individual_module_results": individual_results,
    }


async def get_case_astrology_results(
    db: AsyncSession,
    *,
    case_id: uuid.UUID,
    actor: User,
    calculation_run_id: uuid.UUID | None = None,
) -> dict[str, Any]:
    """Retrieve the latest versioned individual astrology results for an authorized case."""
    case = await ensure_case_access(db, case_id, actor)

    query = select(CalculationRun).where(CalculationRun.case_id == case.id)
    if calculation_run_id is not None:
        query = query.where(CalculationRun.id == calculation_run_id)
    latest_run = (
        await db.execute(
            query.order_by(CalculationRun.run_version.desc())
            .limit(1)
        )
    ).scalar_one_or_none()

    if latest_run is None:
        return {
            "case_id": str(case.id),
            "calculation_run_id": None,
            "run_version": 0,
            "individual_module_results": {},
        }

    rows = (
        (
            await db.execute(
                select(IndividualAstrologyResult)
                .where(IndividualAstrologyResult.calculation_run_id == latest_run.id)
                .order_by(IndividualAstrologyResult.astrology_system.asc())
            )
        )
        .scalars()
        .all()
    )

    return {
        "case_id": str(case.id),
        "calculation_run_id": str(latest_run.id),
        "run_version": latest_run.run_version,
        "engine_name": latest_run.engine_name,
        "engine_version": latest_run.engine_version,
        "calculation_settings": latest_run.calculation_settings,
        "input_hash": latest_run.input_hash,
        "birth_time_known": latest_run.birth_time_known,
        "is_invalidated": latest_run.is_invalidated,
        "invalidated_reason": latest_run.invalidated_reason,
        "individual_module_results": {
            row.astrology_system.value: {
                "system": row.astrology_system.value,
                "status": row.module_status.value,
                "version": row.version,
                "data": row.result_data,
                "warnings": row.warnings or [],
                "source_references": row.source_references or [],
                "created_at": row.created_at.isoformat(),
            }
            for row in rows
        },
    }


async def get_case_astrology_result_by_system(
    db: AsyncSession,
    *,
    case_id: uuid.UUID,
    system: AstrologySystem,
    actor: User,
) -> dict[str, Any]:
    """Retrieve the latest calculation result for a specific AstrologySystem on a case."""
    case = await ensure_case_access(db, case_id, actor)

    row = (
        await db.execute(
            select(IndividualAstrologyResult)
            .where(
                IndividualAstrologyResult.case_id == case.id,
                IndividualAstrologyResult.astrology_system == system,
            )
            .order_by(IndividualAstrologyResult.version.desc())
            .limit(1)
        )
    ).scalar_one_or_none()

    if row is None:
        raise NotFoundError(
            detail=f"No calculation result found for system '{system.value}' on this case",
            error_code="ASTROLOGY_RESULT_NOT_FOUND",
        )

    return {
        "case_id": str(case.id),
        "calculation_run_id": str(row.calculation_run_id),
        "system": row.astrology_system.value,
        "status": row.module_status.value,
        "version": row.version,
        "data": row.result_data,
        "warnings": row.warnings or [],
        "source_references": row.source_references or [],
        "created_at": row.created_at.isoformat(),
    }


async def run_direct_numerology(
    db: AsyncSession,
    payload: NumerologyRequest,
    actor: User,
) -> AstrologyModuleResult:
    """Resolve optional customer/case context and compute Numerology."""
    full_name = payload.full_name
    dob = payload.date_of_birth

    customer: Customer | None = None
    if payload.case_id is not None:
        case = await ensure_case_access(db, payload.case_id, actor)
        customer = await ensure_customer_access(db, case.customer_id, actor)
    elif payload.customer_id is not None:
        customer = await ensure_customer_access(db, payload.customer_id, actor)

    if customer is not None:
        full_name = full_name or customer.full_name
        dob = dob or customer.date_of_birth

    res = run_numerology_module(
        full_name=full_name,
        dob=dob,
        business_name=payload.business_name,
        alternative_names=payload.alternative_names,
        partner_name=payload.partner_name,
        partner_dob=payload.partner_dob,
        target_date=payload.target_date,
    )

    if payload.case_id is not None or payload.customer_id is not None:
        db.add(
            NumerologyReport(
                customer_id=customer.id if customer else None,
                case_id=payload.case_id,
                full_name=full_name or "Unknown",
                report_data=res.data,
            )
        )
        await db.commit()

    return res


async def run_direct_kundli_milan(
    db: AsyncSession,
    payload: KundliMilanRequest,
    actor: User,
) -> AstrologyModuleResult:
    """Compute Kundli Milan and persist report if linked to an authorized case."""
    from app.modules.kundli_milan.engine import run_kundli_milan_module

    if payload.case_id is not None:
        await ensure_case_access(db, payload.case_id, actor)

    res = run_kundli_milan_module(payload.bride, payload.groom)
    if payload.case_id is not None:
        db.add(
            CompatibilityReport(
                case_id=payload.case_id,
                total_score=res.data["total_score"],
                max_score=res.data["max_score"],
                report_data=res.data,
            )
        )
        await db.commit()

    return res


async def run_direct_transits(
    db: AsyncSession,
    payload: DirectAstrologyRequest,
    actor: User,
) -> dict[str, Any]:
    """Compute Gochar planetary transits relative to natal birth profile."""
    birth_input, _, case = await resolve_birth_input(db, payload, actor)
    natal_chart = astronomy_engine.calculate_chart(birth_input)
    gochar = compute_gochar(natal_chart, payload.target_datetime)

    if case is not None:
        db.add(
            TransitRecord(
                case_id=case.id,
                transit_datetime=datetime.fromisoformat(gochar["transit_datetime_utc"]),
                transit_data=gochar,
            )
        )
        await db.commit()

    return gochar


async def run_direct_sub_vedic(
    db: AsyncSession,
    payload: DirectAstrologyRequest,
    actor: User,
    kind: str,
) -> dict[str, Any]:
    """Compute specific Vedic sub-outputs (positions, vargas, dasha, yogas, doshas)."""
    birth_input, _, _ = await resolve_birth_input(db, payload, actor)
    vedic_input = birth_input.model_copy(
        update={
            "ayanamsa": (
                AyanamsaMode.LAHIRI
                if birth_input.ayanamsa == AyanamsaMode.TROPICAL
                else birth_input.ayanamsa
            )
        }
    )
    chart = astronomy_engine.calculate_chart(vedic_input)

    if kind == "planet_positions":
        return {
            "ayanamsa_mode": chart.ayanamsa_mode.value,
            "ayanamsa_value": chart.ayanamsa_value,
            "julian_day": chart.julian_day,
            "birth_time_known": chart.birth_time_known,
            "ascendant_longitude": chart.ascendant_longitude,
            "ascendant_rashi": chart.ascendant_rashi,
            "planetary_degrees": planetary_degrees(chart),
            "exact_birth_positions_available": chart.birth_time_known,
            "planets": {k: v.model_dump(mode="json") for k, v in chart.planets.items()} if chart.birth_time_known else {},
            "houses": [h.model_dump(mode="json") for h in chart.houses],
            "warnings": chart.warnings,
        }
    if kind == "divisional_charts":
        return {
            "birth_time_known": chart.birth_time_known,
            "shodashavarga": compute_shodashavarga(chart),
            "warnings": chart.warnings,
        }
    if kind == "dasha":
        vimshottari, yogini = chart_dashas(chart, payload.target_datetime)
        return {**vimshottari, "yogini_dasha": yogini}
    if kind in {"yogas", "doshas"}:
        combos = detect_yogas_and_doshas(chart)
        return {kind: combos[kind], "evaluations": [r for r in combos["evaluations"] if r["kind"] == kind[:-1]]}
    return {}
