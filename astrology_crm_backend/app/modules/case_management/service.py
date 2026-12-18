"""Service layer for case creation, assignment, reassignment, and status workflow."""

import uuid
from datetime import UTC, datetime

from sqlalchemy import or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import CasePriority, CaseStatus, UserRole
from app.core.exceptions import (
    AuthorizationError,
    ConflictError,
    NotFoundError,
    ValidationError,
)
from app.modules.case_assignments.models import CaseAssignment
from app.modules.case_management.models import CaseStatusHistory, CustomerCase
from app.modules.case_management.schemas import (
    CaseAssignmentResponse,
    CaseAssignRequest,
    CaseCreate,
    CaseHistoryResponse,
    CaseStatusHistoryResponse,
    CaseStatusUpdateRequest,
)
from app.modules.users.models import User
from app.utils.access import case_access_filter, ensure_case_access, ensure_customer_access
from app.utils.audit import record_audit_log
from app.utils.pagination import paginate

VALID_CASE_TRANSITIONS: dict[CaseStatus, set[CaseStatus]] = {
    CaseStatus.NEW: {
        CaseStatus.DETAILS_PENDING,
        CaseStatus.DETAILS_COMPLETED,
        CaseStatus.ASSIGNED,
        CaseStatus.CANCELLED,
    },
    CaseStatus.DETAILS_PENDING: {
        CaseStatus.DETAILS_COMPLETED,
        CaseStatus.ASSIGNED,
        CaseStatus.CANCELLED,
    },
    CaseStatus.DETAILS_COMPLETED: {
        CaseStatus.ASSIGNED,
        CaseStatus.DETAILS_PENDING,
        CaseStatus.CANCELLED,
    },
    CaseStatus.ASSIGNED: {
        CaseStatus.DETAILS_PENDING,
        CaseStatus.ANALYSIS_IN_PROGRESS,
        CaseStatus.CANCELLED,
    },
    CaseStatus.ANALYSIS_IN_PROGRESS: {
        CaseStatus.ANALYSIS_COMPLETED,
        CaseStatus.DETAILS_PENDING,
        CaseStatus.REVIEW_PENDING,
        CaseStatus.CANCELLED,
    },
    CaseStatus.ANALYSIS_COMPLETED: {
        CaseStatus.REVIEW_PENDING,
        CaseStatus.REMEDIES_APPROVED,
        CaseStatus.CONSULTATION_COMPLETED,
        CaseStatus.CANCELLED,
    },
    CaseStatus.REVIEW_PENDING: {
        CaseStatus.REMEDIES_APPROVED,
        CaseStatus.ANALYSIS_IN_PROGRESS,
        CaseStatus.CONSULTATION_COMPLETED,
        CaseStatus.CANCELLED,
    },
    CaseStatus.REMEDIES_APPROVED: {
        CaseStatus.CONSULTATION_COMPLETED,
        CaseStatus.FOLLOW_UP_PENDING,
        CaseStatus.CLOSED,
    },
    CaseStatus.CONSULTATION_COMPLETED: {
        CaseStatus.FOLLOW_UP_PENDING,
        CaseStatus.CLOSED,
    },
    CaseStatus.FOLLOW_UP_PENDING: {
        CaseStatus.CONSULTATION_COMPLETED,
        CaseStatus.CLOSED,
    },
    CaseStatus.CLOSED: set(),
    CaseStatus.CANCELLED: set(),
}

ASTROLOGER_ONLY_STATUSES: set[CaseStatus] = {
    CaseStatus.ANALYSIS_IN_PROGRESS,
    CaseStatus.ANALYSIS_COMPLETED,
    CaseStatus.REVIEW_PENDING,
    CaseStatus.REMEDIES_APPROVED,
    CaseStatus.CONSULTATION_COMPLETED,
}


def _generate_case_number() -> str:
    stamp = datetime.now(UTC).strftime("%Y%m%d")
    return f"CASE-{stamp}-{uuid.uuid4().hex[:6].upper()}"


