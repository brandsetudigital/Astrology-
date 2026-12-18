"""Services for Orders, Sandbox Razorpay HMAC Verification, Invoices, Delivery & Public Checkout."""

import hashlib
import hmac
import re
import secrets
import smtplib
import ssl
import uuid
from datetime import UTC, datetime, timedelta
from email.message import EmailMessage
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import httpx
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.core.config import settings
from app.core.enums import (
    ConsentType,
    DeliveryChannel,
    DeliveryStatus,
    OrderStatus,
    PaymentStatus,
)
from app.core.exceptions import AuthorizationError, NotFoundError, ValidationError
from app.integrations.storage.service import object_storage
from app.modules.commerce.models import (
    DeliveryLog,
    DownloadLog,
    Invoice,
    Order,
    PaymentRecord,
    SignedDownloadToken,
)
from app.modules.customers.models import Customer
from app.modules.customers.service import has_active_consent
from app.modules.ebooks.models import EbookBook, EbookPackage
from app.modules.ebooks.service import ensure_default_catalog
from app.modules.users.models import User
from app.utils.access import ensure_customer_access


def _effective_razorpay_secret() -> str:
    if settings.RAZORPAY_KEY_SECRET:
        return settings.RAZORPAY_KEY_SECRET
    if settings.APP_ENV != "production" and settings.RAZORPAY_MODE == "sandbox":
        return "sandbox-razorpay-key-secret"
    raise ValidationError(detail="RAZORPAY_KEY_SECRET not configured", error_code="GATEWAY_NOT_CONFIGURED")


def _effective_webhook_secret() -> str:
    if settings.RAZORPAY_WEBHOOK_SECRET:
        return settings.RAZORPAY_WEBHOOK_SECRET
    if settings.APP_ENV != "production" and settings.RAZORPAY_MODE == "sandbox":
        return "sandbox-razorpay-webhook-secret"
    raise ValidationError(detail="RAZORPAY_WEBHOOK_SECRET not configured", error_code="GATEWAY_NOT_CONFIGURED")


def compute_razorpay_signature(order_id: str, payment_id: str, secret: str) -> str:
    msg = f"{order_id}|{payment_id}".encode("utf-8")
    return hmac.new(secret.encode("utf-8"), msg, hashlib.sha256).hexdigest()


async def create_order_svc(
    db: AsyncSession,
    *,
    customer_id: uuid.UUID,
    package_code: str,
    ebook_id: uuid.UUID | None = None,
    case_id: uuid.UUID | None = None,
    discount_inr: float = 0.0,
    actor: User | None = None,
) -> Order:
    await ensure_default_catalog(db)
    cust = (await db.execute(select(Customer).where(Customer.id == customer_id))).scalar_one_or_none()
    if not cust:
        raise NotFoundError(detail="Customer not found", error_code="CUSTOMER_NOT_FOUND")
    if actor is not None:
        await ensure_customer_access(db, customer_id, actor)
    pkg = (await db.execute(select(EbookPackage).where(EbookPackage.code == package_code))).scalar_one_or_none()
    if not pkg or not pkg.is_active:
        raise NotFoundError(detail=f"Package '{package_code}' not found", error_code="PACKAGE_NOT_FOUND")
    if ebook_id:
        ebook = await db.get(EbookBook, ebook_id)
        if (
            not ebook or ebook.customer_id != cust.id or ebook.package_id != pkg.id
            or (case_id is not None and ebook.case_id != case_id)
        ):
            raise ValidationError(detail="This book does not match the customer, case and package.", error_code="ORDER_BOOK_MISMATCH")

    # Always compute price server-side from EbookPackage
    gross = float(pkg.price_inr)
    net = max(0.0, round(gross - float(discount_inr), 2))
    order = Order(
        order_number=f"ORD-{datetime.now(UTC).strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}",
        customer_id=cust.id,
        package_id=pkg.id,
        ebook_id=ebook_id,
        case_id=case_id,
        duration_months=pkg.duration_months,
        amount_inr=gross,
        discount_inr=float(discount_inr),
        net_amount_inr=net,
        currency="INR",
        order_status=OrderStatus.PAYMENT_PENDING,
        payment_status=PaymentStatus.PENDING,
        delivery_status="pending",
        created_by=actor.id if actor else None,
    )
    db.add(order)
    await db.commit()
    await db.refresh(order)
    return order


