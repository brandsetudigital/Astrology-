"""Add configurable eBook packages, templates, monthly chapters, orders, payments, invoices & delivery logs."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "d4f2a8c1e905"
down_revision: str | None = "b7e9d1a4c302"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "ebook_packages",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("code", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("duration_months", sa.Integer(), nullable=False),
        sa.Column("price_inr", sa.Float(), nullable=False),
        sa.Column("discount_percent", sa.Float(), nullable=False),
        sa.Column("included_sections", sa.JSON(), nullable=False),
        sa.Column("default_template_key", sa.String(length=64), nullable=False),
        sa.Column("target_pages", sa.String(length=48), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code"),
    )
    op.create_index("ix_ebook_packages_code", "ebook_packages", ["code"])

    op.create_table(
        "ebook_templates",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("template_key", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("theme_key", sa.String(length=64), nullable=False),
        sa.Column("primary_color", sa.String(length=16), nullable=False),
        sa.Column("accent_color", sa.String(length=16), nullable=False),
        sa.Column("font_family", sa.String(length=64), nullable=False),
        sa.Column("logo_url", sa.String(length=512), nullable=True),
        sa.Column("header_text", sa.String(length=200), nullable=False),
        sa.Column("footer_text", sa.String(length=200), nullable=False),
        sa.Column("sections_config", sa.JSON(), nullable=False),
        sa.Column("is_default", sa.Boolean(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("template_key"),
    )
    op.create_index("ix_ebook_templates_template_key", "ebook_templates", ["template_key"])

    op.create_table(
        "ebooks",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("ebook_code", sa.String(length=48), nullable=False),
        sa.Column("customer_id", sa.Uuid(), nullable=False),
        sa.Column("case_id", sa.Uuid(), nullable=True),
        sa.Column("package_id", sa.Uuid(), nullable=True),
        sa.Column("template_id", sa.Uuid(), nullable=True),
        sa.Column("life_analysis_run_id", sa.Uuid(), nullable=True),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("language", sa.String(length=16), nullable=False),
        sa.Column("duration_months", sa.Integer(), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=False),
        sa.Column("design_theme", sa.String(length=64), nullable=False),
        sa.Column("selected_topics", sa.JSON(), nullable=False),
        sa.Column("astrologer_name", sa.String(length=150), nullable=False),
        sa.Column("custom_intro", sa.Text(), nullable=True),
        sa.Column("custom_conclusion", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("progress_percent", sa.Integer(), nullable=False),
        sa.Column("preview_pdf_key", sa.String(length=512), nullable=True),
        sa.Column("final_pdf_key", sa.String(length=512), nullable=True),
        sa.Column("final_pdf_size_bytes", sa.Integer(), nullable=True),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("approved_by", sa.Uuid(), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["approved_by"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["case_id"], ["customer_cases.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["customer_id"], ["customers.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["life_analysis_run_id"], ["life_analysis_runs.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["package_id"], ["ebook_packages.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["template_id"], ["ebook_templates.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("ebook_code"),
    )
    op.create_index("ix_ebooks_ebook_code", "ebooks", ["ebook_code"])
    op.create_index("ix_ebooks_customer_id", "ebooks", ["customer_id"])
    op.create_index("ix_ebooks_case_id", "ebooks", ["case_id"])
    op.create_index("ix_ebooks_status", "ebooks", ["status"])

    op.create_table(
        "monthly_chapters",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("ebook_id", sa.Uuid(), nullable=False),
        sa.Column("month_index", sa.Integer(), nullable=False),
        sa.Column("month_label", sa.String(length=64), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=False),
        sa.Column("active_mahadasha", sa.String(length=32), nullable=False),
        sa.Column("active_antardasha", sa.String(length=32), nullable=False),
        sa.Column("transit_highlights", sa.JSON(), nullable=False),
        sa.Column("overview_text", sa.Text(), nullable=False),
        sa.Column("career_text", sa.Text(), nullable=False),
        sa.Column("finance_text", sa.Text(), nullable=False),
        sa.Column("relationships_text", sa.Text(), nullable=False),
        sa.Column("family_text", sa.Text(), nullable=False),
        sa.Column("wellness_text", sa.Text(), nullable=False),
        sa.Column("remedies_text", sa.Text(), nullable=False),
        sa.Column("action_plan_text", sa.Text(), nullable=False),
        sa.Column("significant_dates", sa.JSON(), nullable=False),
        sa.Column("is_edited", sa.Boolean(), nullable=False),
        sa.Column("edited_by", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["ebook_id"], ["ebooks.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["edited_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_monthly_chapters_ebook_id", "monthly_chapters", ["ebook_id"])

    op.create_table(
        "orders",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("order_number", sa.String(length=48), nullable=False),
        sa.Column("customer_id", sa.Uuid(), nullable=False),
        sa.Column("package_id", sa.Uuid(), nullable=True),
        sa.Column("ebook_id", sa.Uuid(), nullable=True),
        sa.Column("case_id", sa.Uuid(), nullable=True),
        sa.Column("duration_months", sa.Integer(), nullable=False),
        sa.Column("amount_inr", sa.Float(), nullable=False),
        sa.Column("discount_inr", sa.Float(), nullable=False),
        sa.Column("net_amount_inr", sa.Float(), nullable=False),
        sa.Column("currency", sa.String(length=8), nullable=False),
        sa.Column("order_status", sa.String(length=32), nullable=False),
        sa.Column("payment_status", sa.String(length=32), nullable=False),
        sa.Column("delivery_status", sa.String(length=32), nullable=False),
        sa.Column("payment_method", sa.String(length=48), nullable=True),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["case_id"], ["customer_cases.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["customer_id"], ["customers.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["ebook_id"], ["ebooks.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["package_id"], ["ebook_packages.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("order_number"),
    )
    op.create_index("ix_orders_order_number", "orders", ["order_number"])
    op.create_index("ix_orders_customer_id", "orders", ["customer_id"])
    op.create_index("ix_orders_ebook_id", "orders", ["ebook_id"])
    op.create_index("ix_orders_order_status", "orders", ["order_status"])
    op.create_index("ix_orders_payment_status", "orders", ["payment_status"])

    op.create_table(
        "payments",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("order_id", sa.Uuid(), nullable=False),
        sa.Column("provider", sa.String(length=32), nullable=False),
        sa.Column("razorpay_order_id", sa.String(length=80), nullable=False),
        sa.Column("razorpay_payment_id", sa.String(length=80), nullable=True),
        sa.Column("razorpay_signature", sa.String(length=255), nullable=True),
        sa.Column("payment_link_url", sa.String(length=512), nullable=True),
        sa.Column("amount_paise", sa.Integer(), nullable=False),
        sa.Column("currency", sa.String(length=8), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("idempotency_key", sa.String(length=96), nullable=False),
        sa.Column("webhook_event_id", sa.String(length=96), nullable=True),
        sa.Column("signature_verified", sa.Boolean(), nullable=False),
        sa.Column("raw_payload", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["order_id"], ["orders.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("razorpay_order_id"),
        sa.UniqueConstraint("razorpay_payment_id"),
        sa.UniqueConstraint("idempotency_key"),
        sa.UniqueConstraint("webhook_event_id"),
    )
    op.create_index("ix_payments_order_id", "payments", ["order_id"])
    op.create_index("ix_payments_status", "payments", ["status"])

    op.create_table(
        "invoices",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("invoice_number", sa.String(length=48), nullable=False),
        sa.Column("order_id", sa.Uuid(), nullable=False),
        sa.Column("payment_id", sa.Uuid(), nullable=True),
        sa.Column("customer_id", sa.Uuid(), nullable=False),
        sa.Column("subtotal_inr", sa.Float(), nullable=False),
        sa.Column("tax_inr", sa.Float(), nullable=False),
        sa.Column("total_inr", sa.Float(), nullable=False),
        sa.Column("pdf_storage_key", sa.String(length=512), nullable=True),
        sa.Column("issued_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["customer_id"], ["customers.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["order_id"], ["orders.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["payment_id"], ["payments.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("invoice_number"),
        sa.UniqueConstraint("order_id"),
    )
    op.create_index("ix_invoices_customer_id", "invoices", ["customer_id"])

    op.create_table(
        "signed_download_tokens",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("token", sa.String(length=128), nullable=False),
        sa.Column("ebook_id", sa.Uuid(), nullable=False),
        sa.Column("order_id", sa.Uuid(), nullable=True),
        sa.Column("customer_id", sa.Uuid(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("download_count", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["customer_id"], ["customers.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["ebook_id"], ["ebooks.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["order_id"], ["orders.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("token"),
    )
    op.create_index("ix_signed_download_tokens_token", "signed_download_tokens", ["token"])
    op.create_index("ix_signed_download_tokens_ebook_id", "signed_download_tokens", ["ebook_id"])

    op.create_table(
        "delivery_logs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("order_id", sa.Uuid(), nullable=True),
        sa.Column("ebook_id", sa.Uuid(), nullable=False),
        sa.Column("customer_id", sa.Uuid(), nullable=False),
        sa.Column("channel", sa.String(length=32), nullable=False),
        sa.Column("recipient", sa.String(length=254), nullable=False),
        sa.Column("message_body", sa.Text(), nullable=False),
        sa.Column("signed_url", sa.String(length=512), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("provider_response", sa.JSON(), nullable=True),
        sa.Column("retry_count", sa.Integer(), nullable=False),
        sa.Column("sent_by", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["customer_id"], ["customers.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["ebook_id"], ["ebooks.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["order_id"], ["orders.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["sent_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_delivery_logs_order_id", "delivery_logs", ["order_id"])
    op.create_index("ix_delivery_logs_ebook_id", "delivery_logs", ["ebook_id"])
    op.create_index("ix_delivery_logs_customer_id", "delivery_logs", ["customer_id"])

    op.create_table(
        "download_logs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("ebook_id", sa.Uuid(), nullable=False),
        sa.Column("order_id", sa.Uuid(), nullable=True),
        sa.Column("customer_id", sa.Uuid(), nullable=False),
        sa.Column("is_preview", sa.Boolean(), nullable=False),
        sa.Column("ip_address", sa.String(length=64), nullable=True),
        sa.Column("downloaded_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["customer_id"], ["customers.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["ebook_id"], ["ebooks.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["order_id"], ["orders.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_download_logs_ebook_id", "download_logs", ["ebook_id"])

    op.create_table(
        "application_settings",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("setting_key", sa.String(length=96), nullable=False),
        sa.Column("setting_value", sa.JSON(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("setting_key"),
    )


def downgrade() -> None:
    op.drop_table("application_settings")
    op.drop_table("download_logs")
    op.drop_table("delivery_logs")
    op.drop_table("signed_download_tokens")
    op.drop_table("invoices")
    op.drop_table("payments")
    op.drop_table("orders")
    op.drop_table("monthly_chapters")
    op.drop_table("ebooks")
    op.drop_table("ebook_templates")
    op.drop_table("ebook_packages")