async def _get_active_astrologer(
    db: AsyncSession, astrologer_id: uuid.UUID
) -> User:
    astrologer = (
        await db.execute(
            select(User).where(
                User.id == astrologer_id,
                User.role == UserRole.ASTROLOGER,
                User.is_active.is_(True),
            )
        )
    ).scalar_one_or_none()
    if astrologer is None:
        raise NotFoundError(
            detail="Active astrologer not found",
            error_code="ASTROLOGER_NOT_FOUND",
        )
    return astrologer


async def create_case(
    db: AsyncSession,
    payload: CaseCreate,
    *,
    actor: User,
    ip_address: str | None = None,
) -> CustomerCase:
    """Create a consultation case for an authorized customer."""
    customer = await ensure_customer_access(db, payload.customer_id, actor)
    now = datetime.now(UTC)

    initial_status = CaseStatus.NEW
    assigned_astrologer_id: uuid.UUID | None = None
    assigned_at: datetime | None = None

    if payload.assigned_astrologer_id is not None:
        astrologer = await _get_active_astrologer(db, payload.assigned_astrologer_id)
        assigned_astrologer_id = astrologer.id
        assigned_at = now
        initial_status = CaseStatus.ASSIGNED
        customer.assigned_astrologer_id = astrologer.id

    case = CustomerCase(
        case_number=_generate_case_number(),
        customer_id=customer.id,
        telecaller_id=actor.id,
        assigned_astrologer_id=assigned_astrologer_id,
        case_type=payload.case_type,
        priority=payload.priority,
        consultation_language=payload.consultation_language,
        case_status=initial_status,
        problem_summary=payload.problem_summary,
        assigned_at=assigned_at,
    )
    db.add(case)
    await db.flush()

    db.add(
        CaseStatusHistory(
            case_id=case.id,
            from_status=None,
            to_status=initial_status,
            changed_by=actor.id,
            reason="Case created",
        )
    )

    if assigned_astrologer_id is not None:
        db.add(
            CaseAssignment(
                case_id=case.id,
                astrologer_id=assigned_astrologer_id,
                assigned_by=actor.id,
                assignment_reason="Assigned during case creation",
                is_active=True,
                assigned_at=now,
            )
        )

    await record_audit_log(
        db,
        actor_user_id=actor.id,
        action="case.created",
        resource_type="customer_case",
        resource_id=case.id,
        ip_address=ip_address,
        details={
            "case_number": case.case_number,
            "customer_id": str(customer.id),
            "initial_status": initial_status.value,
        },
    )
    await db.commit()
    await db.refresh(case)
    return case


async def list_cases(
    db: AsyncSession,
    *,
    actor: User,
    case_status: CaseStatus | None,
    priority: CasePriority | None,
    customer_id: uuid.UUID | None,
    search: str | None,
    page: int,
    page_size: int,
) -> dict:
    """List cases authorized for the current staff user with optional filters."""
    stmt = select(CustomerCase).where(case_access_filter(actor))

    if case_status is not None:
        stmt = stmt.where(CustomerCase.case_status == case_status)
    if priority is not None:
        stmt = stmt.where(CustomerCase.priority == priority)
    if customer_id is not None:
        stmt = stmt.where(CustomerCase.customer_id == customer_id)
    if search and search.strip():
        term = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                CustomerCase.case_number.ilike(term),
                CustomerCase.problem_summary.ilike(term),
            )
        )

    stmt = stmt.order_by(CustomerCase.created_at.desc())
    return await paginate(db, stmt, page=page, page_size=page_size)


