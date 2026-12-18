"""REST API routes for Orders, Sandbox Razorpay Payments, Invoices, Delivery, Analytics, Settings & Public Store."""

import uuid
from datetime import UTC, datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header, Request, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.core.dependencies import require_any_staff, require_astrologer
from app.core.enums import (
    BirthTimeAccuracy,
    ConsentType,
    DeliveryStatus,
    OrderStatus,
    PaymentStatus,
)
from app.core.exceptions import NotFoundError, ValidationError
from app.integrations.geocoding.service import resolve_location
from app.integrations.storage.service import object_storage
from app.modules.commerce.models import (
    AppSetting,
    DeliveryLog,
    DownloadLog,
    Invoice,
    Order,
    PaymentRecord,
    SignedDownloadToken,
)
from app.modules.commerce.schemas import (
    DeliveryLogResponse,
    DeliverySendRequest,
    InvoiceResponse,
    OrderCreateRequest,
    OrderResponse,
    PaymentCreateOrderRequest,
    PaymentResponse,
    PaymentVerifyRequest,
    PublicCheckoutRequest,
    SettingPutRequest,
)
from app.modules.commerce.service import (
    _effective_razorpay_secret,
    compute_razorpay_signature,
    create_order_svc,
    create_payment_order_svc,
    get_analytics_summary_svc,
    process_webhook_svc,
    send_delivery_svc,
    verify_payment_svc,
)
from app.modules.customers.models import Customer, CustomerConsent
from app.modules.customers.service import has_active_consent
from app.modules.ebooks.models import EbookBook
from app.modules.ebooks.schemas import (
    EbookGenerateRequest,
    EbookResponse,
    PackageResponse,
    TemplateResponse,
)
from app.modules.ebooks.service import generate_ebook_svc, list_packages_svc, list_templates_svc
from app.modules.users.models import User
from app.modules.vedic.engine import run_vedic_module
from app.modules.vedic.schemas import DirectAstrologyRequest
from app.modules.vedic.service import resolve_birth_input
from app.utils.access import ensure_customer_access

router = APIRouter(tags=["Commerce, Payments, Delivery & Public Store"])


