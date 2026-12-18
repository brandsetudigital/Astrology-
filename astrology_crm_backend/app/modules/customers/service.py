"""Service layer for customer master records, birth profiles, problems, consents, and documents."""

import uuid
from datetime import UTC, date, datetime, time
from zoneinfo import ZoneInfo

from fastapi import UploadFile
from sqlalchemy import func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import ConsentType, DocumentType
from app.core.exceptions import (
    AuthorizationError,
    DuplicateError,
    NotFoundError,
    ValidationError,
)
from app.modules.birth_profiles.models import CustomerBirthProfile
from app.modules.birth_profiles.schemas import BirthProfileCreate, BirthProfileResponse
from app.modules.calls.models import CallLog
from app.modules.case_management.models import CustomerCase
from app.modules.customer_problems.models import CustomerProblem
from app.modules.customer_problems.schemas import (
    CustomerProblemCreate,
    CustomerProblemResponse,
)
from app.modules.customers.models import (
    Customer,
    CustomerConsent,
    CustomerDocument,
    CustomerProfileCorrection,
)
from app.modules.customers.schemas import (
    CustomerConsentCreate,
    CustomerConsentResponse,
    CustomerCreate,
    CustomerDocumentResponse,
    CustomerHistoryResponse,
    CustomerResponse,
    CustomerUpdate,
    ProfileCorrectionResponse,
)
from app.modules.follow_ups.models import FollowUp
from app.modules.users.models import User
from app.utils.access import customer_access_filter, ensure_customer_access
from app.utils.audit import record_audit_log
from app.utils.pagination import paginate
from app.utils.storage import PrivateFileStorage, validate_upload_content

IMAGE_CONSENT_REQUIRED_TYPES: set[DocumentType] = {
    DocumentType.LEFT_PALM,
    DocumentType.RIGHT_PALM,
    DocumentType.PALM_CLOSEUP,
    DocumentType.FRONT_FACE,
    DocumentType.SIDE_FACE,
}

_BIRTH_TRACKED_FIELDS: tuple[str, ...] = (
    "full_name",
    "mobile_number",
    "alternate_mobile_number",
    "email",
    "date_of_birth",
    "birth_time",
    "birth_time_accuracy",
    "birth_time_precision",
    "birth_place",
    "village",
    "tehsil",
    "district",
    "city",
    "state",
    "country",
    "latitude",
    "longitude",
    "iana_timezone",
    "preferred_language",
    "gender",
    "marital_status",
    "occupation",
    "education",
)


_ASTRONOMICAL_BIRTH_FIELDS: frozenset[str] = frozenset({
    "date_of_birth",
    "birth_time",
    "birth_time_accuracy",
    "latitude",
    "longitude",
    "iana_timezone",
})


async def _invalidate_dependent_calculations(
    db: AsyncSession, *, customer_id: uuid.UUID, reason: str
) -> None:
    """Mark prior immutable calculations and life analysis runs stale when birth data changes."""
    from app.modules.life_analysis.models import LifeAnalysisRun
    from app.modules.vedic.models import CalculationRun

    now = datetime.now(UTC)
    await db.execute(
        update(CalculationRun)
        .where(CalculationRun.customer_id == customer_id, CalculationRun.is_invalidated.is_(False))
        .values(is_invalidated=True, invalidated_at=now, invalidated_reason=reason)
    )
    await db.execute(
        update(LifeAnalysisRun)
        .where(LifeAnalysisRun.customer_id == customer_id, LifeAnalysisRun.is_invalidated.is_(False))
        .values(is_invalidated=True, invalidated_at=now, invalidated_reason=reason)
    )


def compute_utc_birth_datetime(
    dob: date | None,
    birth_time: time | None,
    iana_timezone: str | None,
) -> datetime | None:
    """Convert local birth date and time into UTC using historical IANA zoneinfo."""
    if dob is None or birth_time is None or not iana_timezone:
        return None
    local_dt = datetime.combine(dob, birth_time).replace(tzinfo=ZoneInfo(iana_timezone))
    return local_dt.astimezone(UTC)


