"""SQLAlchemy models for Orders, Payments, Invoices, Delivery Logs, Signed Links & Settings."""

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy import Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, JSONBType, UUIDType
from app.core.enums import DeliveryChannel, DeliveryStatus, OrderStatus, PaymentStatus


def _utcnow() -> datetime:
    return datetime.now(UTC)


class Order(Base):
    """Customer eBook / consultation order."""

    __tablename__ = "orders"

    id: Mapped[uuid.UUID] = mapped_column(UUIDType, primary_key=True, default=uuid.uuid4)
    order_number: Mapped[str] = mapped_column(String(48), unique=True, nullable=False, index=True)
    customer_id: Mapped[uuid.UUID] = mapped_column(UUIDType, ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True)
    package_id: Mapped[uuid.UUID | None] = mapped_column(UUIDType, ForeignKey("ebook_packages.id", ondelete="SET NULL"), nullable=True)
    ebook_id: Mapped[uuid.UUID | None] = mapped_column(UUIDType, ForeignKey("ebooks.id", ondelete="SET NULL"), nullable=True, index=True)
    case_id: Mapped[uuid.UUID | None] = mapped_column(UUIDType, ForeignKey("customer_cases.id", ondelete="SET NULL"), nullable=True)
    duration_months: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    amount_inr: Mapped[float] = mapped_column(Float, nullable=False)
    discount_inr: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    net_amount_inr: Mapped[float] = mapped_column(Float, nullable=False)
    currency: Mapped[str] = mapped_column(String(8), default="INR", nullable=False)
    order_status: Mapped[OrderStatus] = mapped_column(
        SAEnum(OrderStatus, name="order_status", values_callable=lambda c: [m.value for m in c], native_enum=False, length=32),
        default=OrderStatus.PAYMENT_PENDING,
        nullable=False,
        index=True,
    )
    payment_status: Mapped[PaymentStatus] = mapped_column(
        SAEnum(PaymentStatus, name="payment_status", values_callable=lambda c: [m.value for m in c], native_enum=False, length=32),
        default=PaymentStatus.PENDING,
        nullable=False,
        index=True,
    )
    delivery_status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)
    payment_method: Mapped[str | None] = mapped_column(String(48), nullable=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUIDType, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)


class PaymentRecord(Base):
    """Razorpay / Sandbox payment transaction & signature verification log."""

    __tablename__ = "payments"

    id: Mapped[uuid.UUID] = mapped_column(UUIDType, primary_key=True, default=uuid.uuid4)
    order_id: Mapped[uuid.UUID] = mapped_column(UUIDType, ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, index=True)
    provider: Mapped[str] = mapped_column(String(32), default="razorpay_sandbox", nullable=False)
    razorpay_order_id: Mapped[str] = mapped_column(String(80), unique=True, nullable=False, index=True)
    razorpay_payment_id: Mapped[str | None] = mapped_column(String(80), unique=True, nullable=True, index=True)
    razorpay_signature: Mapped[str | None] = mapped_column(String(255), nullable=True)
    payment_link_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    amount_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    currency: Mapped[str] = mapped_column(String(8), default="INR", nullable=False)
    status: Mapped[PaymentStatus] = mapped_column(
        SAEnum(PaymentStatus, name="payment_record_status", values_callable=lambda c: [m.value for m in c], native_enum=False, length=32),
        default=PaymentStatus.PENDING,
        nullable=False,
        index=True,
    )
    idempotency_key: Mapped[str] = mapped_column(String(96), unique=True, nullable=False, index=True)
    webhook_event_id: Mapped[str | None] = mapped_column(String(96), unique=True, nullable=True)
    signature_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    raw_payload: Mapped[dict[str, Any] | None] = mapped_column(JSONBType, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)