async def create_payment_order_svc(
    db: AsyncSession,
    *,
    order_id: uuid.UUID,
    idempotency_key: str | None = None,
) -> PaymentRecord:
    if settings.RAZORPAY_MODE != "sandbox" or settings.APP_ENV == "production":
        raise ValidationError(detail="External payment processing is disabled", error_code="GATEWAY_NOT_CONFIGURED")
    order = (await db.execute(select(Order).where(Order.id == order_id).with_for_update())).scalar_one_or_none()
    if not order:
        raise NotFoundError(detail="Order not found", error_code="ORDER_NOT_FOUND")

    idem = idempotency_key or f"idem_{order.id}"
    existing = (await db.execute(select(PaymentRecord).where(PaymentRecord.idempotency_key == idem))).scalar_one_or_none()
    if existing:
        if existing.order_id != order.id:
            raise ValidationError(detail="Payment key already used for another order", error_code="PAYMENT_KEY_CONFLICT")
        if existing.provider != "razorpay_sandbox":
            raise ValidationError(detail="External payment processing is disabled", error_code="GATEWAY_NOT_CONFIGURED")
        return existing

    rzp_order_id = f"order_sandbox_{uuid.uuid4().hex[:14]}"
    payment_link_url = f"{settings.PUBLIC_BASE_URL}/orders?pay_order={order.order_number}&rzp={rzp_order_id}"
    pay = PaymentRecord(
        order_id=order.id,
        provider="razorpay_sandbox",
        razorpay_order_id=rzp_order_id,
        payment_link_url=payment_link_url,
        amount_paise=int(round(order.net_amount_inr * 100)),
        currency=order.currency,
        status=PaymentStatus.PENDING,
        idempotency_key=idem,
        signature_verified=False,
    )
    db.add(pay)
    await db.commit()
    await db.refresh(pay)
    return pay


def _build_invoice_pdf_bytes(inv: Invoice, order: Order, cust: Customer) -> bytes:
    from fpdf import FPDF  # type: ignore[import-not-found]

    from app.modules.reports.pdf_generator import (
        _FONT_BOLD_CANDIDATES,
        _FONT_REGULAR_CANDIDATES,
        _safe,
    )

    reg_font = next((p for p in _FONT_REGULAR_CANDIDATES if Path(p).exists()), None)
    bold_font = next((p for p in _FONT_BOLD_CANDIDATES if Path(p).exists()), reg_font)

    pdf = FPDF()
    font_key = "Helvetica"
    if reg_font is not None:
        pdf.add_font("UniFont", "", str(reg_font))
        pdf.add_font("UniFont", "B", str(bold_font))
        font_key = "UniFont"

    pdf.add_page()
    pdf.set_fill_color(11, 16, 38)
    pdf.set_text_color(248, 231, 176)
    pdf.set_font(font_key, "B", 14)
    pdf.cell(190, 12, _safe(f"ideologyby_osho - TAX INVOICE ({inv.invoice_number})"), fill=True, new_x="LMARGIN", new_y="NEXT")
    pdf.set_text_color(30, 41, 59)
    pdf.ln(8)
    pdf.set_font(font_key, "", 11)
    for line in (
        f"Invoice Number: {inv.invoice_number}",
        f"Order Number:   {order.order_number}",
        f"Customer:       {cust.full_name} ({cust.mobile_number})",
        f"Duration:       {order.duration_months}-Month Personalized Vedic Astrology eBook",
        f"Subtotal:       INR {inv.subtotal_inr:.2f}",
        f"Tax:            INR {inv.tax_inr:.2f}",
        f"Total Paid:     INR {inv.total_inr:.2f}",
        f"Issued At:      {(inv.issued_at or datetime.now(UTC)).strftime('%Y-%m-%d %H:%M UTC')}",
    ):
        pdf.cell(190, 8, _safe(line), new_x="LMARGIN", new_y="NEXT")
    return bytes(pdf.output())


