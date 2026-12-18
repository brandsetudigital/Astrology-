"""Read-only report preview calculations using the local Vedic engine."""

from calendar import monthrange
from datetime import UTC, date, datetime, time, timedelta
from typing import Annotated, Literal
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.core.database import get_db
from app.core.dependencies import require_astrologer
from app.core.enums import ConsentType
from app.core.exceptions import AuthorizationError, ValidationError
from app.engines.astronomy import astronomy_engine
from app.engines.astronomy.schemas import AstroBirthInput
from app.modules.customers.service import has_active_consent
from app.modules.users.models import User
from app.modules.vedic.engine import compute_gochar, compute_vimshottari_dasha
from app.modules.vedic.service import customer_to_birth_input
from app.utils.access import ensure_customer_access

router = APIRouter(prefix="/ebook-previews", tags=["eBook Previews"])
PREVIEW_RULE_VERSION = "1"


class PreviewRequest(BaseModel):
    customer_id: UUID
    start_date: date
    months: Literal[3, 6, 12]


class TransitSnapshot(BaseModel):
    planet: str
    sign: str
    house_from_moon: int | None = None
    retrograde: bool


class MonthlyPreview(BaseModel):
    starts_on: date
    ends_on: date
    sampled_at_utc: datetime
    mahadasha: str | None
    antardasha: str | None
    transits: list[TransitSnapshot]


class EbookPreview(BaseModel):
    starts_on: date
    ends_on: date
    engine_name: str
    engine_version: str
    rule_version: str
    warnings: list[str]
    chapters: list[MonthlyPreview]


def month_boundary(start: date, offset: int) -> date:
    month_index = start.year * 12 + start.month - 1 + offset
    year, month_index = divmod(month_index, 12)
    month = month_index + 1
    return date(year, month, min(start.day, monthrange(year, month)[1]))


def calculate_preview(birth: AstroBirthInput, start: date, months: int) -> EbookPreview:
    chart = astronomy_engine.calculate_chart(birth)
    zone = ZoneInfo(birth.iana_timezone)
    boundaries = [month_boundary(start, offset) for offset in range(months + 1)]
    chapters = []
    for begins, next_month in zip(boundaries, boundaries[1:]):
        sample = datetime.combine(begins, time(12), zone).astimezone(UTC)
        dasha = compute_vimshottari_dasha(chart.planets["Moon"].longitude, chart.utc_datetime, sample)
        planets = compute_gochar(chart, sample)["planets"]
        maha = dasha["current_mahadasha"] or {}
        antar = dasha["current_antardasha"] or {}
        chapters.append(MonthlyPreview(
            starts_on=begins,
            ends_on=next_month - timedelta(days=1),
            sampled_at_utc=sample,
            mahadasha=maha.get("lord"),
            antardasha=antar.get("lord"),
            transits=[
                TransitSnapshot(
                    planet=name,
                    sign=planets[name]["transit_rashi"],
                    house_from_moon=planets[name]["house_from_natal_moon"],
                    retrograde=planets[name]["is_retrograde"],
                )
                for name in ("Mercury", "Venus", "Mars", "Jupiter", "Saturn")
            ],
        ))
    return EbookPreview(
        starts_on=start,
        ends_on=boundaries[-1] - timedelta(days=1),
        engine_name=chart.engine_name,
        engine_version=chart.engine_version,
        rule_version=PREVIEW_RULE_VERSION,
        warnings=chart.warnings,
        chapters=chapters,
    )


@router.post("", response_model=EbookPreview)
async def create_preview(
    payload: PreviewRequest,
    response: Response,
    actor: Annotated[User, Depends(require_astrologer)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> EbookPreview:
    """Calculate monthly snapshots for an authorized customer with processing consent."""
    customer = await ensure_customer_access(db, payload.customer_id, actor)
    if not await has_active_consent(db, customer.id, ConsentType.DATA_PROCESSING):
        raise AuthorizationError(
            detail="Record active data-processing consent on the customer profile before generating a preview",
            error_code="DATA_PROCESSING_CONSENT_REQUIRED",
        )
    birth = customer_to_birth_input(customer)
    if not customer.iana_timezone:
        raise ValidationError(detail="Confirm the customer's birth timezone before generating a preview")
    if not max(birth.date_of_birth, date(1900, 1, 1)) <= payload.start_date <= date(2199, 12, 31):
        raise ValidationError(detail="Choose a report start date between the customer's birth and the end of 2199")
    response.headers["Cache-Control"] = "private, no-store"
    return await run_in_threadpool(calculate_preview, birth, payload.start_date, payload.months)
