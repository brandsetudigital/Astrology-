"""Services for Packages, Templates, Month-wise eBook generation, Chapter editing & PDF rendering."""

import uuid
from datetime import UTC, date, datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import EbookStatus
from app.core.exceptions import NotFoundError
from app.integrations.storage.service import object_storage
from app.modules.customers.models import Customer
from app.modules.ebooks.models import EbookBook, EbookPackage, EbookTemplate, MonthlyChapter
from app.modules.ebooks.monthly_engine import add_months_exact, generate_monthly_chapters_data
from app.modules.ebooks.pdf_builder import render_ebook_pdf_bytes
from app.modules.ebooks.schemas import (
    ChapterPatchRequest,
    EbookGenerateRequest,
    PackageCreate,
    PackagePatch,
    TemplateCreate,
    TemplatePatch,
)
from app.modules.remedies.service import SEED_REMEDIES, get_remedy_localized_fields
from app.modules.users.models import User
from app.modules.vedic.service import customer_to_birth_input, run_vedic_with_provider
from app.utils.access import ensure_customer_access

DEFAULT_PACKAGES = [
    {
        "code": "3M",
        "name": "Three Months Report",
        "description": "Basic Kundali Analysis, Personality, Current Dasha, Upcoming 3 Months Gochar, 3 Distinct Monthly Chapters & Traditional Remedies.",
        "duration_months": 3,
        "price_inr": 499.0,
        "discount_percent": 0.0,
        "included_sections": ["Kundali D1/D9", "Personality", "Current Dasha", "3-Month Gochar", "3 Monthly Chapters", "Career & Finance", "Relationships", "Remedies"],
        "default_template_key": "royal_gold",
        "target_pages": "20-30 pages",
        "sort_order": 1,
    },
    {
        "code": "6M",
        "name": "Six Months Report",
        "description": "Detailed Kundali & Planetary Analysis, Mahadasha/Antardasha, 6 Months Gochar, 6 Monthly Chapters, Career/Business/Marriage & Action Plan.",
        "duration_months": 6,
        "price_inr": 999.0,
        "discount_percent": 0.0,
        "included_sections": ["Detailed Kundali", "D1/D9/D10", "Dasha & Gochar", "6 Monthly Chapters", "Career & Business", "Wealth & Finance", "Marriage & Family", "Remedies & Action Plan"],
        "default_template_key": "cosmic_purple",
        "target_pages": "40-60 pages",
        "sort_order": 2,
    },
    {
        "code": "12M",
        "name": "One Year Report",
        "description": "Complete Personalized Kundali, Divisional Charts, Shadbala, 12 Months Gochar, 12 Individual Monthly Chapters & Yearly Action Plan.",
        "duration_months": 12,
        "price_inr": 1999.0,
        "discount_percent": 0.0,
        "included_sections": ["Complete Kundali", "Shadbala & Ashtakavarga", "Divisional Charts", "12 Monthly Chapters", "Significant Dates", "Career & Wealth", "Marriage & Family", "Spiritual Growth", "Yearly Action Plan"],
        "default_template_key": "vedic_classic",
        "target_pages": "70-100 pages",
        "sort_order": 3,
    },
]

DEFAULT_TEMPLATES = [
    {
        "template_key": "royal_gold",
        "name": "Royal Gold",
        "description": "Midnight Navy & Premium Gold sacred classical SaaS layout.",
        "theme_key": "royal_gold",
        "primary_color": "#0B1026",
        "accent_color": "#D4AF37",
        "is_default": True,
    },
    {
        "template_key": "cosmic_purple",
        "name": "Cosmic Purple",
        "description": "Royal Purple & Celestial Gold modern Vedic consultation design.",
        "theme_key": "cosmic_purple",
        "primary_color": "#321B69",
        "accent_color": "#D4AF37",
        "is_default": False,
    },
    {
        "template_key": "vedic_classic",
        "name": "Vedic Classic",
        "description": "Traditional manuscript Crimson & Saffron on Warm Ivory.",
        "theme_key": "vedic_classic",
        "primary_color": "#7C2D12",
        "accent_color": "#B8860B",
        "is_default": False,
    },
    {
        "template_key": "premium_midnight",
        "name": "Premium Midnight",
        "description": "Cosmic Blue & Starlight Teal clean contemporary report layout.",
        "theme_key": "premium_midnight",
        "primary_color": "#0F172A",
        "accent_color": "#38BDF8",
        "is_default": False,
    },
    {
        "template_key": "modern_minimalist",
        "name": "Modern Minimalist",
        "description": "Slate editorial typography with minimalist geometric framing.",
        "theme_key": "modern_minimalist",
        "primary_color": "#1E293B",
        "accent_color": "#94A3B8",
        "is_default": False,
    },
]


