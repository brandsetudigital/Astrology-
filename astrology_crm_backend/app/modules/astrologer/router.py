"""Astrologer role dashboard and assigned-case queue endpoints."""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import PaginationParams, require_astrologer
from app.core.enums import CasePriority, CaseStatus, FollowUpStatus
from app.modules.case_management.models import CustomerCase
from app.modules.case_management.schemas import CaseResponse
from app.modules.case_management.service import list_cases
from app.modules.follow_ups.models import FollowUp
from app.modules.users.models import User
from app.utils.pagination import PaginatedResponse

router = APIRouter(prefix="/astrologer", tags=["Astrologer Dashboard"])


class AstrologerDashboardResponse(BaseModel):
    """Summary metrics for the authenticated astrologer."""

    total_assigned_cases: int
    cases_by_status: dict[str, int]
    pending_review_count: int
    scheduled_follow_ups: int
    due_today_follow_ups: int


@router.get("/dashboard", response_model=AstrologerDashboardResponse)
async def get_astrologer_dashboard(
    current_user: Annotated[User, Depends(require_astrologer)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AstrologerDashboardResponse:
    """Return case workload and follow-up metrics for the logged-in astrologer."""
    status_rows = (
        await db.execute(
            select(CustomerCase.case_status, func.count(CustomerCase.id))
            .where(CustomerCase.assigned_astrologer_id == current_user.id)
            .group_by(CustomerCase.case_status)
        )
    ).all()
    cases_by_status = {
        (status.value if isinstance(status, CaseStatus) else str(status)): int(cnt)
        for status, cnt in status_rows
    }
    total_assigned_cases = sum(cases_by_status.values())
    pending_review_count = cases_by_status.get(CaseStatus.REVIEW_PENDING.value, 0)

    scheduled_follow_ups = int(
        (
            await db.execute(
                select(func.count(FollowUp.id)).where(
                    FollowUp.assigned_employee_id == current_user.id,
                    FollowUp.status == FollowUpStatus.SCHEDULED,
                )
            )
        ).scalar_one()
        or 0
    )

    due_today_follow_ups = int(
        (
            await db.execute(
                select(func.count(FollowUp.id)).where(
                    FollowUp.assigned_employee_id == current_user.id,
                    FollowUp.status == FollowUpStatus.SCHEDULED,
                    FollowUp.follow_up_date == date.today(),
                )
            )
        ).scalar_one()
        or 0
    )

    return AstrologerDashboardResponse(
        total_assigned_cases=total_assigned_cases,
        cases_by_status=cases_by_status,
        pending_review_count=pending_review_count,
        scheduled_follow_ups=scheduled_follow_ups,
        due_today_follow_ups=due_today_follow_ups,
    )


@router.get("/assigned-cases", response_model=PaginatedResponse[CaseResponse])
async def get_astrologer_assigned_cases(
    current_user: Annotated[User, Depends(require_astrologer)],
    db: Annotated[AsyncSession, Depends(get_db)],
    pagination: Annotated[PaginationParams, Depends()],
    case_status: Annotated[CaseStatus | None, Query()] = None,
    priority: Annotated[CasePriority | None, Query()] = None,
) -> PaginatedResponse[CaseResponse]:
    """List consultation cases assigned to the logged-in astrologer."""
    data = await list_cases(
        db,
        actor=current_user,
        case_status=case_status,
        priority=priority,
        customer_id=None,
        search=None,
        page=pagination.page,
        page_size=pagination.page_size,
    )
    return PaginatedResponse[CaseResponse].model_validate(data)