def _generate_customer_code() -> str:
    stamp = datetime.now(UTC).strftime("%y%m%d")
    return f"CUST-{stamp}-{uuid.uuid4().hex[:6].upper()}"


async def _find_potential_duplicates(
    db: AsyncSession,
    *,
    mobile_number: str,
    email: str | None,
    full_name: str,
    date_of_birth: date | None,
) -> list[dict[str, str]]:
    """Detect potential duplicate customer records without leaking full details."""
    conditions = [
        Customer.mobile_number == mobile_number,
        Customer.alternate_mobile_number == mobile_number,
    ]
    if email:
        conditions.append(Customer.email == email)
    if date_of_birth is not None:
        conditions.append(
            (func.lower(Customer.full_name) == full_name.lower())
            & (Customer.date_of_birth == date_of_birth)
        )

    stmt = select(Customer).where(Customer.is_deleted.is_(False), or_(*conditions))
    matches = (await db.execute(stmt)).scalars().all()
    return [
        {
            "customer_id": str(c.id),
            "customer_code": c.customer_code,
            "full_name": c.full_name,
            "masked_mobile": f"{c.mobile_number[:4]}****{c.mobile_number[-2:]}",
        }
        for c in matches
    ]


async def create_customer(
    db: AsyncSession,
    payload: CustomerCreate,
    *,
    actor: User,
    ip_address: str | None = None,
) -> Customer:
    """Create a new customer master record with duplicate detection and optional birth profile."""
    duplicates = await _find_potential_duplicates(
        db,
        mobile_number=payload.mobile_number,
        email=payload.email,
        full_name=payload.full_name,
        date_of_birth=payload.date_of_birth,
    )
    if duplicates and not payload.allow_duplicate:
        raise DuplicateError(
            detail="Potential duplicate customer record detected",
            error_code="POTENTIAL_DUPLICATE_CUSTOMER",
            details={"potential_duplicates": duplicates},
        )

    utc_dt = compute_utc_birth_datetime(
        payload.date_of_birth, payload.birth_time, payload.iana_timezone
    )
    customer = Customer(
        customer_code=_generate_customer_code(),
        full_name=payload.full_name,
        mobile_number=payload.mobile_number,
        alternate_mobile_number=payload.alternate_mobile_number,
        email=payload.email,
        date_of_birth=payload.date_of_birth,
        birth_time=payload.birth_time,
        birth_time_accuracy=payload.birth_time_accuracy,
        birth_time_precision=payload.birth_time_precision,
        birth_place=payload.birth_place,
        village=payload.village,
        tehsil=payload.tehsil,
        district=payload.district,
        city=payload.city,
        state=payload.state,
        country=payload.country,
        latitude=payload.latitude,
        longitude=payload.longitude,
        iana_timezone=payload.iana_timezone,
        utc_birth_datetime=utc_dt,
        current_location=payload.current_location,
        preferred_language=payload.preferred_language,
        gender=payload.gender,
        marital_status=payload.marital_status,
        occupation=payload.occupation,
        education=payload.education,
        customer_notes=payload.customer_notes,
        created_by=actor.id,
        assigned_astrologer_id=(
            actor.id if actor.role.value == "astrologer" else None
        ),
    )
    db.add(customer)
    await db.flush()

    if (
        payload.date_of_birth is not None
        and payload.birth_place
        and payload.latitude is not None
        and payload.longitude is not None
        and payload.iana_timezone
    ):
        db.add(
            CustomerBirthProfile(
                customer_id=customer.id,
                version=1,
                is_current=True,
                date_of_birth=payload.date_of_birth,
                birth_time=payload.birth_time,
                birth_time_accuracy=payload.birth_time_accuracy,
                birth_time_precision=payload.birth_time_precision,
                birth_place=payload.birth_place,
                village=payload.village,
                tehsil=payload.tehsil,
                district=payload.district,
                city=payload.city,
                state=payload.state,
                country=payload.country,
                latitude=payload.latitude,
                longitude=payload.longitude,
                iana_timezone=payload.iana_timezone,
                utc_birth_datetime=utc_dt,
                recorded_by=actor.id,
            )
        )

    await record_audit_log(
        db,
        actor_user_id=actor.id,
        action="customer.created",
        resource_type="customer",
        resource_id=customer.id,
        ip_address=ip_address,
        details={
            "customer_code": customer.customer_code,
            "duplicate_override": bool(duplicates),
        },
    )
    await db.commit()
    await db.refresh(customer)
    return customer