async def assign_case(
    db: AsyncSession,
    *,
    case_id: uuid.UUID,
    payload: CaseAssignRequest,
    actor: User,
    ip_address: str | None = None,
) -> CustomerCase:
    """Assign an unassigned consultation case to an active Astrologer."""
    case = await ensure_case_access(db, case_id, actor)
    if actor.role != UserRole.TELECALLER:
        raise AuthorizationError(
            detail="Only telecallers can perform initial case assignment",
            error_code="TELECALLER_REQUIRED",
        )

    if case.assigned_astrologer_id is not None:
        raise ConflictError(
            detail="Case is already assigned; use /reassign to change astrologer",
            error_code="CASE_ALREADY_ASSIGNED",
        )

    if case.case_status in (CaseStatus.CLOSED, CaseStatus.CANCELLED):
        raise ConflictError(
            detail=f"Cannot assign a {case.case_status.value} case",
            error_code="INVALID_CASE_STATE",
        )

    astrologer = await _get_active_astrologer(db, payload.astrologer_id)
    now = datetime.now(UTC)
    previous_status = case.case_status

    case.assigned_astrologer_id = astrologer.id
    case.assigned_at = now
    if case.case_status in (
        CaseStatus.NEW,
        CaseStatus.DETAILS_PENDING,
        CaseStatus.DETAILS_COMPLETED,
    ):
        case.case_status = CaseStatus.ASSIGNED
        db.add(
            CaseStatusHistory(
                case_id=case.id,
                from_status=previous_status,
                to_status=CaseStatus.ASSIGNED,
                changed_by=actor.id,
                reason=payload.assignment_reason or "Assigned to astrologer",
            )
        )

    customer = await ensure_customer_access(db, case.customer_id, actor)
    customer.assigned_astrologer_id = astrologer.id

    db.add(
        CaseAssignment(
            case_id=case.id,
            astrologer_id=astrologer.id,
            assigned_by=actor.id,
            assignment_reason=payload.assignment_reason,
            is_active=True,
            assigned_at=now,
        )
    )
    await record_audit_log(
        db,
        actor_user_id=actor.id,
        action="case.assigned",
        resource_type="customer_case",
        resource_id=case.id,
        ip_address=ip_address,
        details={"astrologer_id": str(astrologer.id)},
    )
    await db.commit()
    await db.refresh(case)
    return case


async def reassign_case(
    db: AsyncSession,
    *,
    case_id: uuid.UUID,
    payload: CaseAssignRequest,
    actor: User,
    ip_address: str | None = None,
) -> CustomerCase:
    """Reassign an assigned case to another active Astrologer with audit trail."""
    case = await ensure_case_access(db, case_id, actor)

    if case.case_status in (CaseStatus.CLOSED, CaseStatus.CANCELLED):
        raise ConflictError(
            detail=f"Cannot reassign a {case.case_status.value} case",
            error_code="INVALID_CASE_STATE",
        )

    if case.assigned_astrologer_id == payload.astrologer_id:
        raise ValidationError(
            detail="Case is already assigned to the specified astrologer",
            error_code="SAME_ASTROLOGER",
        )

    astrologer = await _get_active_astrologer(db, payload.astrologer_id)
    now = datetime.now(UTC)
    previous_astrologer_id = case.assigned_astrologer_id

    await db.execute(
        update(CaseAssignment)
        .where(
            CaseAssignment.case_id == case.id,
            CaseAssignment.is_active.is_(True),
        )
        .values(is_active=False, unassigned_at=now)
    )

    case.assigned_astrologer_id = astrologer.id
    case.assigned_at = now
    if case.case_status in (
        CaseStatus.NEW,
        CaseStatus.DETAILS_PENDING,
        CaseStatus.DETAILS_COMPLETED,
    ):
        prev_status = case.case_status
        case.case_status = CaseStatus.ASSIGNED
        db.add(
            CaseStatusHistory(
                case_id=case.id,
                from_status=prev_status,
                to_status=CaseStatus.ASSIGNED,
                changed_by=actor.id,
                reason=payload.assignment_reason or "Case reassigned",
            )
        )

    customer = await ensure_customer_access(db, case.customer_id, actor)
    customer.assigned_astrologer_id = astrologer.id

    db.add(
        CaseAssignment(
            case_id=case.id,
            astrologer_id=astrologer.id,
            assigned_by=actor.id,
            previous_astrologer_id=previous_astrologer_id,
            assignment_reason=payload.assignment_reason,
            is_active=True,
            assigned_at=now,
        )
    )
    await record_audit_log(
        db,
        actor_user_id=actor.id,
        action="case.reassigned",
        resource_type="customer_case",
        resource_id=case.id,
        ip_address=ip_address,
        details={
            "previous_astrologer_id": (
                str(previous_astrologer_id) if previous_astrologer_id else None
            ),
            "new_astrologer_id": str(astrologer.id),
            "reason": payload.assignment_reason,
        },
    )
    await db.commit()
    await db.refresh(case)
    return case


