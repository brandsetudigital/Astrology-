"""Telecaller role dashboard endpoints."""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import require_telecaller
from app.core.enums import CaseStatus, FollowUpStatus
from app.modules.calls.models import CallLog
from app.modules.case_management.models import CustomerCase
from app.modules.customers.models import Customer
from app.modules.follow_ups.models import FollowUp
from app.modules.users.models import User

router = APIRouter(prefix="/telecaller", tags=["Telecaller Dashboard"])


class TelecallerDashboardResponse(BaseModel):
    """Summary metrics for the authenticated telecaller."""

    total_customers: int
    total_cases: int
    cases_by_status: dict[str, int]
    calls_logged: int
    scheduled_follow_ups: int
    due_today_follow_ups: int


@router.get("/dashboard", response_model=TelecallerDashboardResponse)
async def get_telecaller_dashboard(
    current_user: Annotated[User, Depends(require_telecaller)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> TelecallerDashboardResponse:
    """Return operational metrics for the logged-in telecaller."""
    total_customers = int(
        (
            await db.execute(
                select(func.count(Customer.id)).where(
                    Customer.created_by == current_user.id,
                    Customer.is_deleted.is_(False),
                )
            )
        ).scalar_one()
        or 0
    )

    status_rows = (
        await db.execute(
            select(CustomerCase.case_status, func.count(CustomerCase.id))
            .where(CustomerCase.telecaller_id == current_user.id)
            .group_by(CustomerCase.case_status)
        )
    ).all()
    cases_by_status = {
        (status.value if isinstance(status, CaseStatus) else str(status)): int(cnt)
        for status, cnt in status_rows
    }
    total_cases = sum(cases_by_status.values())

    calls_logged = int(
        (
            await db.execute(
                select(func.count(CallLog.id)).where(
                    CallLog.employee_id == current_user.id
                )
            )
        ).scalar_one()
        or 0
    )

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

    return TelecallerDashboardResponse(
        total_customers=total_customers,
        total_cases=total_cases,
        cases_by_status=cases_by_status,
        calls_logged=calls_logged,
        scheduled_follow_ups=scheduled_follow_ups,
        due_today_follow_ups=due_today_follow_ups,
    )