async def list_customers(
    db: AsyncSession,
    *,
    actor: User,
    search: str | None,
    page: int,
    page_size: int,
) -> dict:
    """List authorized customers filtered by optional name, mobile, or code search."""
    stmt = select(Customer).where(
        Customer.is_deleted.is_(False),
        customer_access_filter(actor),
    )
    if search and search.strip():
        term = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                Customer.full_name.ilike(term),
                Customer.mobile_number.ilike(term),
                Customer.customer_code.ilike(term),
            )
        )

    stmt = stmt.order_by(Customer.created_at.desc())
    return await paginate(db, stmt, page=page, page_size=page_size)


async def update_customer(
    db: AsyncSession,
    *,
    customer_id: uuid.UUID,
    payload: CustomerUpdate,
    actor: User,
    ip_address: str | None = None,
) -> Customer:
    """Update an authorized customer and record field-level correction logs."""
    customer = await ensure_customer_access(db, customer_id, actor)
    updates = payload.model_dump(exclude_unset=True)
    reason = updates.pop("correction_reason", None)

    changed_fields: list[str] = []
    for field_name, new_val in updates.items():
        old_val = getattr(customer, field_name)
        if old_val != new_val:
            setattr(customer, field_name, new_val)
            changed_fields.append(field_name)
            if field_name in _BIRTH_TRACKED_FIELDS:
                db.add(
                    CustomerProfileCorrection(
                        customer_id=customer.id,
                        changed_by=actor.id,
                        field_name=field_name,
                        old_value=str(old_val) if old_val is not None else None,
                        new_value=str(new_val) if new_val is not None else None,
                        reason=reason,
                    )
                )

    if any(
        f in changed_fields
        for f in ("date_of_birth", "birth_time", "iana_timezone")
    ):
        customer.utc_birth_datetime = compute_utc_birth_datetime(
            customer.date_of_birth,
            customer.birth_time,
            customer.iana_timezone,
        )

    if changed_fields:
        if any(f in _ASTRONOMICAL_BIRTH_FIELDS for f in changed_fields):
            await _invalidate_dependent_calculations(
                db,
                customer_id=customer.id,
                reason=reason or f"Birth details updated ({', '.join(f for f in changed_fields if f in _ASTRONOMICAL_BIRTH_FIELDS)})",
            )
        await record_audit_log(
            db,
            actor_user_id=actor.id,
            action="customer.updated",
            resource_type="customer",
            resource_id=customer.id,
            ip_address=ip_address,
            details={"changed_fields": changed_fields, "reason": reason},
        )
        await db.commit()
        await db.refresh(customer)

    return customer


