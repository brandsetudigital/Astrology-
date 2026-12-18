"""Case management and astrologer directory REST API router."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import PaginationParams, require_any_staff
from app.core.enums import CasePriority, CaseStatus
from app.modules.case_management.schemas import (
    CaseAssignRequest,
    CaseCreate,
    CaseHistoryResponse,
    CaseResponse,
    CaseStatusUpdateRequest,
)
from app.modules.case_management.service import (
    assign_case,
    create_case,
    get_case_history,
    list_cases,
    reassign_case,
    update_case_status,
)
from app.modules.users.models import User
from app.modules.users.schemas import AstrologerSummaryResponse
from app.modules.users.service import list_active_astrologers
from app.utils.access import ensure_case_access
from app.utils.pagination import PaginatedResponse

router = APIRouter(tags=["Cases & Assignments"])


@router.post("/cases", response_model=CaseResponse, status_code=status.HTTP_201_CREATED)
async def create_case_endpoint(
    payload: CaseCreate,
    request: Request,
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> CaseResponse:
    """Create a consultation case for an authorized customer."""
    client_ip = request.client.host if request.client else None
    case = await create_case(db, payload, actor=current_user, ip_address=client_ip)
    return CaseResponse.model_validate(case)


@router.get("/cases", response_model=PaginatedResponse[CaseResponse])
async def list_cases_endpoint(
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
    pagination: Annotated[PaginationParams, Depends()],
    case_status: Annotated[CaseStatus | None, Query()] = None,
    priority: Annotated[CasePriority | None, Query()] = None,
    customer_id: Annotated[uuid.UUID | None, Query()] = None,
    search: Annotated[str | None, Query()] = None,
) -> PaginatedResponse[CaseResponse]:
    """List consultation cases authorized for the current staff member."""
    data = await list_cases(
        db,
        actor=current_user,
        case_status=case_status,
        priority=priority,
        customer_id=customer_id,
        search=search,
        page=pagination.page,
        page_size=pagination.page_size,
    )
    return PaginatedResponse[CaseResponse].model_validate(data)


@router.get("/cases/{case_id}", response_model=CaseResponse)
async def get_case_endpoint(
    case_id: uuid.UUID,
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> CaseResponse:
    """Retrieve a single authorized consultation case."""
    case = await ensure_case_access(db, case_id, current_user)
    return CaseResponse.model_validate(case)


@router.post("/cases/{case_id}/assign", response_model=CaseResponse)
async def assign_case_endpoint(
    case_id: uuid.UUID,
    payload: CaseAssignRequest,
    request: Request,
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> CaseResponse:
    """Assign an unassigned case to an active astrologer."""
    client_ip = request.client.host if request.client else None
    case = await assign_case(
        db,
        case_id=case_id,
        payload=payload,
        actor=current_user,
        ip_address=client_ip,
    )
    return CaseResponse.model_validate(case)


@router.post("/cases/{case_id}/reassign", response_model=CaseResponse)
async def reassign_case_endpoint(
    case_id: uuid.UUID,
    payload: CaseAssignRequest,
    request: Request,
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> CaseResponse:
    """Reassign a case to another active astrologer with full audit history."""
    client_ip = request.client.host if request.client else None
    case = await reassign_case(
        db,
        case_id=case_id,
        payload=payload,
        actor=current_user,
        ip_address=client_ip,
    )
    return CaseResponse.model_validate(case)


@router.patch("/cases/{case_id}/status", response_model=CaseResponse)
async def update_case_status_endpoint(
    case_id: uuid.UUID,
    payload: CaseStatusUpdateRequest,
    request: Request,
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> CaseResponse:
    """Transition a consultation case through validated lifecycle statuses."""
    client_ip = request.client.host if request.client else None
    case = await update_case_status(
        db,
        case_id=case_id,
        payload=payload,
        actor=current_user,
        ip_address=client_ip,
    )
    return CaseResponse.model_validate(case)


@router.get("/cases/{case_id}/history", response_model=CaseHistoryResponse)
async def get_case_history_endpoint(
    case_id: uuid.UUID,
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> CaseHistoryResponse:
    """Return status transitions and assignment history for an authorized case."""
    return await get_case_history(db, case_id=case_id, actor=current_user)


@router.get("/astrologers", response_model=list[AstrologerSummaryResponse])
async def list_astrologers_endpoint(
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[AstrologerSummaryResponse]:
    """List active astrologers and their current open workload."""
    return await list_active_astrologers(db)