async def _issue_invoice_if_missing(db: AsyncSession, order: Order, pay: PaymentRecord) -> Invoice:
    existing = (await db.execute(select(Invoice).where(Invoice.order_id == order.id))).scalar_one_or_none()
    if existing:
        return existing
    cust = (await db.execute(select(Customer).where(Customer.id == order.customer_id))).scalar_one()
    inv = Invoice(
        invoice_number=f"INV-{datetime.now(UTC).strftime('%Y%m%d')}-{uuid.uuid4().hex[:5].upper()}",
        order_id=order.id,
        payment_id=pay.id,
        customer_id=order.customer_id,
        subtotal_inr=order.net_amount_inr,
        tax_inr=0.0,
        total_inr=order.net_amount_inr,
        issued_at=datetime.now(UTC),
    )
    inv_bytes = _build_invoice_pdf_bytes(inv, order, cust)
    key = f"invoices/{cust.id}/{inv.invoice_number}.pdf"
    object_storage.save_bytes(key, inv_bytes, content_type="application/pdf")
    inv.pdf_storage_key = key
    db.add(inv)
    await db.flush()
    return inv


async def verify_payment_svc(
    db: AsyncSession,
    *,
    order_id: uuid.UUID,
    razorpay_order_id: str,
    razorpay_payment_id: str,
    razorpay_signature: str,
    payment_method: str = "upi",
) -> tuple[Order, PaymentRecord, Invoice]:
    order = (await db.execute(select(Order).where(Order.id == order_id).with_for_update())).scalar_one_or_none()
    if not order:
        raise NotFoundError(detail="Order not found", error_code="ORDER_NOT_FOUND")
    pay = (await db.execute(select(PaymentRecord).where(PaymentRecord.razorpay_order_id == razorpay_order_id))).scalar_one_or_none()
    if not pay or pay.order_id != order.id:
        raise NotFoundError(detail="Payment order mismatch", error_code="PAYMENT_NOT_FOUND")
    if pay.provider != "razorpay_sandbox" or settings.RAZORPAY_MODE != "sandbox" or settings.APP_ENV == "production":
        raise ValidationError(detail="External payment processing is disabled", error_code="GATEWAY_NOT_CONFIGURED")
    if order.payment_status == PaymentStatus.REFUNDED:
        raise ValidationError(detail="This order has been refunded", error_code="PAYMENT_REFUNDED")

    secret = _effective_razorpay_secret()
    expected_sig = compute_razorpay_signature(razorpay_order_id, razorpay_payment_id, secret)
    if not hmac.compare_digest(expected_sig, razorpay_signature.strip()):
        raise ValidationError(detail="Invalid Razorpay payment signature", error_code="INVALID_PAYMENT_SIGNATURE")
    if pay.status == PaymentStatus.PAID and pay.signature_verified:
        if pay.razorpay_payment_id != razorpay_payment_id:
            raise ValidationError(detail="This order already has a verified payment", error_code="PAYMENT_ALREADY_VERIFIED")
        inv = await _issue_invoice_if_missing(db, order, pay)
        await db.commit()
        return order, pay, inv

    pay.razorpay_payment_id = razorpay_payment_id
    pay.razorpay_signature = razorpay_signature
    pay.signature_verified = True
    pay.status = PaymentStatus.PAID
    order.payment_status = PaymentStatus.PAID
    order.order_status = OrderStatus.REPORT_READY if order.ebook_id else OrderStatus.PAYMENT_VERIFIED
    order.payment_method = payment_method
    inv = await _issue_invoice_if_missing(db, order, pay)
    await db.commit()
    await db.refresh(order)
    await db.refresh(pay)
    return order, pay, inv


