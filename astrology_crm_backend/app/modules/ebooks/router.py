"""REST API routes for Configurable Packages, eBook Templates, Month-wise eBooks & Chapters."""

import uuid
from datetime import UTC, datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import require_any_staff, require_astrologer
from app.core.enums import EbookStatus
from app.core.exceptions import NotFoundError
from app.integrations.storage.service import object_storage
from app.modules.ebooks.models import EbookBook
from app.modules.ebooks.schemas import (
    ChapterPatchRequest,
    EbookGenerateRequest,
    EbookResponse,
    MonthlyChapterResponse,
    PackageCreate,
    PackagePatch,
    PackageResponse,
    TemplateCreate,
    TemplatePatch,
    TemplateResponse,
)
from app.modules.ebooks.service import (
    create_package_svc,
    create_template_svc,
    duplicate_template_svc,
    generate_ebook_svc,
    get_ebook_detail_svc,
    list_packages_svc,
    list_templates_svc,
    patch_chapter_svc,
    patch_package_svc,
    patch_template_svc,
    regenerate_chapter_svc,
)
from app.modules.users.models import User
from app.utils.access import customer_access_filter, ensure_customer_access

router = APIRouter(tags=["eBooks, Packages & Templates"])


@router.get("/packages", response_model=list[PackageResponse])
async def list_packages_endpoint(
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[PackageResponse]:
    return [PackageResponse.model_validate(x) for x in await list_packages_svc(db)]


@router.post("/packages", response_model=PackageResponse)
async def create_package_endpoint(
    payload: PackageCreate,
    current_user: Annotated[User, Depends(require_astrologer)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> PackageResponse:
    return PackageResponse.model_validate(await create_package_svc(db, payload))


@router.patch("/packages/{package_id}", response_model=PackageResponse)
async def patch_package_endpoint(
    package_id: uuid.UUID,
    payload: PackagePatch,
    current_user: Annotated[User, Depends(require_astrologer)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> PackageResponse:
    return PackageResponse.model_validate(await patch_package_svc(db, package_id, payload))


@router.get("/ebook-templates", response_model=list[TemplateResponse])
async def list_ebook_templates_endpoint(
    current_user: Annotated[User, Depends(require_astrologer)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[TemplateResponse]:
    return [TemplateResponse.model_validate(x) for x in await list_templates_svc(db)]


@router.post("/ebook-templates", response_model=TemplateResponse)
async def create_ebook_template_endpoint(
    payload: TemplateCreate,
    current_user: Annotated[User, Depends(require_astrologer)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> TemplateResponse:
    return TemplateResponse.model_validate(await create_template_svc(db, payload))


@router.patch("/ebook-templates/{template_id}", response_model=TemplateResponse)
async def patch_ebook_template_endpoint(
    template_id: uuid.UUID,
    payload: TemplatePatch,
    current_user: Annotated[User, Depends(require_astrologer)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> TemplateResponse:
    return TemplateResponse.model_validate(await patch_template_svc(db, template_id, payload))


@router.post("/ebook-templates/{template_id}/duplicate", response_model=TemplateResponse)
async def duplicate_ebook_template_endpoint(
    template_id: uuid.UUID,
    current_user: Annotated[User, Depends(require_astrologer)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> TemplateResponse:
    return TemplateResponse.model_validate(await duplicate_template_svc(db, template_id))


@router.post("/ebooks/generate")
async def generate_ebook_endpoint(
    payload: EbookGenerateRequest,
    current_user: Annotated[User, Depends(require_astrologer)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    ebook, chapters = await generate_ebook_svc(db, payload=payload, actor=current_user)
    return {
        "ebook": EbookResponse.model_validate(ebook).model_dump(mode="json"),
        "chapters": [MonthlyChapterResponse.model_validate(c).model_dump(mode="json") for c in chapters],
    }


@router.get("/ebooks")
async def list_ebooks_endpoint(
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    from app.modules.customers.models import Customer

    stmt = (
        select(EbookBook)
        .join(Customer, Customer.id == EbookBook.customer_id)
        .where(Customer.is_deleted.is_(False), customer_access_filter(current_user))
        .order_by(EbookBook.created_at.desc())
        .limit(50)
    )
    rows = (await db.execute(stmt)).scalars().all()
    return {"count": len(rows), "ebooks": [EbookResponse.model_validate(r).model_dump(mode="json") for r in rows]}


@router.get("/ebooks/{ebook_id}")
async def get_ebook_detail_endpoint(
    ebook_id: uuid.UUID,
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    ebook, chapters = await get_ebook_detail_svc(db, ebook_id)
    await ensure_customer_access(db, ebook.customer_id, current_user)
    return {
        "ebook": EbookResponse.model_validate(ebook).model_dump(mode="json"),
        "chapters": [MonthlyChapterResponse.model_validate(c).model_dump(mode="json") for c in chapters],
    }


@router.patch("/ebooks/{ebook_id}/chapters/{chapter_id}", response_model=MonthlyChapterResponse)
async def patch_ebook_chapter_endpoint(
    ebook_id: uuid.UUID,
    chapter_id: uuid.UUID,
    payload: ChapterPatchRequest,
    current_user: Annotated[User, Depends(require_astrologer)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> MonthlyChapterResponse:
    ch = await patch_chapter_svc(db, ebook_id=ebook_id, chapter_id=chapter_id, payload=payload, actor=current_user)
    return MonthlyChapterResponse.model_validate(ch)


@router.post("/ebooks/{ebook_id}/chapters/{chapter_id}/regenerate", response_model=MonthlyChapterResponse)
async def regenerate_ebook_chapter_endpoint(
    ebook_id: uuid.UUID,
    chapter_id: uuid.UUID,
    current_user: Annotated[User, Depends(require_astrologer)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> MonthlyChapterResponse:
    ch = await regenerate_chapter_svc(db, ebook_id=ebook_id, chapter_id=chapter_id, actor=current_user)
    return MonthlyChapterResponse.model_validate(ch)


@router.post("/ebooks/{ebook_id}/approve", response_model=EbookResponse)
async def approve_ebook_endpoint(
    ebook_id: uuid.UUID,
    current_user: Annotated[User, Depends(require_astrologer)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> EbookResponse:
    ebook, _ = await get_ebook_detail_svc(db, ebook_id)
    ebook.status = EbookStatus.APPROVED
    ebook.approved_by = current_user.id
    ebook.approved_at = datetime.now(UTC)
    await db.commit()
    await db.refresh(ebook)
    return EbookResponse.model_validate(ebook)


@router.get("/ebooks/{ebook_id}/download")
async def download_ebook_pdf_endpoint(
    ebook_id: uuid.UUID,
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
    preview: bool = False,
) -> Response:
    ebook, _ = await get_ebook_detail_svc(db, ebook_id)
    await ensure_customer_access(db, ebook.customer_id, current_user)
    key = ebook.preview_pdf_key if preview else ebook.final_pdf_key
    if not key:
        raise NotFoundError(detail="PDF artifact not found", error_code="EBOOK_PDF_NOT_FOUND")
    pdf_bytes = object_storage.read_bytes(key)
    fname = f"{ebook.ebook_code}{'-PREVIEW' if preview else ''}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{fname}"'},
    )
