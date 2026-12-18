"""REST API routes for generating, listing, regenerating, and downloading PDF Reports."""

import uuid
from datetime import date
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import require_any_staff, require_astrologer
from app.core.enums import UserRole
from app.core.exceptions import AuthorizationError, NotFoundError
from app.integrations.storage.service import object_storage
from app.modules.reports.models import CustomerReport, ReportVersion
from app.modules.reports.service import (
    generate_case_pdf_report,
    generate_personalized_book,
    get_latest_case_report,
    get_report_by_id_and_versions,
    list_case_reports,
    regenerate_existing_report,
)
from app.modules.users.models import User
from app.utils.access import ensure_case_access

router = APIRouter(tags=["Consultation & Kundli PDF Reports"])


class GenerateReportRequest(BaseModel):
    language: str | None = Field(default=None, pattern="^(en|hi|hinglish|english|hindi)$")
    draft_preview: bool = False
    template_key: str | None = None


class GenerateBookRequest(BaseModel):
    start_date: date = Field(ge=date(1900, 1, 1), le=date(2199, 12, 31))
    duration_months: Literal[3, 6, 12]
    analysis_id: uuid.UUID | None = None
    advanced: bool = False
    language: Literal["hi", "hinglish", "en"] | None = None


def _serialize_report(r: CustomerReport) -> dict[str, Any]:
    return {
        "id": str(r.id),
        "case_id": str(r.case_id),
        "customer_id": str(r.customer_id),
        "combined_analysis_id": str(r.combined_analysis_id) if r.combined_analysis_id else None,
        "life_analysis_run_id": str(r.life_analysis_run_id) if r.life_analysis_run_id else None,
        "report_number": r.report_number,
        "report_type": r.report_type,
        "template_key": r.template_key,
        "version": r.version,
        "language": r.language,
        "file_name": r.file_name,
        "file_size_bytes": r.file_size_bytes,
        "sha256_checksum": r.sha256_checksum,
        "is_approved_snapshot": r.is_approved_snapshot,
        "download_url": f"/api/v1/reports/{r.id}/download",
        "created_at": r.created_at.isoformat(),
    }


@router.get("/reports/templates")
async def list_report_templates_endpoint(
    current_user: Annotated[User, Depends(require_any_staff)],
) -> dict[str, Any]:
    """List available Kundli & Sampoorna Jeevan Vishleshan PDF templates, chart styles, and languages."""
    return {
        "templates": [
            {
                "report_type": "basic_kundli",
                "template_key": "basic_kundli",
                "name": "Basic Janam Kundli Report",
                "expected_pages": "5-10 pages",
                "includes": ["Cover", "Birth & Panchang", "D1 North/South/East/Western", "D9 Navamsa", "9 Grahas", "12 Bhavas", "Dasha", "Shadbala & Ashtakavarga", "Yog & Dosh"],
            },
            {
                "report_type": "complete_life_report",
                "template_key": "complete_life_report",
                "name": "Sampoorna Jeevan Vishleshan (Complete Life Analysis & Remedies)",
                "expected_pages": "22-45 pages",
                "includes": ["All 40 Sections", "Divisional D1/D2/D4/D7/D9/D10/D24", "Past/Present/Future", "8 Life Areas", "19 Systems", "Numerology & Lo Shu", "Q&A", "Approved Remedies", "Action Plans"],
            },
        ],
        "supported_languages": ["hi", "hinglish", "en"],
        "chart_formats": ["north_indian", "south_indian", "east_indian", "western_circular"],
    }


@router.post("/cases/{case_id}/generate-report")
async def generate_report_endpoint(
    case_id: uuid.UUID,
    request: Request,
    current_user: Annotated[User, Depends(require_astrologer)],
    db: Annotated[AsyncSession, Depends(get_db)],
    payload: GenerateReportRequest | None = None,
) -> dict[str, Any]:
    """Generate an approved PDF consultation report (legacy & complete compatibility)."""
    req = payload or GenerateReportRequest()
    client_ip = request.client.host if request.client else None
    report = await generate_case_pdf_report(
        db,
        case_id=case_id,
        actor=current_user,
        language=req.language,
        report_type="consultation_summary",
        template_key=req.template_key,
        draft_preview=req.draft_preview,
        ip_address=client_ip,
    )
    return _serialize_report(report)


@router.post("/cases/{case_id}/generate-kundli-report")
async def generate_kundli_report_endpoint(
    case_id: uuid.UUID,
    request: Request,
    current_user: Annotated[User, Depends(require_astrologer)],
    db: Annotated[AsyncSession, Depends(get_db)],
    payload: GenerateReportRequest | None = None,
) -> dict[str, Any]:
    """Generate Report Type 1: Basic Janam Kundli PDF (D1, D9, Panchang, Dasha, Yog/Dosh)."""
    req = payload or GenerateReportRequest()
    client_ip = request.client.host if request.client else None
    report = await generate_case_pdf_report(
        db,
        case_id=case_id,
        actor=current_user,
        language=req.language,
        report_type="basic_kundli",
        template_key=req.template_key or "basic_kundli",
        draft_preview=req.draft_preview,
        ip_address=client_ip,
    )
    return _serialize_report(report)