async def create_birth_profile(
    db: AsyncSession,
    *,
    customer_id: uuid.UUID,
    payload: BirthProfileCreate,
    actor: User,
    ip_address: str | None = None,
) -> CustomerBirthProfile:
    """Create a new versioned birth profile and sync customer master fields."""
    customer = await ensure_customer_access(db, customer_id, actor)

    max_version = (
        await db.execute(
            select(func.coalesce(func.max(CustomerBirthProfile.version), 0)).where(
                CustomerBirthProfile.customer_id == customer.id
            )
        )
    ).scalar_one()

    await db.execute(
        update(CustomerBirthProfile)
        .where(
            CustomerBirthProfile.customer_id == customer.id,
            CustomerBirthProfile.is_current.is_(True),
        )
        .values(is_current=False)
    )

    utc_dt = compute_utc_birth_datetime(
        payload.date_of_birth, payload.birth_time, payload.iana_timezone
    )
    profile = CustomerBirthProfile(
        customer_id=customer.id,
        version=int(max_version) + 1,
        is_current=True,
        date_of_birth=payload.date_of_birth,
        birth_time=payload.birth_time,
        birth_time_accuracy=payload.birth_time_accuracy,
        birth_time_precision=payload.birth_time_precision,
        birth_place=payload.birth_place,
        village=payload.village,
        tehsil=payload.tehsil,
        district=payload.district,
        city=payload.city,
        state=payload.state,
        country=payload.country,
        latitude=payload.latitude,
        longitude=payload.longitude,
        iana_timezone=payload.iana_timezone,
        utc_birth_datetime=utc_dt,
        correction_reason=payload.correction_reason,
        recorded_by=actor.id,
    )
    db.add(profile)

    # Sync master record and log important birth-profile updates
    sync_fields = {
        "date_of_birth": payload.date_of_birth,
        "birth_time": payload.birth_time,
        "birth_time_accuracy": payload.birth_time_accuracy,
        "birth_time_precision": payload.birth_time_precision,
        "birth_place": payload.birth_place,
        "village": payload.village,
        "tehsil": payload.tehsil,
        "district": payload.district,
        "city": payload.city,
        "state": payload.state,
        "country": payload.country,
        "latitude": payload.latitude,
        "longitude": payload.longitude,
        "iana_timezone": payload.iana_timezone,
        "utc_birth_datetime": utc_dt,
    }
    astro_changed = False
    for fname, new_val in sync_fields.items():
        old_val = getattr(customer, fname)
        if old_val != new_val:
            if fname in _ASTRONOMICAL_BIRTH_FIELDS:
                astro_changed = True
            if fname != "utc_birth_datetime":
                db.add(
                    CustomerProfileCorrection(
                        customer_id=customer.id,
                        changed_by=actor.id,
                        field_name=fname,
                        old_value=str(old_val) if old_val is not None else None,
                        new_value=str(new_val) if new_val is not None else None,
                        reason=payload.correction_reason,
                    )
                )
            setattr(customer, fname, new_val)

    if astro_changed:
        await _invalidate_dependent_calculations(
            db,
            customer_id=customer.id,
            reason=payload.correction_reason or "Birth profile version updated",
        )

    await record_audit_log(
        db,
        actor_user_id=actor.id,
        action="customer.birth_profile_recorded",
        resource_type="customer",
        resource_id=customer.id,
        ip_address=ip_address,
        details={"version": profile.version, "reason": payload.correction_reason},
    )
    await db.commit()
    await db.refresh(profile)
    return profile


async def add_customer_problem(
    db: AsyncSession,
    *,
    customer_id: uuid.UUID,
    payload: CustomerProblemCreate,
    actor: User,
) -> CustomerProblem:
    """Record a factual customer problem and consultation question."""
    customer = await ensure_customer_access(db, customer_id, actor)

    if payload.case_id is not None:
        case = (
            await db.execute(
                select(CustomerCase).where(
                    CustomerCase.id == payload.case_id,
                    CustomerCase.customer_id == customer.id,
                )
            )
        ).scalar_one_or_none()
        if case is None:
            raise NotFoundError(
                detail="Case not found for this customer",
                error_code="CASE_NOT_FOUND",
            )

    problem = CustomerProblem(
        customer_id=customer.id,
        case_id=payload.case_id,
        category=payload.category,
        problem_title=payload.problem_title,
        detailed_description=payload.detailed_description,
        problem_start_date=payload.problem_start_date,
        customer_question=payload.customer_question,
        priority=payload.priority,
        recorded_by=actor.id,
    )
    db.add(problem)
    await db.commit()
    await db.refresh(problem)
    return problem