async def ensure_default_catalog(db: AsyncSession) -> None:
    """Seed default 3M/6M/12M packages & 5 design templates idempotently."""
    existing_codes = set((await db.execute(select(EbookPackage.code))).scalars().all())
    for pkg in DEFAULT_PACKAGES:
        if pkg["code"] not in existing_codes:
            db.add(EbookPackage(**pkg))

    existing_keys = set((await db.execute(select(EbookTemplate.template_key))).scalars().all())
    for tpl in DEFAULT_TEMPLATES:
        if tpl["template_key"] not in existing_keys:
            db.add(
                EbookTemplate(
                    **tpl,
                    sections_config=["cover", "toc", "kundli_charts", "planets", "dasha", "monthly_chapters", "remedies", "disclaimer"],
                )
            )
    await db.commit()


async def list_packages_svc(db: AsyncSession, *, active_only: bool = False) -> list[EbookPackage]:
    await ensure_default_catalog(db)
    stmt = select(EbookPackage).order_by(EbookPackage.sort_order.asc())
    if active_only:
        stmt = stmt.where(EbookPackage.is_active.is_(True))
    return list((await db.execute(stmt)).scalars().all())


async def create_package_svc(db: AsyncSession, payload: PackageCreate) -> EbookPackage:
    await ensure_default_catalog(db)
    pkg = EbookPackage(**payload.model_dump())
    db.add(pkg)
    await db.commit()
    await db.refresh(pkg)
    return pkg


async def patch_package_svc(db: AsyncSession, package_id: uuid.UUID, payload: PackagePatch) -> EbookPackage:
    pkg = (await db.execute(select(EbookPackage).where(EbookPackage.id == package_id))).scalar_one_or_none()
    if not pkg:
        raise NotFoundError(detail="Package not found", error_code="PACKAGE_NOT_FOUND")
    for k, v in payload.model_dump(exclude_none=True).items():
        setattr(pkg, k, v)
    await db.commit()
    await db.refresh(pkg)
    return pkg


async def list_templates_svc(db: AsyncSession, *, active_only: bool = False) -> list[EbookTemplate]:
    await ensure_default_catalog(db)
    stmt = select(EbookTemplate).order_by(EbookTemplate.is_default.desc(), EbookTemplate.name.asc())
    if active_only:
        stmt = stmt.where(EbookTemplate.is_active.is_(True))
    return list((await db.execute(stmt)).scalars().all())


async def create_template_svc(db: AsyncSession, payload: TemplateCreate) -> EbookTemplate:
    await ensure_default_catalog(db)
    if payload.is_default:
        all_t = (await db.execute(select(EbookTemplate))).scalars().all()
        for t in all_t:
            t.is_default = False
    tpl = EbookTemplate(**payload.model_dump())
    db.add(tpl)
    await db.commit()
    await db.refresh(tpl)
    return tpl


async def patch_template_svc(db: AsyncSession, template_id: uuid.UUID, payload: TemplatePatch) -> EbookTemplate:
    tpl = (await db.execute(select(EbookTemplate).where(EbookTemplate.id == template_id))).scalar_one_or_none()
    if not tpl:
        raise NotFoundError(detail="Template not found", error_code="TEMPLATE_NOT_FOUND")
    if payload.is_default:
        all_t = (await db.execute(select(EbookTemplate))).scalars().all()
        for t in all_t:
            t.is_default = False
    for k, v in payload.model_dump(exclude_none=True).items():
        setattr(tpl, k, v)
    await db.commit()
    await db.refresh(tpl)
    return tpl


async def duplicate_template_svc(db: AsyncSession, template_id: uuid.UUID) -> EbookTemplate:
    src = (await db.execute(select(EbookTemplate).where(EbookTemplate.id == template_id))).scalar_one_or_none()
    if not src:
        raise NotFoundError(detail="Template not found", error_code="TEMPLATE_NOT_FOUND")
    copy_key = f"{src.template_key}_copy_{uuid.uuid4().hex[:4]}"
    clone = EbookTemplate(
        template_key=copy_key,
        name=f"{src.name} (Copy)",
        description=src.description,
        theme_key=src.theme_key,
        primary_color=src.primary_color,
        accent_color=src.accent_color,
        font_family=src.font_family,
        logo_url=src.logo_url,
        header_text=src.header_text,
        footer_text=src.footer_text,
        sections_config=list(src.sections_config or []),
        is_default=False,
        is_active=True,
    )
    db.add(clone)
    await db.commit()
    await db.refresh(clone)
    return clone