@router.post("/cases/{case_id}/generate-life-report")
async def generate_life_report_endpoint(
    case_id: uuid.UUID,
    request: Request,
    current_user: Annotated[User, Depends(require_astrologer)],
    db: Annotated[AsyncSession, Depends(get_db)],
    payload: GenerateReportRequest | None = None,
) -> dict[str, Any]:
    """Generate Report Type 2: Sampoorna Jeevan Vishleshan Complete Life Analysis PDF (22-45 pages)."""
    req = payload or GenerateReportRequest()
    client_ip = request.client.host if request.client else None
    report = await generate_case_pdf_report(
        db,
        case_id=case_id,
        actor=current_user,
        language=req.language,
        report_type="complete_life_report",
        template_key=req.template_key or "complete_life_report",
        draft_preview=req.draft_preview,
        ip_address=client_ip,
    )
    return _serialize_report(report)


@router.post("/cases/{case_id}/books/generate")
async def generate_book_endpoint(
    case_id: uuid.UUID,
    payload: GenerateBookRequest,
    current_user: Annotated[User, Depends(require_astrologer)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """Publish an A5 book from the selected approved life-analysis snapshot."""
    book = await generate_personalized_book(db, case_id=case_id, actor=current_user, **payload.model_dump())
    return {**_serialize_report(book), "download_url": f"/api/v1/books/{book.id}/download"}


@router.get("/cases/{case_id}/report")
async def get_case_report_endpoint(
    case_id: uuid.UUID,
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """Retrieve latest approved consultation report metadata for Telecaller or assigned Astrologer."""
    report = await get_latest_case_report(db, case_id=case_id, actor=current_user)
    return _serialize_report(report)


@router.get("/cases/{case_id}/reports")
async def list_case_reports_endpoint(
    case_id: uuid.UUID,
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """List all accessible generated PDF reports for a case."""
    rows = await list_case_reports(db, case_id=case_id, actor=current_user)
    return {
        "case_id": str(case_id),
        "count": len(rows),
        "reports": [_serialize_report(r) for r in rows],
    }


@router.get("/reports/{report_id}")
async def get_report_detail_endpoint(
    report_id: uuid.UUID,
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """Retrieve report metadata and immutable version history."""
    report, versions = await get_report_by_id_and_versions(
        db, report_id=report_id, actor=current_user
    )
    return {
        **_serialize_report(report),
        "versions": [
            {
                "id": str(v.id),
                "version_number": v.version_number,
                "renderer": v.renderer,
                "file_name": v.file_name,
                "file_size_bytes": v.file_size_bytes,
                "sha256_checksum": v.sha256_checksum,
                "created_at": v.created_at.isoformat(),
            }
            for v in versions
        ],
    }


@router.post("/reports/{report_id}/regenerate")
async def regenerate_report_endpoint(
    report_id: uuid.UUID,
    request: Request,
    current_user: Annotated[User, Depends(require_astrologer)],
    db: Annotated[AsyncSession, Depends(get_db)],
    payload: GenerateReportRequest | None = None,
) -> dict[str, Any]:
    """Regenerate an existing report as a new immutable version (Astrologer only)."""
    req = payload or GenerateReportRequest()
    client_ip = request.client.host if request.client else None
    report = await regenerate_existing_report(
        db,
        report_id=report_id,
        actor=current_user,
        language=req.language,
        draft_preview=req.draft_preview if payload is not None else None,
        ip_address=client_ip,
    )
    return _serialize_report(report)


@router.get("/reports/{report_id}/download")
async def download_report_endpoint(
    report_id: uuid.UUID,
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> Response:
    """Authorized private download of a consultation/Kundli PDF report."""
    report = (
        await db.execute(select(CustomerReport).where(CustomerReport.id == report_id))
    ).scalar_one_or_none()
    if report is None:
        raise NotFoundError(detail="Report not found", error_code="REPORT_NOT_FOUND")
    await ensure_case_access(db, report.case_id, current_user)
    if current_user.role != UserRole.ASTROLOGER:
        current_snapshot = (
            await db.execute(
                select(ReportVersion.is_approved_snapshot)
                .where(
                    ReportVersion.report_id == report.id,
                    ReportVersion.version_number == report.version,
                    ReportVersion.storage_key == report.storage_key,
                )
                .order_by(ReportVersion.is_approved_snapshot.asc())
                .limit(1)
            )
        ).scalar_one_or_none()
        if not report.is_approved_snapshot or current_snapshot is False:
            raise AuthorizationError(
                detail="Telecallers cannot download unapproved draft PDF previews",
                error_code="APPROVED_REPORT_ONLY",
            )
    pdf_bytes = object_storage.read_bytes(report.storage_key)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{report.file_name}"',
            "Cache-Control": "private, no-store",
        },
    )


@router.get("/books/{book_id}/download")
async def download_book_endpoint(
    book_id: uuid.UUID,
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> Response:
    book, _ = await get_report_by_id_and_versions(db, report_id=book_id, actor=current_user)
    if book.report_type != "personalized_book" or not book.is_approved_snapshot:
        raise NotFoundError(detail="Approved book not found", error_code="BOOK_NOT_FOUND")
    return await download_report_endpoint(report_id=book_id, current_user=current_user, db=db)
