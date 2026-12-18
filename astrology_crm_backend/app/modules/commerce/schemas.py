"""Pydantic schemas for Orders, Sandbox Razorpay Payments, Invoices, Delivery & Public Storefront."""

import uuid
from datetime import date, datetime, time
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class OrderCreateRequest(BaseModel):
    customer_id: uuid.UUID
    package_code: str = "3M"
    ebook_id: uuid.UUID | None = None
    case_id: uuid.UUID | None = None
    discount_inr: float = Field(default=0.0, ge=0.0)


class OrderResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    order_number: str
    customer_id: uuid.UUID
    package_id: uuid.UUID | None = None
    ebook_id: uuid.UUID | None = None
    case_id: uuid.UUID | None = None
    duration_months: int
    amount_inr: float
    discount_inr: float
    net_amount_inr: float
    currency: str
    order_status: str
    payment_status: str
    delivery_status: str
    payment_method: str | None = None
    created_at: datetime


class PaymentCreateOrderRequest(BaseModel):
    order_id: uuid.UUID
    idempotency_key: str | None = None


class PaymentVerifyRequest(BaseModel):
    order_id: uuid.UUID
    razorpay_order_id: str
    razorpay_payment_id: str
    razorpay_signature: str
    payment_method: str = "upi"


class PaymentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    order_id: uuid.UUID
    provider: str
    razorpay_order_id: str
    razorpay_payment_id: str | None = None
    payment_link_url: str | None = None
    amount_paise: int
    currency: str
    status: str
    signature_verified: bool
    created_at: datetime


class InvoiceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    invoice_number: str
    order_id: uuid.UUID
    payment_id: uuid.UUID | None = None
    customer_id: uuid.UUID
    subtotal_inr: float
    tax_inr: float
    total_inr: float
    issued_at: datetime


class DeliverySendRequest(BaseModel):
    ebook_id: uuid.UUID
    order_id: uuid.UUID | None = None
    channel: str = Field(pattern="^(whatsapp|email|signed_link)$")
    recipient: str | None = None
    custom_message: str | None = None


class DeliveryLogResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    order_id: uuid.UUID | None = None
    ebook_id: uuid.UUID
    customer_id: uuid.UUID
    channel: str
    recipient: str
    message_body: str
    signed_url: str | None = None
    status: str
    retry_count: int
    created_at: datetime


class PublicCheckoutRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=150)
    mobile_number: str = Field(min_length=10, max_length=20)
    email: str | None = None
    date_of_birth: date
    birth_time: time | None = None
    birth_place: str = Field(min_length=2, max_length=255)
    latitude: float | None = None
    longitude: float | None = None
    iana_timezone: str | None = None
    language: str = Field(default="hi", pattern="^(en|hi|hinglish|english|hindi)$")
    package_code: str = "3M"
    design_theme: str = "royal_gold"
    data_processing_consent: bool = True


class SettingPutRequest(BaseModel):
    setting_key: str
    setting_value: dict[str, Any]
