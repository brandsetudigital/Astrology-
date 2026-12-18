"""Call management REST API router."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import PaginationParams, require_any_staff
from app.core.enums import CallStatus, CallType
from app.modules.calls.schemas import CallLogCreate, CallLogResponse
from app.modules.calls.service import create_call_log, list_calls
from app.modules.users.models import User
from app.utils.pagination import PaginatedResponse

router = APIRouter(tags=["Calls"])


@router.post("/calls", response_model=CallLogResponse, status_code=status.HTTP_201_CREATED)
async def create_call_endpoint(
    payload: CallLogCreate,
    request: Request,
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> CallLogResponse:
    """Log a customer phone or consultation call."""
    client_ip = request.client.host if request.client else None
    call_log = await create_call_log(
        db, payload, actor=current_user, ip_address=client_ip
    )
    return CallLogResponse.model_validate(call_log)


@router.get("/calls", response_model=PaginatedResponse[CallLogResponse])
async def list_calls_endpoint(
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
    pagination: Annotated[PaginationParams, Depends()],
    customer_id: Annotated[uuid.UUID | None, Query()] = None,
    case_id: Annotated[uuid.UUID | None, Query()] = None,
    call_type: Annotated[CallType | None, Query()] = None,
    call_status: Annotated[CallStatus | None, Query()] = None,
) -> PaginatedResponse[CallLogResponse]:
    """List call logs filtered by customer, case, type, or status."""
    data = await list_calls(
        db,
        actor=current_user,
        customer_id=customer_id,
        case_id=case_id,
        call_type=call_type,
        call_status=call_status,
        page=pagination.page,
        page_size=pagination.page_size,
    )
    return PaginatedResponse[CallLogResponse].model_validate(data)


@router.get(
    "/customers/{customer_id}/calls",
    response_model=PaginatedResponse[CallLogResponse],
)
async def list_customer_calls_endpoint(
    customer_id: uuid.UUID,
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
    pagination: Annotated[PaginationParams, Depends()],
) -> PaginatedResponse[CallLogResponse]:
    """List all call logs for an authorized customer."""
    data = await list_calls(
        db,
        actor=current_user,
        customer_id=customer_id,
        case_id=None,
        call_type=None,
        call_status=None,
        page=pagination.page,
        page_size=pagination.page_size,
    )
    return PaginatedResponse[CallLogResponse].model_validate(data)