async def update_case_status(
    db: AsyncSession,
    *,
    case_id: uuid.UUID,
    payload: CaseStatusUpdateRequest,
    actor: User,
    ip_address: str | None = None,
) -> CustomerCase:
    """Validate and apply a case status transition with role-based restrictions."""
    case = await ensure_case_access(db, case_id, actor)
    current = case.case_status
    target = payload.case_status

    if target == current:
        return case

    if (
        target in ASTROLOGER_ONLY_STATUSES
        and actor.role != UserRole.ASTROLOGER
    ):
        raise AuthorizationError(
            detail=f"Only an assigned astrologer can transition a case to '{target.value}'",
            error_code="ASTROLOGER_REQUIRED",
        )

    allowed_targets = VALID_CASE_TRANSITIONS.get(current, set())
    if target not in allowed_targets:
        raise ConflictError(
            detail=f"Invalid case status transition from '{current.value}' to '{target.value}'",
            error_code="INVALID_STATUS_TRANSITION",
            details={
                "from_status": current.value,
                "to_status": target.value,
                "allowed_transitions": sorted(s.value for s in allowed_targets),
            },
        )

    if target == CaseStatus.ASSIGNED and case.assigned_astrologer_id is None:
        raise ValidationError(
            detail="Cannot set status to 'assigned' without an assigned astrologer",
            error_code="MISSING_ASTROLOGER",
        )

    now = datetime.now(UTC)
    case.case_status = target

    if target == CaseStatus.ANALYSIS_IN_PROGRESS and case.analysis_started_at is None:
        case.analysis_started_at = now
    elif target == CaseStatus.ANALYSIS_COMPLETED:
        case.analysis_completed_at = now
    elif target == CaseStatus.REMEDIES_APPROVED:
        case.reviewed_at = now
    elif target == CaseStatus.CONSULTATION_COMPLETED:
        case.consultation_completed_at = now

    db.add(
        CaseStatusHistory(
            case_id=case.id,
            from_status=current,
            to_status=target,
            changed_by=actor.id,
            reason=payload.reason,
        )
    )
    await record_audit_log(
        db,
        actor_user_id=actor.id,
        action="case.status_changed",
        resource_type="customer_case",
        resource_id=case.id,
        ip_address=ip_address,
        details={
            "from_status": current.value,
            "to_status": target.value,
            "reason": payload.reason,
        },
    )
    await db.commit()
    await db.refresh(case)
    return case


async def get_case_history(
    db: AsyncSession,
    *,
    case_id: uuid.UUID,
    actor: User,
) -> CaseHistoryResponse:
    """Return status transitions and assignment history for an authorized case."""
    case = await ensure_case_access(db, case_id, actor)

    status_rows = (
        (
            await db.execute(
                select(CaseStatusHistory)
                .where(CaseStatusHistory.case_id == case.id)
                .order_by(CaseStatusHistory.created_at.desc())
            )
        )
        .scalars()
        .all()
    )
    assignment_rows = (
        (
            await db.execute(
                select(CaseAssignment)
                .where(CaseAssignment.case_id == case.id)
                .order_by(CaseAssignment.assigned_at.desc())
            )
        )
        .scalars()
        .all()
    )

    return CaseHistoryResponse(
        case_id=case.id,
        case_number=case.case_number,
        current_status=case.case_status,
        status_history=[
            CaseStatusHistoryResponse.model_validate(s) for s in status_rows
        ],
        assignments=[
            CaseAssignmentResponse.model_validate(a) for a in assignment_rows
        ],
    )