async def process_webhook_svc(
    db: AsyncSession,
    *,
    raw_body: bytes,
    signature_header: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    if settings.RAZORPAY_MODE != "sandbox" or settings.APP_ENV == "production":
        raise ValidationError(detail="External payment processing is disabled", error_code="GATEWAY_NOT_CONFIGURED")
    secret = _effective_webhook_secret()
    expected = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, signature_header.strip()):
        raise AuthorizationError(detail="Invalid webhook signature", error_code="INVALID_WEBHOOK_SIGNATURE")

    event_id = str(payload.get("event_id") or payload.get("id") or "")
    if len(event_id) > 96:
        raise ValidationError(detail="Invalid webhook event identifier", error_code="INVALID_WEBHOOK_EVENT")
    if event_id:
        dup = (await db.execute(select(PaymentRecord).where(PaymentRecord.webhook_event_id == event_id))).scalar_one_or_none()
        if dup:
            return {"status": "duplicate_ignored", "event_id": event_id}

    rzp_order_id = str(payload.get("razorpay_order_id") or "")
    rzp_pay_id = str(payload.get("razorpay_payment_id") or "")
    if not rzp_order_id or not rzp_pay_id:
        raise ValidationError(detail="Missing payment identifiers", error_code="INVALID_WEBHOOK_EVENT")
    pay = (await db.execute(select(PaymentRecord).where(PaymentRecord.razorpay_order_id == rzp_order_id))).scalar_one_or_none()
    if not pay:
        return {"status": "ignored_unknown_order", "razorpay_order_id": rzp_order_id}
    if pay.provider != "razorpay_sandbox":
        return {"status": "ignored_provider"}
    order = (await db.execute(select(Order).where(Order.id == pay.order_id).with_for_update())).scalar_one()
    await db.refresh(pay)
    if order.payment_status in {PaymentStatus.PAID, PaymentStatus.REFUNDED}:
        return {"status": "duplicate_ignored", "event_id": event_id}

    if event_id:
        pay.webhook_event_id = event_id
    pay.razorpay_payment_id = rzp_pay_id
    pay.signature_verified = True
    pay.status = PaymentStatus.PAID
    pay.raw_payload = {"event": payload.get("event"), "order_id": rzp_order_id, "payment_id": rzp_pay_id}

    order.payment_status = PaymentStatus.PAID
    order.order_status = OrderStatus.REPORT_READY if order.ebook_id else OrderStatus.PAYMENT_VERIFIED
    order.payment_method = "razorpay_sandbox"
    await _issue_invoice_if_missing(db, order, pay)
    await db.commit()
    return {"status": "processed", "order_number": order.order_number}


async def create_signed_download_token_svc(
    db: AsyncSession,
    *,
    ebook_id: uuid.UUID,
    order_id: uuid.UUID | None,
    customer_id: uuid.UUID,
    ttl_hours: int = 72,
) -> SignedDownloadToken:
    tok = SignedDownloadToken(
        token=secrets.token_urlsafe(32),
        ebook_id=ebook_id,
        order_id=order_id,
        customer_id=customer_id,
        expires_at=datetime.now(UTC) + timedelta(hours=ttl_hours),
    )
    db.add(tok)
    await db.flush()
    return tok