async def record_customer_consent(
    db: AsyncSession,
    *,
    customer_id: uuid.UUID,
    payload: CustomerConsentCreate,
    actor: User,
    ip_address: str | None = None,
) -> CustomerConsent:
    """Record explicit customer consent (granted or revoked) for a processing purpose."""
    customer = await ensure_customer_access(db, customer_id, actor)
    now = datetime.now(UTC)

    consent = CustomerConsent(
        customer_id=customer.id,
        consent_type=payload.consent_type,
        granted=payload.granted,
        consent_text_version=payload.consent_text_version,
        captured_by=actor.id,
        ip_address=ip_address,
        notes=payload.notes,
        granted_at=now,
        revoked_at=None if payload.granted else now,
    )
    db.add(consent)
    await record_audit_log(
        db,
        actor_user_id=actor.id,
        action="customer.consent_recorded",
        resource_type="customer",
        resource_id=customer.id,
        ip_address=ip_address,
        details={
            "consent_type": payload.consent_type.value,
            "granted": payload.granted,
        },
    )
    await db.commit()
    await db.refresh(consent)
    return consent


async def has_active_consent(
    db: AsyncSession,
    customer_id: uuid.UUID,
    consent_type: ConsentType,
) -> bool:
    latest = (
        await db.execute(
            select(CustomerConsent)
            .where(
                CustomerConsent.customer_id == customer_id,
                CustomerConsent.consent_type == consent_type,
            )
            .order_by(CustomerConsent.granted_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    return bool(latest is not None and latest.granted and latest.revoked_at is None)


async def upload_customer_document(
    db: AsyncSession,
    *,
    customer_id: uuid.UUID,
    file: UploadFile,
    document_type: DocumentType,
    case_id: uuid.UUID | None,
    dominant_hand: str | None,
    notes: str | None,
    actor: User,
    ip_address: str | None = None,
) -> CustomerDocument:
    """Validate consent and file binary, then store customer document privately."""
    customer = await ensure_customer_access(db, customer_id, actor)

    if not await has_active_consent(db, customer.id, ConsentType.DATA_PROCESSING):
        raise AuthorizationError(
            detail="Active DATA_PROCESSING consent is required before uploading files",
            error_code="CONSENT_REQUIRED",
            details={"missing_consent": ConsentType.DATA_PROCESSING.value},
        )

    image_only = document_type in IMAGE_CONSENT_REQUIRED_TYPES
    if image_only and not await has_active_consent(
        db, customer.id, ConsentType.IMAGE_PROCESSING
    ):
        raise AuthorizationError(
            detail="Active IMAGE_PROCESSING consent is required before uploading palm or face photos",
            error_code="CONSENT_REQUIRED",
            details={"missing_consent": ConsentType.IMAGE_PROCESSING.value},
        )

    if case_id is not None:
        case = (
            await db.execute(
                select(CustomerCase).where(
                    CustomerCase.id == case_id,
                    CustomerCase.customer_id == customer.id,
                )
            )
        ).scalar_one_or_none()
        if case is None:
            raise NotFoundError(
                detail="Case not found for this customer",
                error_code="CASE_NOT_FOUND",
            )

    content = await file.read()
    content_type, width, height, checksum = validate_upload_content(
        content,
        file.content_type or "",
        image_only=image_only,
    )

    if dominant_hand is not None:
        normalized_hand = dominant_hand.strip().lower()
        if normalized_hand not in {"left", "right", "ambidextrous"}:
            raise ValidationError(
                detail="dominant_hand must be 'left', 'right', or 'ambidextrous'",
                error_code="INVALID_DOMINANT_HAND",
            )
        dominant_hand = normalized_hand

    storage = PrivateFileStorage()
    storage_key = storage.build_storage_key(customer.id, file.filename or "document")
    storage.save_bytes(storage_key, content)

    doc = CustomerDocument(
        customer_id=customer.id,
        case_id=case_id,
        document_type=document_type,
        dominant_hand=dominant_hand,
        file_name=file.filename or "document",
        content_type=content_type,
        file_size_bytes=len(content),
        storage_key=storage_key,
        sha256_checksum=checksum,
        width=width,
        height=height,
        uploaded_by=actor.id,
        notes=notes,
    )
    db.add(doc)
    await record_audit_log(
        db,
        actor_user_id=actor.id,
        action="customer.document_uploaded",
        resource_type="customer_document",
        resource_id=doc.id,
        ip_address=ip_address,
        details={
            "customer_id": str(customer.id),
            "document_type": document_type.value,
            "file_size_bytes": len(content),
        },
    )
    await db.commit()
    await db.refresh(doc)
    return doc


async def get_customer_history(
    db: AsyncSession,
    *,
    customer_id: uuid.UUID,
    actor: User,
) -> CustomerHistoryResponse:
    """Return consolidated profile, consent, problem, document, and correction history."""
    customer = await ensure_customer_access(db, customer_id, actor)

    birth_profiles = (
        (
            await db.execute(
                select(CustomerBirthProfile)
                .where(CustomerBirthProfile.customer_id == customer.id)
                .order_by(CustomerBirthProfile.version.desc())
            )
        )
        .scalars()
        .all()
    )
    consents = (
        (
            await db.execute(
                select(CustomerConsent)
                .where(CustomerConsent.customer_id == customer.id)
                .order_by(CustomerConsent.granted_at.desc())
            )
        )
        .scalars()
        .all()
    )
    problems = (
        (
            await db.execute(
                select(CustomerProblem)
                .where(CustomerProblem.customer_id == customer.id)
                .order_by(CustomerProblem.created_at.desc())
            )
        )
        .scalars()
        .all()
    )
    documents = (
        (
            await db.execute(
                select(CustomerDocument)
                .where(CustomerDocument.customer_id == customer.id)
                .order_by(CustomerDocument.created_at.desc())
            )
        )
        .scalars()
        .all()
    )
    corrections = (
        (
            await db.execute(
                select(CustomerProfileCorrection)
                .where(CustomerProfileCorrection.customer_id == customer.id)
                .order_by(CustomerProfileCorrection.created_at.desc())
            )
        )
        .scalars()
        .all()
    )
    case_ids = list(
        (
            await db.execute(
                select(CustomerCase.id)
                .where(CustomerCase.customer_id == customer.id)
                .order_by(CustomerCase.created_at.desc())
            )
        )
        .scalars()
        .all()
    )
    call_count = int(
        (
            await db.execute(
                select(func.count(CallLog.id)).where(
                    CallLog.customer_id == customer.id
                )
            )
        ).scalar_one()
        or 0
    )
    follow_up_count = int(
        (
            await db.execute(
                select(func.count(FollowUp.id)).where(
                    FollowUp.customer_id == customer.id
                )
            )
        ).scalar_one()
        or 0
    )

    return CustomerHistoryResponse(
        customer=CustomerResponse.model_validate(customer),
        birth_profiles=[
            BirthProfileResponse.model_validate(bp) for bp in birth_profiles
        ],
        consents=[CustomerConsentResponse.model_validate(c) for c in consents],
        problems=[CustomerProblemResponse.model_validate(p) for p in problems],
        documents=[CustomerDocumentResponse.model_validate(d) for d in documents],
        profile_corrections=[
            ProfileCorrectionResponse.model_validate(pc) for pc in corrections
        ],
        case_ids=case_ids,
        call_count=call_count,
        follow_up_count=follow_up_count,
    )
