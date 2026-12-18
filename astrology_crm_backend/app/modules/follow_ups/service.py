"""Service layer for creating, listing, and updating customer follow-ups."""

import uuid

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import FollowUpStatus
from app.core.exceptions import AuthorizationError, NotFoundError
from app.modules.follow_ups.models import FollowUp
from app.modules.follow_ups.schemas import FollowUpCreate, FollowUpUpdate
from app.modules.users.models import User
from app.utils.access import ensure_case_access, ensure_customer_access
from app.utils.audit import record_audit_log
from app.utils.pagination import paginate


async def create_follow_up(
    db: AsyncSession,
    payload: FollowUpCreate,
    *,
    actor: User,
    ip_address: str | None = None,
) -> FollowUp:
    """Schedule a customer follow-up task."""
    customer = await ensure_customer_access(db, payload.customer_id, actor)

    if payload.case_id is not None:
        case = await ensure_case_access(db, payload.case_id, actor)
        if case.customer_id != customer.id:
            raise NotFoundError(
                detail="Case does not belong to the specified customer",
                error_code="CASE_CUSTOMER_MISMATCH",
            )

    assigned_id = payload.assigned_employee_id or actor.id
    if assigned_id != actor.id:
        assignee = (
            await db.execute(
                select(User).where(User.id == assigned_id, User.is_active.is_(True))
            )
        ).scalar_one_or_none()
        if assignee is None:
            raise NotFoundError(
                detail="Assigned staff employee not found",
                error_code="EMPLOYEE_NOT_FOUND",
            )

    follow_up = FollowUp(
        customer_id=customer.id,
        case_id=payload.case_id,
        assigned_employee_id=assigned_id,
        created_by=actor.id,
        follow_up_date=payload.follow_up_date,
        follow_up_time=payload.follow_up_time,
        reason=payload.reason,
        notes=payload.notes,
        status=FollowUpStatus.SCHEDULED,
    )
    db.add(follow_up)
    await db.flush()

    await record_audit_log(
        db,
        actor_user_id=actor.id,
        action="follow_up.created",
        resource_type="follow_up",
        resource_id=follow_up.id,
        ip_address=ip_address,
        details={"customer_id": str(customer.id), "date": str(payload.follow_up_date)},
    )
    await db.commit()
    await db.refresh(follow_up)
    return follow_up


async def list_follow_ups(
    db: AsyncSession,
    *,
    actor: User,
    customer_id: uuid.UUID | None,
    case_id: uuid.UUID | None,
    status_filter: FollowUpStatus | None,
    page: int,
    page_size: int,
) -> dict:
    """List follow-ups assigned to or created by the current staff member."""
    if customer_id is not None:
        await ensure_customer_access(db, customer_id, actor)
    if case_id is not None:
        await ensure_case_access(db, case_id, actor)

    stmt = select(FollowUp).where(
        or_(
            FollowUp.assigned_employee_id == actor.id,
            FollowUp.created_by == actor.id,
        )
    )
    if customer_id is not None:
        stmt = stmt.where(FollowUp.customer_id == customer_id)
    if case_id is not None:
        stmt = stmt.where(FollowUp.case_id == case_id)
    if status_filter is not None:
        stmt = stmt.where(FollowUp.status == status_filter)

    stmt = stmt.order_by(FollowUp.follow_up_date.asc(), FollowUp.created_at.desc())
    return await paginate(db, stmt, page=page, page_size=page_size)


async def update_follow_up(
    db: AsyncSession,
    *,
    follow_up_id: uuid.UUID,
    payload: FollowUpUpdate,
    actor: User,
    ip_address: str | None = None,
) -> FollowUp:
    """Update follow-up status, date/time, notes, or recorded outcome."""
    follow_up = (
        await db.execute(select(FollowUp).where(FollowUp.id == follow_up_id))
    ).scalar_one_or_none()
    if follow_up is None:
        raise NotFoundError(
            detail="Follow-up record not found", error_code="FOLLOW_UP_NOT_FOUND"
        )

    if (
        follow_up.assigned_employee_id != actor.id
        and follow_up.created_by != actor.id
    ):
        raise AuthorizationError(
            detail="You are not authorized to update this follow-up",
            error_code="FOLLOW_UP_ACCESS_DENIED",
        )

    updates = payload.model_dump(exclude_unset=True)
    for field_name, val in updates.items():
        setattr(follow_up, field_name, val)

    await record_audit_log(
        db,
        actor_user_id=actor.id,
        action="follow_up.updated",
        resource_type="follow_up",
        resource_id=follow_up.id,
        ip_address=ip_address,
        details={"updated_fields": sorted(updates.keys())},
    )
    await db.commit()
    await db.refresh(follow_up)
    return follow_up
