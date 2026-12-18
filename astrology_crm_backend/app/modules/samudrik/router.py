"""REST API routes for consented Palmistry (Samudrik/Hastrekha) and Face Landmarks."""

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, File, Form, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import require_any_staff
from app.core.enums import AstrologySystem, ConsentType, ModuleStatus
from app.core.exceptions import AuthorizationError, ValidationError
from app.engines.computer_vision.pipeline import analyze_face_landmarks, analyze_palm_image
from app.modules.customers.service import has_active_consent
from app.modules.users.models import User
from app.modules.vedic.schemas import AstrologyModuleResult
from app.utils.access import ensure_case_access, ensure_customer_access
from app.utils.storage import validate_upload_content

router = APIRouter(tags=["Palmistry & Face Landmarks"])


async def _verify_image_consent(
    db: AsyncSession,
    *,
    customer_id: uuid.UUID | None,
    case_id: uuid.UUID | None,
    actor: User,
) -> None:
    resolved_customer_id = customer_id
    if case_id is not None:
        case = await ensure_case_access(db, case_id, actor)
        resolved_customer_id = case.customer_id
    elif customer_id is not None:
        await ensure_customer_access(db, customer_id, actor)

    if resolved_customer_id is None:
        raise ValidationError(
            detail="customer_id or case_id with verified IMAGE_PROCESSING consent is required",
            error_code="IMAGE_CONSENT_REQUIRED",
        )

    if not await has_active_consent(db, resolved_customer_id, ConsentType.IMAGE_PROCESSING):
        raise AuthorizationError(
            detail="Separate IMAGE_PROCESSING consent is required before analyzing palm or face images",
            error_code="IMAGE_CONSENT_MISSING",
        )


@router.post("/astrology/palmistry", response_model=AstrologyModuleResult)
async def analyze_palmistry_endpoint(
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
    file: Annotated[UploadFile, File(...)],
    customer_id: Annotated[uuid.UUID | None, Form()] = None,
    case_id: Annotated[uuid.UUID | None, Form()] = None,
    dominant_hand: Annotated[str | None, Form()] = None,
) -> AstrologyModuleResult:
    """Analyze consented palm image using OpenCV + MediaPipe (never fabricates palm lines)."""
    await _verify_image_consent(db, customer_id=customer_id, case_id=case_id, actor=current_user)
    content = await file.read()
    validate_upload_content(content, file.content_type or "image/jpeg", image_only=True)
    result = analyze_palm_image(content, dominant_hand=dominant_hand)
    status_map = {
        "completed": ModuleStatus.COMPLETED,
        "partial": ModuleStatus.PARTIAL,
        "needs_input": ModuleStatus.NEEDS_INPUT,
    }
    return AstrologyModuleResult(
        system=AstrologySystem.SAMUDRIK,
        status=status_map.get(result["status"], ModuleStatus.PARTIAL),
        engine_name="opencv-mediapipe-palmistry",
        engine_version="1.0.0",
        data=result,
        warnings=result.get("limitations", []),
        source_references=["Samudrik Shastra & Hastrekha Reference"],
    )


@router.post("/astrology/face-landmarks")
async def analyze_face_landmarks_endpoint(
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
    file: Annotated[UploadFile, File(...)],
    customer_id: Annotated[uuid.UUID | None, Form()] = None,
    case_id: Annotated[uuid.UUID | None, Form()] = None,
) -> dict[str, Any]:
    """Detect visible physical face landmarks only (strictly no personality/future inference)."""
    await _verify_image_consent(db, customer_id=customer_id, case_id=case_id, actor=current_user)
    content = await file.read()
    validate_upload_content(content, file.content_type or "image/jpeg", image_only=True)
    return analyze_face_landmarks(content)