@router.post("/orders", response_model=OrderResponse)
async def create_order_endpoint(
    payload: OrderCreateRequest,
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> OrderResponse:
    row = await create_order_svc(
        db,
        customer_id=payload.customer_id,
        package_code=payload.package_code,
        ebook_id=payload.ebook_id,
        case_id=payload.case_id,
        discount_inr=payload.discount_inr,
        actor=current_user,
    )
    return OrderResponse.model_validate(row)


@router.get("/orders", response_model=list[OrderResponse])
async def list_orders_endpoint(
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[OrderResponse]:
    rows = (await db.execute(select(Order).order_by(Order.created_at.desc()).limit(100))).scalars().all()
    return [OrderResponse.model_validate(r) for r in rows]


@router.get("/orders/{order_id}", response_model=OrderResponse)
async def get_order_endpoint(
    order_id: uuid.UUID,
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> OrderResponse:
    row = (await db.execute(select(Order).where(Order.id == order_id))).scalar_one_or_none()
    if not row:
        raise NotFoundError(detail="Order not found", error_code="ORDER_NOT_FOUND")
    return OrderResponse.model_validate(row)


@router.post("/payments/create-order", response_model=PaymentResponse)
async def create_payment_order_endpoint(
    payload: PaymentCreateOrderRequest,
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> PaymentResponse:
    order = await db.get(Order, payload.order_id)
    if not order:
        raise NotFoundError(detail="Order not found", error_code="ORDER_NOT_FOUND")
    await ensure_customer_access(db, order.customer_id, current_user)
    pay = await create_payment_order_svc(db, order_id=payload.order_id, idempotency_key=payload.idempotency_key)
    return PaymentResponse.model_validate(pay)


@router.post("/payments/verify")
async def verify_payment_endpoint(
    payload: PaymentVerifyRequest,
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    checkout_order = await db.get(Order, payload.order_id)
    if not checkout_order:
        raise NotFoundError(detail="Order not found", error_code="ORDER_NOT_FOUND")
    await ensure_customer_access(db, checkout_order.customer_id, current_user)
    order, pay, inv = await verify_payment_svc(
        db,
        order_id=payload.order_id,
        razorpay_order_id=payload.razorpay_order_id,
        razorpay_payment_id=payload.razorpay_payment_id,
        razorpay_signature=payload.razorpay_signature,
        payment_method=payload.payment_method,
    )
    return {
        "verified": True,
        "order": OrderResponse.model_validate(order).model_dump(mode="json"),
        "payment": PaymentResponse.model_validate(pay).model_dump(mode="json"),
        "invoice": InvoiceResponse.model_validate(inv).model_dump(mode="json"),
    }


@router.post("/payments/{order_id}/sandbox-simulate")
async def sandbox_simulate_payment_endpoint(
    order_id: uuid.UUID,
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """Sandbox-only helper computing a valid test HMAC signature and running standard verify_payment_svc."""
    if settings.APP_ENV == "production" or settings.RAZORPAY_MODE != "sandbox":
        raise ValidationError(detail="Sandbox simulation disabled outside sandbox test mode", error_code="SANDBOX_ONLY")
    checkout_order = await db.get(Order, order_id)
    if not checkout_order:
        raise NotFoundError(detail="Order not found", error_code="ORDER_NOT_FOUND")
    await ensure_customer_access(db, checkout_order.customer_id, current_user)
    pay = await create_payment_order_svc(db, order_id=order_id)
    pay_id = f"pay_sandbox_{uuid.uuid4().hex[:10]}"
    sig = compute_razorpay_signature(pay.razorpay_order_id, pay_id, _effective_razorpay_secret())
    order, pay, inv = await verify_payment_svc(
        db,
        order_id=order_id,
        razorpay_order_id=pay.razorpay_order_id,
        razorpay_payment_id=pay_id,
        razorpay_signature=sig,
        payment_method="razorpay_sandbox_upi",
    )
    return {
        "sandbox": True,
        "order": OrderResponse.model_validate(order).model_dump(mode="json"),
        "payment": PaymentResponse.model_validate(pay).model_dump(mode="json"),
        "invoice": InvoiceResponse.model_validate(inv).model_dump(mode="json"),
    }


@router.post("/payments/webhook")
async def payment_webhook_endpoint(
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
    x_razorpay_signature: Annotated[str, Header()] = "",
) -> dict[str, Any]:
    raw = await request.body()
    payload = await request.json()
    return await process_webhook_svc(db, raw_body=raw, signature_header=x_razorpay_signature, payload=payload)


@router.post("/payments/{order_id}/refund", response_model=OrderResponse)
async def refund_order_endpoint(
    order_id: uuid.UUID,
    current_user: Annotated[User, Depends(require_astrologer)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> OrderResponse:
    order = (await db.execute(select(Order).where(Order.id == order_id))).scalar_one_or_none()
    if not order:
        raise NotFoundError(detail="Order not found", error_code="ORDER_NOT_FOUND")
    order.payment_status = PaymentStatus.REFUNDED
    order.order_status = OrderStatus.REFUNDED
    await db.commit()
    await db.refresh(order)
    return OrderResponse.model_validate(order)


@router.get("/payments", response_model=list[PaymentResponse])
async def list_payments_endpoint(
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[PaymentResponse]:
    rows = (await db.execute(select(PaymentRecord).order_by(PaymentRecord.created_at.desc()).limit(100))).scalars().all()
    return [PaymentResponse.model_validate(r) for r in rows]


@router.get("/invoices", response_model=list[InvoiceResponse])
async def list_invoices_endpoint(
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[InvoiceResponse]:
    rows = (await db.execute(select(Invoice).order_by(Invoice.issued_at.desc()).limit(100))).scalars().all()
    return [InvoiceResponse.model_validate(r) for r in rows]


@router.get("/invoices/{invoice_id}/download")
async def download_invoice_endpoint(
    invoice_id: uuid.UUID,
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> Response:
    inv = (await db.execute(select(Invoice).where(Invoice.id == invoice_id))).scalar_one_or_none()
    if not inv or not inv.pdf_storage_key:
        raise NotFoundError(detail="Invoice PDF not found", error_code="INVOICE_NOT_FOUND")
    return Response(
        content=object_storage.read_bytes(inv.pdf_storage_key),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{inv.invoice_number}.pdf"'},
    )


@router.post("/delivery/send", response_model=DeliveryLogResponse)
async def send_delivery_endpoint(
    payload: DeliverySendRequest,
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> DeliveryLogResponse:
    log = await send_delivery_svc(
        db,
        ebook_id=payload.ebook_id,
        order_id=payload.order_id,
        channel=payload.channel,
        recipient=payload.recipient,
        custom_message=payload.custom_message,
        actor=current_user,
    )
    return DeliveryLogResponse.model_validate(log)


@router.get("/delivery/logs", response_model=list[DeliveryLogResponse])
async def list_delivery_logs_endpoint(
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[DeliveryLogResponse]:
    rows = (await db.execute(select(DeliveryLog).order_by(DeliveryLog.created_at.desc()).limit(100))).scalars().all()
    return [DeliveryLogResponse.model_validate(r) for r in rows]


@router.post("/delivery/logs/{log_id}/retry", response_model=DeliveryLogResponse)
async def retry_delivery_endpoint(
    log_id: uuid.UUID,
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> DeliveryLogResponse:
    log = (await db.execute(select(DeliveryLog).where(DeliveryLog.id == log_id))).scalar_one_or_none()
    if not log:
        raise NotFoundError(detail="Delivery log not found", error_code="DELIVERY_NOT_FOUND")
    if log.status not in (DeliveryStatus.FAILED, DeliveryStatus.SENT_SANDBOX):
        raise ValidationError(detail="Only failed or sandbox delivery attempts can be retried", error_code="DELIVERY_RETRY_UNAVAILABLE")
    retry = await send_delivery_svc(
        db, ebook_id=log.ebook_id, order_id=log.order_id, channel=log.channel.value,
        recipient=log.recipient, custom_message=None, actor=current_user,
    )
    retry.retry_count = log.retry_count + 1
    await db.commit()
    await db.refresh(retry)
    return DeliveryLogResponse.model_validate(retry)


@router.get("/analytics/summary")
async def analytics_summary_endpoint(
    current_user: Annotated[User, Depends(require_astrologer)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    return await get_analytics_summary_svc(db)


@router.get("/admin/users")
async def list_users_endpoint(
    current_user: Annotated[User, Depends(require_astrologer)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[dict[str, Any]]:
    rows = (await db.execute(select(User).order_by(User.created_at.asc()))).scalars().all()
    return [
        {
            "id": str(u.id),
            "employee_code": u.employee_code,
            "full_name": u.full_name,
            "email": u.email,
            "role": u.role.value,
            "is_active": u.is_active,
            "last_login": u.last_login.isoformat() if u.last_login else None,
        }
        for u in rows
    ]


@router.get("/settings")
async def list_settings_endpoint(
    current_user: Annotated[User, Depends(require_astrologer)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    rows = (await db.execute(select(AppSetting))).scalars().all()
    return {
        "settings": {r.setting_key: r.setting_value for r in rows},
        "modes": {
            "razorpay": settings.RAZORPAY_MODE,
            "whatsapp": settings.WHATSAPP_MODE,
            "email": settings.EMAIL_MODE,
        },
    }


@router.put("/settings")
async def put_setting_endpoint(
    payload: SettingPutRequest,
    current_user: Annotated[User, Depends(require_astrologer)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    row = (await db.execute(select(AppSetting).where(AppSetting.setting_key == payload.setting_key))).scalar_one_or_none()
    if row:
        row.setting_value = payload.setting_value
    else:
        row = AppSetting(setting_key=payload.setting_key, setting_value=payload.setting_value)
        db.add(row)
    await db.commit()
    return {"setting_key": row.setting_key, "setting_value": row.setting_value}


# ==============================================================================
# PUBLIC CUSTOMER WEBSITE ENDPOINTS (NO AUTH FOR BROWSING / CHECKOUT / SIGNED DL)
# ==============================================================================


@router.get("/public/packages", response_model=list[PackageResponse])
async def public_packages_endpoint(db: Annotated[AsyncSession, Depends(get_db)]) -> list[PackageResponse]:
    return [PackageResponse.model_validate(x) for x in await list_packages_svc(db, active_only=True)]


@router.get("/public/templates", response_model=list[TemplateResponse])
async def public_templates_endpoint(db: Annotated[AsyncSession, Depends(get_db)]) -> list[TemplateResponse]:
    return [TemplateResponse.model_validate(x) for x in await list_templates_svc(db, active_only=True)]


@router.post("/public/kundli-preview")
async def public_kundli_preview_endpoint(
    payload: DirectAstrologyRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """Limited unauthenticated Kundli preview using validated birth coordinates."""
    birth_input, _, _ = await resolve_birth_input(db, payload, actor=None)
    vedic = run_vedic_module(birth_input)
    d = vedic.data or {}
    return {
        "lagna": d.get("lagna"),
        "janam_rashi": d.get("janam_rashi"),
        "sun_sign": d.get("sun_sign"),
        "janam_nakshatra": d.get("janam_nakshatra"),
        "chart_layouts": d.get("chart_layouts"),
    }


@router.post("/public/checkout")
async def public_checkout_endpoint(
    payload: PublicCheckoutRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """Public storefront checkout creating customer, sandbox payment order & watermarked preview eBook."""
    if not payload.data_processing_consent:
        raise ValidationError(detail="Data processing consent is required", error_code="CONSENT_REQUIRED")
    lat, lon, tz = payload.latitude, payload.longitude, payload.iana_timezone
    if lat is None or lon is None or not tz:
        loc = await resolve_location(payload.birth_place)
        lat = float(loc["latitude"])
        lon = float(loc["longitude"])
        tz = str(loc["iana_timezone"])

    staff = (await db.execute(select(User).limit(1))).scalar_one()
    cust = Customer(
        customer_code=f"CUST-{datetime.now(UTC).strftime('%y%m%d')}-{uuid.uuid4().hex[:6].upper()}",
        full_name=payload.full_name,
        mobile_number=payload.mobile_number,
        email=payload.email,
        date_of_birth=payload.date_of_birth,
        birth_time=payload.birth_time,
        birth_time_accuracy=BirthTimeAccuracy.EXACT if payload.birth_time else BirthTimeAccuracy.UNKNOWN,
        birth_place=payload.birth_place,
        latitude=lat,
        longitude=lon,
        iana_timezone=tz,
        preferred_language=payload.language,
        created_by=staff.id,
    )
    db.add(cust)
    await db.flush()
    db.add(
        CustomerConsent(
            customer_id=cust.id,
            consent_type="data_processing",
            granted=True,
            consent_text_version="v1.0",
            captured_by=staff.id,
        )
    )
    await db.commit()

    ebook, _ = await generate_ebook_svc(
        db,
        payload=EbookGenerateRequest(
            customer_id=cust.id,
            package_code=payload.package_code,
            language=payload.language,
            design_theme=payload.design_theme,
            title=f"{payload.full_name} — {payload.package_code} Personalized Vedic eBook",
        ),
        actor=None,
        bypass_access=True,
    )
    order = await create_order_svc(db, customer_id=cust.id, package_code=payload.package_code, ebook_id=ebook.id)
    pay = await create_payment_order_svc(db, order_id=order.id)
    return {
        "order": OrderResponse.model_validate(order).model_dump(mode="json"),
        "payment": PaymentResponse.model_validate(pay).model_dump(mode="json"),
        "ebook": EbookResponse.model_validate(ebook).model_dump(mode="json"),
        "preview_url": f"/api/v1/public/preview/{ebook.id}",
    }


@router.get("/public/preview/{ebook_id}")
async def public_watermarked_preview_endpoint(
    ebook_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> Response:
    """Serve strictly watermarked unpaid preview PDF (locked Month 2..N)."""
    ebook = (await db.execute(select(EbookBook).where(EbookBook.id == ebook_id))).scalar_one_or_none()
    if not ebook or not ebook.preview_pdf_key:
        raise NotFoundError(detail="Preview PDF not found", error_code="PREVIEW_NOT_FOUND")
    if ebook.life_analysis_run_id and not await has_active_consent(db, ebook.customer_id, ConsentType.REPORT_SHARING):
        raise NotFoundError(detail="Preview PDF not found", error_code="PREVIEW_NOT_FOUND")
    db.add(DownloadLog(ebook_id=ebook.id, customer_id=ebook.customer_id, is_preview=True))
    await db.commit()
    return Response(
        content=object_storage.read_bytes(ebook.preview_pdf_key),
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="{ebook.ebook_code}-PREVIEW.pdf"', "Cache-Control": "private, no-store"},
    )


@router.get("/public/orders/{order_number}")
async def public_order_status_endpoint(
    order_number: str,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> OrderResponse:
    row = (await db.execute(select(Order).where(Order.order_number == order_number))).scalar_one_or_none()
    if not row:
        raise NotFoundError(detail="Order not found", error_code="ORDER_NOT_FOUND")
    return OrderResponse.model_validate(row)


@router.get("/public/download/{token}")
async def public_signed_download_endpoint(
    token: str,
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> Response:
    """Download unlocked full eBook ONLY via non-expired token backed by verified PAID order."""
    tok = (await db.execute(select(SignedDownloadToken).where(SignedDownloadToken.token == token))).scalar_one_or_none()
    if not tok:
        raise NotFoundError(detail="Download link invalid or not found", error_code="INVALID_DOWNLOAD_TOKEN")
    expires_at = tok.expires_at if tok.expires_at.tzinfo else tok.expires_at.replace(tzinfo=UTC)
    if expires_at < datetime.now(UTC):
        raise ValidationError(detail="Download link has expired", error_code="DOWNLOAD_LINK_EXPIRED")
    order = await db.get(Order, tok.order_id) if tok.order_id else None
    if not order or order.ebook_id != tok.ebook_id or order.customer_id != tok.customer_id or order.payment_status != PaymentStatus.PAID:
        raise ValidationError(detail="Payment required before downloading full eBook", error_code="PAYMENT_REQUIRED")

    ebook = (await db.execute(select(EbookBook).where(EbookBook.id == tok.ebook_id))).scalar_one_or_none()
    if not ebook or not ebook.final_pdf_key:
        raise NotFoundError(detail="eBook PDF not found", error_code="EBOOK_NOT_FOUND")
    if ebook.life_analysis_run_id and not await has_active_consent(db, ebook.customer_id, ConsentType.REPORT_SHARING):
        raise ValidationError(detail="Customer report-sharing consent is required", error_code="REPORT_SHARING_REQUIRED")
    tok.download_count += 1
    db.add(
        DownloadLog(
            ebook_id=ebook.id,
            order_id=tok.order_id,
            customer_id=tok.customer_id,
            is_preview=False,
            ip_address=request.client.host if request.client else None,
        )
    )
    await db.commit()
    return Response(
        content=object_storage.read_bytes(ebook.final_pdf_key),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{ebook.ebook_code}.pdf"', "Cache-Control": "private, no-store"},
    )