async def send_delivery_svc(
    db: AsyncSession,
    *,
    ebook_id: uuid.UUID,
    order_id: uuid.UUID | None,
    channel: str,
    recipient: str | None,
    custom_message: str | None,
    actor: User,
) -> DeliveryLog:
    ebook = (await db.execute(select(EbookBook).where(EbookBook.id == ebook_id))).scalar_one_or_none()
    if not ebook:
        raise NotFoundError(detail="eBook not found", error_code="EBOOK_NOT_FOUND")
    await ensure_customer_access(db, ebook.customer_id, actor)
    cust = (await db.execute(select(Customer).where(Customer.id == ebook.customer_id))).scalar_one()
    order = (await db.execute(select(Order).where(Order.id == order_id))).scalar_one_or_none() if order_id else None

    if not order or order.payment_status != PaymentStatus.PAID or order.ebook_id != ebook.id or order.customer_id != cust.id:
        raise ValidationError(detail="Cannot deliver unlocked eBook before payment verification", error_code="PAYMENT_REQUIRED")
    if not ebook.final_pdf_key:
        raise ValidationError(detail="Generate the final report before delivery", error_code="EBOOK_NOT_READY")
    mode = {"email": settings.EMAIL_MODE, "whatsapp": settings.WHATSAPP_MODE, "signed_link": "link"}[channel]
    if mode == "sandbox" and settings.APP_ENV == "production":
        raise ValidationError(detail="Configure a delivery provider", error_code="DELIVERY_NOT_CONFIGURED")
    if (mode != "sandbox" or ebook.life_analysis_run_id) and not await has_active_consent(db, cust.id, ConsentType.REPORT_SHARING):
        raise ValidationError(detail="Customer report-sharing consent is required", error_code="REPORT_SHARING_REQUIRED")
    if mode != "sandbox" and urlparse(settings.PUBLIC_BASE_URL).scheme != "https":
        raise ValidationError(detail="Delivery requires a public HTTPS URL", error_code="DELIVERY_NOT_CONFIGURED")

    tok = await create_signed_download_token_svc(db, ebook_id=ebook.id, order_id=order.id, customer_id=cust.id)
    signed_url = f"{settings.PUBLIC_BASE_URL}/api/v1/public/download/{tok.token}"

    default_recipient = cust.email if channel == "email" else cust.mobile_number
    target = recipient or default_recipient
    if not target or (mode != "sandbox" and target != default_recipient):
        raise ValidationError(detail="Use the customer's registered contact details for delivery", error_code="INVALID_DELIVERY_RECIPIENT")
    msg = (
        f"Hello {cust.full_name},\n\n"
        f"Your personalized {ebook.duration_months}-Month Vedic Astrology eBook is ready.\n"
        f"Thank you for choosing ideologyby_osho.\n\n"
        f"Download your personalized report:\n{signed_url}\n\n"
        f"Best Regards,\nideologyby_osho"
    )
    if custom_message:
        msg = f"{custom_message}\n\n{signed_url}"
    status = DeliveryStatus.SENT_SANDBOX if mode == "sandbox" else DeliveryStatus.QUEUED
    log = DeliveryLog(
        order_id=order.id,
        ebook_id=ebook.id,
        customer_id=cust.id,
        channel=DeliveryChannel(channel),
        recipient=target,
        message_body=msg,
        signed_url=signed_url,
        status=status,
        provider_response={"mode": mode},
        sent_by=actor.id,
    )
    db.add(log)
    await db.commit()
    await db.refresh(log)
    if mode == "live":
        try:
            await _deliver_live(channel, target, msg, signed_url)
        except (httpx.HTTPError, OSError, smtplib.SMTPException, ValueError) as exc:
            log.status = DeliveryStatus.FAILED
            log.provider_response = {"mode": "live", "error": type(exc).__name__}
            order.delivery_status = "failed"
        else:
            log.status = DeliveryStatus.SENT
    elif mode == "link":
        log.status = DeliveryStatus.QUEUED
    elif mode != "sandbox":
        log.status = DeliveryStatus.FAILED
        log.provider_response = {"mode": mode, "error": "unsupported_mode"}
    if log.status == DeliveryStatus.SENT:
        order.delivery_status = log.status.value
        order.order_status = OrderStatus.DELIVERED
    elif log.status == DeliveryStatus.SENT_SANDBOX:
        order.delivery_status = log.status.value
    await db.commit()
    await db.refresh(log)
    return log


def _send_email(recipient: str, text: str) -> None:
    if not settings.SMTP_HOST or not settings.SMTP_FROM_EMAIL or "@" not in recipient:
        raise ValueError("SMTP delivery configuration is incomplete")
    message = EmailMessage()
    message["Subject"] = "आपकी व्यक्तिगत कुंडली तैयार है"
    message["From"] = settings.SMTP_FROM_EMAIL
    message["To"] = recipient
    message.set_content(text)
    tls = ssl.create_default_context()
    if settings.SMTP_PORT == 465:
        session = smtplib.SMTP_SSL(settings.SMTP_HOST, settings.SMTP_PORT, timeout=12, context=tls)
    else:
        session = smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=12)
    with session:
        if settings.SMTP_PORT != 465:
            session.starttls(context=tls)
        if settings.SMTP_USER:
            session.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
        session.send_message(message)


