"""Customer management REST API router."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, Query, Request, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import PaginationParams, require_any_staff
from app.core.enums import DocumentType
from app.modules.birth_profiles.schemas import BirthProfileCreate, BirthProfileResponse
from app.modules.customer_problems.schemas import (
    CustomerProblemCreate,
    CustomerProblemResponse,
)
from app.modules.customers.schemas import (
    CustomerConsentCreate,
    CustomerConsentResponse,
    CustomerCreate,
    CustomerDocumentResponse,
    CustomerHistoryResponse,
    CustomerResponse,
    CustomerUpdate,
)
from app.modules.customers.service import (
    add_customer_problem,
    create_birth_profile,
    create_customer,
    get_customer_history,
    list_customers,
    record_customer_consent,
    update_customer,
    upload_customer_document,
)
from app.modules.users.models import User
from app.utils.access import ensure_customer_access
from app.utils.pagination import PaginatedResponse

router = APIRouter(prefix="/customers", tags=["Customers"])


@router.post("", response_model=CustomerResponse, status_code=status.HTTP_201_CREATED)
async def create_customer_endpoint(
    payload: CustomerCreate,
    request: Request,
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> CustomerResponse:
    """Create a new customer master profile with duplicate detection."""
    client_ip = request.client.host if request.client else None
    customer = await create_customer(
        db, payload, actor=current_user, ip_address=client_ip
    )
    return CustomerResponse.model_validate(customer)


@router.get("", response_model=PaginatedResponse[CustomerResponse])
async def list_customers_endpoint(
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
    pagination: Annotated[PaginationParams, Depends()],
    search: Annotated[
        str | None, Query(description="Search by customer name, mobile, or code")
    ] = None,
) -> PaginatedResponse[CustomerResponse]:
    """Search and paginate customers authorized for the current staff user."""
    data = await list_customers(
        db,
        actor=current_user,
        search=search,
        page=pagination.page,
        page_size=pagination.page_size,
    )
    return PaginatedResponse[CustomerResponse].model_validate(data)


@router.get("/{customer_id}", response_model=CustomerResponse)
async def get_customer_endpoint(
    customer_id: uuid.UUID,
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> CustomerResponse:
    """Retrieve a single authorized customer master record."""
    customer = await ensure_customer_access(db, customer_id, current_user)
    return CustomerResponse.model_validate(customer)


@router.patch("/{customer_id}", response_model=CustomerResponse)
async def update_customer_endpoint(
    customer_id: uuid.UUID,
    payload: CustomerUpdate,
    request: Request,
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> CustomerResponse:
    """Update an authorized customer and log field-level profile corrections."""
    client_ip = request.client.host if request.client else None
    customer = await update_customer(
        db,
        customer_id=customer_id,
        payload=payload,
        actor=current_user,
        ip_address=client_ip,
    )
    return CustomerResponse.model_validate(customer)


@router.post(
    "/{customer_id}/birth-profile",
    response_model=BirthProfileResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_birth_profile_endpoint(
    customer_id: uuid.UUID,
    payload: BirthProfileCreate,
    request: Request,
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> BirthProfileResponse:
    """Record or update a versioned birth profile with historical UTC conversion."""
    client_ip = request.client.host if request.client else None
    profile = await create_birth_profile(
        db,
        customer_id=customer_id,
        payload=payload,
        actor=current_user,
        ip_address=client_ip,
    )
    return BirthProfileResponse.model_validate(profile)


@router.post(
    "/{customer_id}/problems",
    response_model=CustomerProblemResponse,
    status_code=status.HTTP_201_CREATED,
)
async def add_customer_problem_endpoint(
    customer_id: uuid.UUID,
    payload: CustomerProblemCreate,
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> CustomerProblemResponse:
    """Record a factual customer problem and consultation question."""
    problem = await add_customer_problem(
        db,
        customer_id=customer_id,
        payload=payload,
        actor=current_user,
    )
    return CustomerProblemResponse.model_validate(problem)


@router.post(
    "/{customer_id}/consents",
    response_model=CustomerConsentResponse,
    status_code=status.HTTP_201_CREATED,
)
async def record_consent_endpoint(
    customer_id: uuid.UUID,
    payload: CustomerConsentCreate,
    request: Request,
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> CustomerConsentResponse:
    """Capture explicit customer consent for data, image, AI, or report sharing."""
    client_ip = request.client.host if request.client else None
    consent = await record_customer_consent(
        db,
        customer_id=customer_id,
        payload=payload,
        actor=current_user,
        ip_address=client_ip,
    )
    return CustomerConsentResponse.model_validate(consent)


@router.post(
    "/{customer_id}/documents",
    response_model=CustomerDocumentResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_document_endpoint(
    customer_id: uuid.UUID,
    request: Request,
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
    file: Annotated[UploadFile, File(...)],
    document_type: Annotated[DocumentType, Form(...)],
    case_id: Annotated[uuid.UUID | None, Form()] = None,
    dominant_hand: Annotated[str | None, Form()] = None,
    notes: Annotated[str | None, Form()] = None,
) -> CustomerDocumentResponse:
    """Upload a consented customer photo or supporting document into private storage."""
    client_ip = request.client.host if request.client else None
    doc = await upload_customer_document(
        db,
        customer_id=customer_id,
        file=file,
        document_type=document_type,
        case_id=case_id,
        dominant_hand=dominant_hand,
        notes=notes,
        actor=current_user,
        ip_address=client_ip,
    )
    return CustomerDocumentResponse.model_validate(doc)


@router.get("/{customer_id}/history", response_model=CustomerHistoryResponse)
async def get_customer_history_endpoint(
    customer_id: uuid.UUID,
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> CustomerHistoryResponse:
    """Return full consolidated profile, consent, problem, and correction history."""
    return await get_customer_history(
        db, customer_id=customer_id, actor=current_user
    )
