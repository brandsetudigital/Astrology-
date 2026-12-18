"""Follow-ups REST API router."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import PaginationParams, require_any_staff
from app.core.enums import FollowUpStatus
from app.modules.follow_ups.schemas import (
    FollowUpCreate,
    FollowUpResponse,
    FollowUpUpdate,
)
from app.modules.follow_ups.service import (
    create_follow_up,
    list_follow_ups,
    update_follow_up,
)
from app.modules.users.models import User
from app.utils.pagination import PaginatedResponse

router = APIRouter(prefix="/follow-ups", tags=["Follow-Ups"])


@router.post("", response_model=FollowUpResponse, status_code=status.HTTP_201_CREATED)
async def create_follow_up_endpoint(
    payload: FollowUpCreate,
    request: Request,
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> FollowUpResponse:
    """Schedule a customer follow-up."""
    client_ip = request.client.host if request.client else None
    follow_up = await create_follow_up(
        db, payload, actor=current_user, ip_address=client_ip
    )
    return FollowUpResponse.model_validate(follow_up)


@router.get("", response_model=PaginatedResponse[FollowUpResponse])
async def list_follow_ups_endpoint(
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
    pagination: Annotated[PaginationParams, Depends()],
    customer_id: Annotated[uuid.UUID | None, Query()] = None,
    case_id: Annotated[uuid.UUID | None, Query()] = None,
    status_filter: Annotated[FollowUpStatus | None, Query(alias="status")] = None,
) -> PaginatedResponse[FollowUpResponse]:
    """List scheduled and historical follow-ups for the current staff member."""
    data = await list_follow_ups(
        db,
        actor=current_user,
        customer_id=customer_id,
        case_id=case_id,
        status_filter=status_filter,
        page=pagination.page,
        page_size=pagination.page_size,
    )
    return PaginatedResponse[FollowUpResponse].model_validate(data)


@router.patch("/{follow_up_id}", response_model=FollowUpResponse)
async def update_follow_up_endpoint(
    follow_up_id: uuid.UUID,
    payload: FollowUpUpdate,
    request: Request,
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> FollowUpResponse:
    """Update a follow-up status, date/time, notes, or outcome."""
    client_ip = request.client.host if request.client else None
    follow_up = await update_follow_up(
        db,
        follow_up_id=follow_up_id,
        payload=payload,
        actor=current_user,
        ip_address=client_ip,
    )
    return FollowUpResponse.model_validate(follow_up)