async def _deliver_live(channel: str, recipient: str, text: str, signed_url: str) -> None:
    if channel == "email":
        await run_in_threadpool(_send_email, recipient, text)
        return
    phone_id = settings.WHATSAPP_PHONE_NUMBER_ID
    version = settings.WHATSAPP_API_VERSION
    number = re.sub(r"[+ .()-]", "", recipient)
    if (
        not phone_id.isdecimal() or not re.fullmatch(r"v\d+\.\d+", version)
        or not settings.WHATSAPP_ACCESS_TOKEN or not settings.WHATSAPP_REPORT_TEMPLATE
        or not re.fullmatch(r"[1-9]\d{10,14}", number)
    ):
        raise ValueError("WhatsApp template or international recipient configuration is incomplete")
    async with httpx.AsyncClient(timeout=12) as client:
        response = await client.post(
            f"https://graph.facebook.com/{version}/{phone_id}/messages",
            headers={"Authorization": f"Bearer {settings.WHATSAPP_ACCESS_TOKEN}"},
            json={"messaging_product": "whatsapp", "to": number, "type": "template", "template": {
                "name": settings.WHATSAPP_REPORT_TEMPLATE, "language": {"code": settings.WHATSAPP_REPORT_TEMPLATE_LANGUAGE},
                "components": [{"type": "body", "parameters": [{"type": "text", "text": signed_url}]}],
            }},
        )
        response.raise_for_status()


async def get_analytics_summary_svc(db: AsyncSession) -> dict[str, Any]:
    today = datetime.now(UTC).date()
    month_ym = (today.year, today.month)

    cust_dates = (await db.execute(select(Customer.created_at).where(Customer.is_deleted.is_(False)))).scalars().all()
    total_customers = len(cust_dates)
    todays_customers = sum(1 for dt in cust_dates if dt and dt.date() == today)

    total_ebooks = int((await db.execute(select(func.count(EbookBook.id)))).scalar_one() or 0)
    total_orders = int((await db.execute(select(func.count(Order.id)))).scalar_one() or 0)
    pending_payments = int((await db.execute(select(func.count(Order.id)).where(Order.payment_status == PaymentStatus.PENDING))).scalar_one() or 0)

    paid_rows = (
        await db.execute(
            select(Order.duration_months, Order.net_amount_inr, Order.created_at).where(
                Order.payment_status == PaymentStatus.PAID
            )
        )
    ).all()
    paid_orders = len(paid_rows)
    total_revenue_inr = sum(float(r[1] or 0.0) for r in paid_rows)
    monthly_revenue_inr = sum(float(r[1] or 0.0) for r in paid_rows if r[2] and (r[2].year, r[2].month) == month_ym)
    todays_revenue_inr = sum(float(r[1] or 0.0) for r in paid_rows if r[2] and r[2].date() == today)

    pkg_map: dict[int, dict[str, Any]] = {}
    for months, amt, _ in paid_rows:
        bucket = pkg_map.setdefault(int(months), {"package_months": int(months), "orders": 0, "revenue_inr": 0.0})
        bucket["orders"] += 1
        bucket["revenue_inr"] = round(bucket["revenue_inr"] + float(amt or 0.0), 2)
    package_sales = sorted(pkg_map.values(), key=lambda x: x["package_months"])

    total_deliveries = int((await db.execute(select(func.count(DeliveryLog.id)))).scalar_one() or 0)
    failed_deliveries = int((await db.execute(select(func.count(DeliveryLog.id)).where(DeliveryLog.status == DeliveryStatus.FAILED))).scalar_one() or 0)
    total_downloads = int((await db.execute(select(func.count(DownloadLog.id)))).scalar_one() or 0)

    return {
        "total_customers": total_customers,
        "todays_customers": todays_customers,
        "total_ebooks": total_ebooks,
        "total_orders": total_orders,
        "paid_ebooks": paid_orders,
        "pending_payments": pending_payments,
        "total_revenue_inr": round(total_revenue_inr, 2),
        "monthly_revenue_inr": round(monthly_revenue_inr, 2),
        "todays_revenue_inr": round(todays_revenue_inr, 2),
        "successful_deliveries": total_deliveries - failed_deliveries,
        "failed_deliveries": failed_deliveries,
        "total_downloads": total_downloads,
        "package_sales": package_sales,
        "sandbox_modes": {
            "razorpay": settings.RAZORPAY_MODE,
            "whatsapp": settings.WHATSAPP_MODE,
            "email": settings.EMAIL_MODE,
        },
        "mode": settings.RAZORPAY_MODE,
    }