async def _render_and_store_ebook_pdfs(
    db: AsyncSession,
    *,
    ebook: EbookBook,
    customer: Customer,
    vedic_data: dict[str, Any],
    chapters: list[MonthlyChapter],
) -> None:
    lang = ebook.language
    loc_rems = [
        get_remedy_localized_fields(r["remedy_code"], lang) | {"remedy_name": get_remedy_localized_fields(r["remedy_code"], lang).get("remedy_name", r["remedy_name"]), "traditional_purpose": get_remedy_localized_fields(r["remedy_code"], lang).get("traditional_purpose", r["traditional_purpose"]), "instructions": get_remedy_localized_fields(r["remedy_code"], lang).get("instructions", r["instructions"]), "precautions": get_remedy_localized_fields(r["remedy_code"], lang).get("precautions", r["precautions"])}
        for r in SEED_REMEDIES[:4]
    ]
    preview_bytes = render_ebook_pdf_bytes(
        ebook=ebook,
        customer=customer,
        vedic_data=vedic_data,
        chapters=chapters,
        remedies=loc_rems,
        is_watermarked_preview=True,
    )
    final_bytes = render_ebook_pdf_bytes(
        ebook=ebook,
        customer=customer,
        vedic_data=vedic_data,
        chapters=chapters,
        remedies=loc_rems,
        is_watermarked_preview=False,
    )
    prev_key = f"ebooks/{customer.id}/{ebook.ebook_code}-PREVIEW.pdf"
    fin_key = f"ebooks/{customer.id}/{ebook.ebook_code}-FINAL.pdf"
    object_storage.save_bytes(prev_key, preview_bytes, content_type="application/pdf")
    object_storage.save_bytes(fin_key, final_bytes, content_type="application/pdf")
    ebook.preview_pdf_key = prev_key
    ebook.final_pdf_key = fin_key
    ebook.final_pdf_size_bytes = len(final_bytes)


async def generate_ebook_svc(
    db: AsyncSession,
    *,
    payload: EbookGenerateRequest,
    actor: User | None,
    bypass_access: bool = False,
) -> tuple[EbookBook, list[MonthlyChapter]]:
    """Generate a personalized multi-chapter eBook + preview & final PDFs."""
    await ensure_default_catalog(db)
    if bypass_access or actor is None:
        customer = (await db.execute(select(Customer).where(Customer.id == payload.customer_id))).scalar_one_or_none()
        if not customer:
            raise NotFoundError(detail="Customer not found", error_code="CUSTOMER_NOT_FOUND")
    else:
        customer = await ensure_customer_access(db, payload.customer_id, actor)

    pkg = None
    if payload.package_code:
        pkg = (await db.execute(select(EbookPackage).where(EbookPackage.code == payload.package_code))).scalar_one_or_none()
    duration = payload.duration_months or (pkg.duration_months if pkg else 3)
    start_dt = payload.start_date or date.today()
    end_dt = max(start_dt, add_months_exact(start_dt, duration) - timedelta(days=1))

    tpl = (await db.execute(select(EbookTemplate).where(EbookTemplate.template_key == payload.design_theme))).scalar_one_or_none()

    birth_input = customer_to_birth_input(customer)
    vedic_mod = await run_vedic_with_provider(
        db,
        birth_input,
        customer_id=customer.id,
        case_id=payload.case_id,
        user_id=actor.id if actor else None,
    )
    vedic_data = vedic_mod.data or {}

    chapters_raw = generate_monthly_chapters_data(
        birth_input=birth_input,
        start_date=start_dt,
        duration_months=duration,
        language=payload.language,
        selected_topics=payload.selected_topics,
    )

    ebook_code = f"EBK-{datetime.now(UTC).strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"
    ebook = EbookBook(
        ebook_code=ebook_code,
        customer_id=customer.id,
        case_id=payload.case_id,
        package_id=pkg.id if pkg else None,
        template_id=tpl.id if tpl else None,
        title=payload.title,
        language=payload.language,
        duration_months=duration,
        start_date=start_dt,
        end_date=end_dt,
        design_theme=payload.design_theme,
        selected_topics=payload.selected_topics,
        astrologer_name=payload.astrologer_name or (actor.full_name if actor else "ideologyby_osho Astrologer"),
        custom_intro=payload.custom_intro,
        custom_conclusion=payload.custom_conclusion,
        status=EbookStatus.READY,
        progress_percent=100,
        created_by=actor.id if actor else None,
    )
    db.add(ebook)
    await db.flush()

    chapter_rows: list[MonthlyChapter] = []
    for ch in chapters_raw:
        row = MonthlyChapter(ebook_id=ebook.id, **ch)
        db.add(row)
        chapter_rows.append(row)
    await db.flush()

    await _render_and_store_ebook_pdfs(db, ebook=ebook, customer=customer, vedic_data=vedic_data, chapters=chapter_rows)
    await db.commit()
    await db.refresh(ebook)
    return ebook, chapter_rows


