"""Service layer for logging and querying customer call history."""

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import CallStatus, CallType
from app.core.exceptions import NotFoundError
from app.modules.calls.models import CallLog
from app.modules.calls.schemas import CallLogCreate
from app.modules.users.models import User
from app.utils.access import ensure_case_access, ensure_customer_access
from app.utils.audit import record_audit_log
from app.utils.pagination import paginate


async def create_call_log(
    db: AsyncSession,
    payload: CallLogCreate,
    *,
    actor: User,
    ip_address: str | None = None,
) -> CallLog:
    """Create a call interaction log for an authorized customer/case."""
    customer = await ensure_customer_access(db, payload.customer_id, actor)

    if payload.case_id is not None:
        case = await ensure_case_access(db, payload.case_id, actor)
        if case.customer_id != customer.id:
            raise NotFoundError(
                detail="Case does not belong to the specified customer",
                error_code="CASE_CUSTOMER_MISMATCH",
            )

    call_log = CallLog(
        customer_id=customer.id,
        case_id=payload.case_id,
        employee_id=actor.id,
        call_type=payload.call_type,
        call_start_time=payload.call_start_time,
        call_end_time=payload.call_end_time,
        duration=payload.duration,
        call_status=payload.call_status,
        call_summary=payload.call_summary,
        customer_response=payload.customer_response,
        optional_recording_reference=payload.optional_recording_reference,
    )
    db.add(call_log)
    await db.flush()

    await record_audit_log(
        db,
        actor_user_id=actor.id,
        action="call.logged",
        resource_type="call_log",
        resource_id=call_log.id,
        ip_address=ip_address,
        details={
            "customer_id": str(customer.id),
            "call_type": payload.call_type.value,
            "call_status": payload.call_status.value,
        },
    )
    await db.commit()
    await db.refresh(call_log)
    return call_log


async def list_calls(
    db: AsyncSession,
    *,
    actor: User,
    customer_id: uuid.UUID | None,
    case_id: uuid.UUID | None,
    call_type: CallType | None,
    call_status: CallStatus | None,
    page: int,
    page_size: int,
) -> dict:
    """List call logs accessible to the authenticated staff member."""
    if customer_id is not None:
        await ensure_customer_access(db, customer_id, actor)
    if case_id is not None:
        await ensure_case_access(db, case_id, actor)

    stmt = select(CallLog)
    if customer_id is not None:
        stmt = stmt.where(CallLog.customer_id == customer_id)
    else:
        stmt = stmt.where(CallLog.employee_id == actor.id)

    if case_id is not None:
        stmt = stmt.where(CallLog.case_id == case_id)
    if call_type is not None:
        stmt = stmt.where(CallLog.call_type == call_type)
    if call_status is not None:
        stmt = stmt.where(CallLog.call_status == call_status)

    stmt = stmt.order_by(CallLog.call_start_time.desc())
    return await paginate(db, stmt, page=page, page_size=page_size)