class Invoice(Base):
    """Generated payment invoice record."""

    __tablename__ = "invoices"

    id: Mapped[uuid.UUID] = mapped_column(UUIDType, primary_key=True, default=uuid.uuid4)
    invoice_number: Mapped[str] = mapped_column(String(48), unique=True, nullable=False, index=True)
    order_id: Mapped[uuid.UUID] = mapped_column(UUIDType, ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, unique=True)
    payment_id: Mapped[uuid.UUID | None] = mapped_column(UUIDType, ForeignKey("payments.id", ondelete="SET NULL"), nullable=True)
    customer_id: Mapped[uuid.UUID] = mapped_column(UUIDType, ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True)
    subtotal_inr: Mapped[float] = mapped_column(Float, nullable=False)
    tax_inr: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    total_inr: Mapped[float] = mapped_column(Float, nullable=False)
    pdf_storage_key: Mapped[str | None] = mapped_column(String(512), nullable=True)
    issued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class SignedDownloadToken(Base):
    """Expiring signed download URL token for verified customer eBook delivery."""

    __tablename__ = "signed_download_tokens"

    id: Mapped[uuid.UUID] = mapped_column(UUIDType, primary_key=True, default=uuid.uuid4)
    token: Mapped[str] = mapped_column(String(128), unique=True, nullable=False, index=True)
    ebook_id: Mapped[uuid.UUID] = mapped_column(UUIDType, ForeignKey("ebooks.id", ondelete="CASCADE"), nullable=False, index=True)
    order_id: Mapped[uuid.UUID | None] = mapped_column(UUIDType, ForeignKey("orders.id", ondelete="SET NULL"), nullable=True)
    customer_id: Mapped[uuid.UUID] = mapped_column(UUIDType, ForeignKey("customers.id", ondelete="CASCADE"), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    download_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class DeliveryLog(Base):
    """WhatsApp, Email, and Signed-Link delivery tracking log."""

    __tablename__ = "delivery_logs"

    id: Mapped[uuid.UUID] = mapped_column(UUIDType, primary_key=True, default=uuid.uuid4)
    order_id: Mapped[uuid.UUID | None] = mapped_column(UUIDType, ForeignKey("orders.id", ondelete="SET NULL"), nullable=True, index=True)
    ebook_id: Mapped[uuid.UUID] = mapped_column(UUIDType, ForeignKey("ebooks.id", ondelete="CASCADE"), nullable=False, index=True)
    customer_id: Mapped[uuid.UUID] = mapped_column(UUIDType, ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True)
    channel: Mapped[DeliveryChannel] = mapped_column(
        SAEnum(DeliveryChannel, name="delivery_channel", values_callable=lambda c: [m.value for m in c], native_enum=False, length=32),
        nullable=False,
        index=True,
    )
    recipient: Mapped[str] = mapped_column(String(254), nullable=False)
    message_body: Mapped[str] = mapped_column(Text, nullable=False)
    signed_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    status: Mapped[DeliveryStatus] = mapped_column(
        SAEnum(DeliveryStatus, name="delivery_status", values_callable=lambda c: [m.value for m in c], native_enum=False, length=32),
        default=DeliveryStatus.SENT_SANDBOX,
        nullable=False,
        index=True,
    )
    provider_response: Mapped[dict[str, Any] | None] = mapped_column(JSONBType, nullable=True)
    retry_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    sent_by: Mapped[uuid.UUID | None] = mapped_column(UUIDType, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class DownloadLog(Base):
    """Audit log recording every PDF download event (preview vs paid)."""

    __tablename__ = "download_logs"

    id: Mapped[uuid.UUID] = mapped_column(UUIDType, primary_key=True, default=uuid.uuid4)
    ebook_id: Mapped[uuid.UUID] = mapped_column(UUIDType, ForeignKey("ebooks.id", ondelete="CASCADE"), nullable=False, index=True)
    order_id: Mapped[uuid.UUID | None] = mapped_column(UUIDType, ForeignKey("orders.id", ondelete="SET NULL"), nullable=True)
    customer_id: Mapped[uuid.UUID] = mapped_column(UUIDType, ForeignKey("customers.id", ondelete="CASCADE"), nullable=False)
    is_preview: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    ip_address: Mapped[str | None] = mapped_column(String(64), nullable=True)
    downloaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class AppSetting(Base):
    """Configurable platform & branding key-value settings."""

    __tablename__ = "application_settings"

    id: Mapped[uuid.UUID] = mapped_column(UUIDType, primary_key=True, default=uuid.uuid4)
    setting_key: Mapped[str] = mapped_column(String(96), unique=True, nullable=False, index=True)
    setting_value: Mapped[dict[str, Any]] = mapped_column(JSONBType, default=dict, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)