async def get_ebook_detail_svc(db: AsyncSession, ebook_id: uuid.UUID) -> tuple[EbookBook, list[MonthlyChapter]]:
    ebook = (await db.execute(select(EbookBook).where(EbookBook.id == ebook_id))).scalar_one_or_none()
    if not ebook:
        raise NotFoundError(detail="eBook not found", error_code="EBOOK_NOT_FOUND")
    chapters = list(
        (
            await db.execute(
                select(MonthlyChapter).where(MonthlyChapter.ebook_id == ebook.id).order_by(MonthlyChapter.month_index.asc())
            )
        )
        .scalars()
        .all()
    )
    return ebook, chapters


async def patch_chapter_svc(
    db: AsyncSession,
    *,
    ebook_id: uuid.UUID,
    chapter_id: uuid.UUID,
    payload: ChapterPatchRequest,
    actor: User,
) -> MonthlyChapter:
    ebook, chapters = await get_ebook_detail_svc(db, ebook_id)
    ch = next((c for c in chapters if c.id == chapter_id), None)
    if not ch:
        raise NotFoundError(detail="Chapter not found", error_code="CHAPTER_NOT_FOUND")
    for k, v in payload.model_dump(exclude_none=True).items():
        setattr(ch, k, v)
    ch.is_edited = True
    ch.edited_by = actor.id
    await db.flush()

    customer = (await db.execute(select(Customer).where(Customer.id == ebook.customer_id))).scalar_one()
    birth_input = customer_to_birth_input(customer)
    vedic_mod = await run_vedic_with_provider(db, birth_input, customer_id=customer.id, user_id=actor.id)
    await _render_and_store_ebook_pdfs(db, ebook=ebook, customer=customer, vedic_data=vedic_mod.data or {}, chapters=chapters)
    await db.commit()
    await db.refresh(ch)
    return ch


async def regenerate_chapter_svc(
    db: AsyncSession,
    *,
    ebook_id: uuid.UUID,
    chapter_id: uuid.UUID,
    actor: User,
) -> MonthlyChapter:
    ebook, chapters = await get_ebook_detail_svc(db, ebook_id)
    ch = next((c for c in chapters if c.id == chapter_id), None)
    if not ch:
        raise NotFoundError(detail="Chapter not found", error_code="CHAPTER_NOT_FOUND")
    customer = (await db.execute(select(Customer).where(Customer.id == ebook.customer_id))).scalar_one()
    birth_input = customer_to_birth_input(customer)
    recomputed = generate_monthly_chapters_data(
        birth_input=birth_input,
        start_date=ebook.start_date,
        duration_months=ebook.duration_months,
        language=ebook.language,
        selected_topics=ebook.selected_topics,
    )
    fresh = next((item for item in recomputed if item["month_index"] == ch.month_index), None)
    if fresh:
        for k, v in fresh.items():
            if k not in ("month_index", "month_label", "start_date", "end_date"):
                setattr(ch, k, v)
        ch.is_edited = False
        ch.edited_by = actor.id
    vedic_mod = await run_vedic_with_provider(db, birth_input, customer_id=customer.id, user_id=actor.id)
    await _render_and_store_ebook_pdfs(db, ebook=ebook, customer=customer, vedic_data=vedic_mod.data or {}, chapters=chapters)
    await db.commit()
    await db.refresh(ch)
    return ch
