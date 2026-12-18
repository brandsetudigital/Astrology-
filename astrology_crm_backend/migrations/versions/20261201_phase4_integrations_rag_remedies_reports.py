"""phase4_integrations_rag_remedies_reports

Revision ID: 8a4f2c9d1b30
Revises: 1215d824a912
Create Date: 2026-12-01 17:45:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from app.core.config import settings
from app.core.database import EmbeddingVectorType

# revision identifiers, used by Alembic.
revision: str = "8a4f2c9d1b30"
down_revision: Union[str, None] = "1215d824a912"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_JSONB = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def upgrade() -> None:
    bind = op.get_bind()
    if bind is not None and bind.dialect.name == "postgresql" and settings.PGVECTOR_ENABLED:
        has_vector = bind.execute(
            sa.text("SELECT 1 FROM pg_available_extensions WHERE name = 'vector'")
        ).scalar()
        if has_vector:
            op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    # 1. Provider registry & capability tables
    op.create_table(
        "astrology_providers",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("provider_key", sa.String(length=48), nullable=False),
        sa.Column("display_name", sa.String(length=120), nullable=False),
        sa.Column("base_url", sa.String(length=255), nullable=True),
        sa.Column("auth_type", sa.String(length=48), nullable=False),
        sa.Column("is_enabled", sa.Boolean(), nullable=False),
        sa.Column("priority", sa.Integer(), nullable=False),
        sa.Column("rate_limit_rpm", sa.Integer(), nullable=False),
        sa.Column("cost_per_call_usd", sa.Float(), nullable=False),
        sa.Column("health_status", sa.String(length=32), nullable=False),
        sa.Column("last_health_check_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("metadata_json", _JSONB, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_astrology_providers")),
        sa.UniqueConstraint("provider_key", name=op.f("uq_astrology_providers_provider_key")),
    )
    op.create_index(op.f("ix_astrology_providers_provider_key"), "astrology_providers", ["provider_key"], unique=False)

    op.create_table(
        "provider_capabilities",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("provider_id", sa.Uuid(), nullable=False),
        sa.Column("feature_key", sa.String(length=64), nullable=False),
        sa.Column("astrology_system", sa.String(length=48), nullable=True),
        sa.Column("is_supported", sa.Boolean(), nullable=False),
        sa.Column("endpoint_path", sa.String(length=255), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["provider_id"], ["astrology_providers.id"], name=op.f("fk_provider_capabilities_provider_id_astrology_providers"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_provider_capabilities")),
        sa.UniqueConstraint("provider_id", "feature_key", name="uq_provider_capability_feature"),
    )
    op.create_index(op.f("ix_provider_capabilities_feature_key"), "provider_capabilities", ["feature_key"], unique=False)
    op.create_index(op.f("ix_provider_capabilities_provider_id"), "provider_capabilities", ["provider_id"], unique=False)

    op.create_table(
        "astrology_calculations",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("cache_key", sa.String(length=128), nullable=False),
        sa.Column("customer_id", sa.Uuid(), nullable=True),
        sa.Column("case_id", sa.Uuid(), nullable=True),
        sa.Column("birth_profile_id", sa.Uuid(), nullable=True),
        sa.Column("provider_name", sa.String(length=48), nullable=False),
        sa.Column("system_key", sa.String(length=48), nullable=False),
        sa.Column("feature_key", sa.String(length=64), nullable=False),
        sa.Column("calculation_settings", _JSONB, nullable=False),
        sa.Column("location_timezone_data", _JSONB, nullable=True),
        sa.Column("normalized_result", _JSONB, nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["birth_profile_id"], ["customer_birth_profiles.id"], name=op.f("fk_astrology_calculations_birth_profile_id_customer_birth_profiles"), ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["case_id"], ["customer_cases.id"], name=op.f("fk_astrology_calculations_case_id_customer_cases"), ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["customer_id"], ["customers.id"], name=op.f("fk_astrology_calculations_customer_id_customers"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_astrology_calculations")),
        sa.UniqueConstraint("cache_key", name=op.f("uq_astrology_calculations_cache_key")),
    )
    op.create_index(op.f("ix_astrology_calculations_cache_key"), "astrology_calculations", ["cache_key"], unique=False)
    op.create_index(op.f("ix_astrology_calculations_case_id"), "astrology_calculations", ["case_id"], unique=False)
    op.create_index(op.f("ix_astrology_calculations_customer_id"), "astrology_calculations", ["customer_id"], unique=False)
    op.create_index(op.f("ix_astrology_calculations_provider_name"), "astrology_calculations", ["provider_name"], unique=False)
    op.create_index(op.f("ix_astrology_calculations_system_key"), "astrology_calculations", ["system_key"], unique=False)

    op.create_table(
        "astrology_api_responses",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("provider_name", sa.String(length=48), nullable=False),
        sa.Column("endpoint", sa.String(length=255), nullable=False),
        sa.Column("request_hash", sa.String(length=64), nullable=False),
        sa.Column("response_status", sa.Integer(), nullable=False),
        sa.Column("normalized_payload", _JSONB, nullable=False),
        sa.Column("raw_payload", _JSONB, nullable=True),
        sa.Column("cached_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_astrology_api_responses")),
    )
    op.create_index(op.f("ix_astrology_api_responses_provider_name"), "astrology_api_responses", ["provider_name"], unique=False)
    op.create_index(op.f("ix_astrology_api_responses_request_hash"), "astrology_api_responses", ["request_hash"], unique=False)

    op.create_table(
        "api_usage_logs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("provider_name", sa.String(length=64), nullable=False),
        sa.Column("feature_key", sa.String(length=64), nullable=False),
        sa.Column("endpoint", sa.String(length=255), nullable=False),
        sa.Column("case_id", sa.Uuid(), nullable=True),
        sa.Column("user_id", sa.Uuid(), nullable=True),
        sa.Column("cache_hit", sa.Boolean(), nullable=False),
        sa.Column("status_code", sa.Integer(), nullable=True),
        sa.Column("latency_ms", sa.Integer(), nullable=True),
        sa.Column("tokens_used", sa.Integer(), nullable=True),
        sa.Column("estimated_cost_usd", sa.Float(), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["case_id"], ["customer_cases.id"], name=op.f("fk_api_usage_logs_case_id_customer_cases"), ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name=op.f("fk_api_usage_logs_user_id_users"), ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_api_usage_logs")),
    )
    op.create_index(op.f("ix_api_usage_logs_case_id"), "api_usage_logs", ["case_id"], unique=False)
    op.create_index(op.f("ix_api_usage_logs_created_at"), "api_usage_logs", ["created_at"], unique=False)
    op.create_index(op.f("ix_api_usage_logs_feature_key"), "api_usage_logs", ["feature_key"], unique=False)
    op.create_index(op.f("ix_api_usage_logs_provider_name"), "api_usage_logs", ["provider_name"], unique=False)
    op.create_index(op.f("ix_api_usage_logs_user_id"), "api_usage_logs", ["user_id"], unique=False)

    # 2. Knowledge Base & Rules
    op.create_table(
        "knowledge_sources",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("source_key", sa.String(length=80), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("author", sa.String(length=150), nullable=True),
        sa.Column("astrology_system", sa.String(length=48), nullable=False),
        sa.Column("language", sa.String(length=32), nullable=False),
        sa.Column("copyright_status", sa.String(length=64), nullable=False),
        sa.Column("license_metadata", _JSONB, nullable=True),
        sa.Column("is_authorized", sa.Boolean(), nullable=False),
        sa.Column("approval_status", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_knowledge_sources")),
        sa.UniqueConstraint("source_key", name=op.f("uq_knowledge_sources_source_key")),
    )
    op.create_index(op.f("ix_knowledge_sources_astrology_system"), "knowledge_sources", ["astrology_system"], unique=False)
    op.create_index(op.f("ix_knowledge_sources_source_key"), "knowledge_sources", ["source_key"], unique=False)

    op.create_table(
        "knowledge_documents",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("source_id", sa.Uuid(), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("file_name", sa.String(length=255), nullable=True),
        sa.Column("storage_key", sa.String(length=512), nullable=True),
        sa.Column("sha256_checksum", sa.String(length=64), nullable=True),
        sa.Column("mime_type", sa.String(length=100), nullable=False),
        sa.Column("extracted_text", sa.Text(), nullable=True),
        sa.Column("ocr_used", sa.Boolean(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("approval_status", sa.String(length=32), nullable=False),
        sa.Column("uploaded_by", sa.Uuid(), nullable=True),
        sa.Column("approved_by", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["approved_by"], ["users.id"], name=op.f("fk_knowledge_documents_approved_by_users"), ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["source_id"], ["knowledge_sources.id"], name=op.f("fk_knowledge_documents_source_id_knowledge_sources"), ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["uploaded_by"], ["users.id"], name=op.f("fk_knowledge_documents_uploaded_by_users"), ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_knowledge_documents")),
    )
    op.create_index(op.f("ix_knowledge_documents_approval_status"), "knowledge_documents", ["approval_status"], unique=False)
    op.create_index(op.f("ix_knowledge_documents_source_id"), "knowledge_documents", ["source_id"], unique=False)

    op.create_table(
        "knowledge_chunks",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("document_id", sa.Uuid(), nullable=False),
        sa.Column("source_id", sa.Uuid(), nullable=False),
        sa.Column("astrology_system", sa.String(length=48), nullable=False),
        sa.Column("chunk_index", sa.Integer(), nullable=False),
        sa.Column("chapter_ref", sa.String(length=120), nullable=True),
        sa.Column("verse_ref", sa.String(length=120), nullable=True),
        sa.Column("content_text", sa.Text(), nullable=False),
        sa.Column("token_count", sa.Integer(), nullable=False),
        sa.Column("sanitized", sa.Boolean(), nullable=False),
        sa.Column("metadata_json", _JSONB, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["document_id"], ["knowledge_documents.id"], name=op.f("fk_knowledge_chunks_document_id_knowledge_documents"), ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["source_id"], ["knowledge_sources.id"], name=op.f("fk_knowledge_chunks_source_id_knowledge_sources"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_knowledge_chunks")),
    )
    op.create_index(op.f("ix_knowledge_chunks_astrology_system"), "knowledge_chunks", ["astrology_system"], unique=False)
    op.create_index(op.f("ix_knowledge_chunks_document_id"), "knowledge_chunks", ["document_id"], unique=False)
    op.create_index(op.f("ix_knowledge_chunks_source_id"), "knowledge_chunks", ["source_id"], unique=False)

    op.create_table(
        "knowledge_embeddings",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("chunk_id", sa.Uuid(), nullable=False),
        sa.Column("model_name", sa.String(length=64), nullable=False),
        sa.Column("dimensions", sa.Integer(), nullable=False),
        sa.Column("embedding_vector", EmbeddingVectorType(1536), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["chunk_id"], ["knowledge_chunks.id"], name=op.f("fk_knowledge_embeddings_chunk_id_knowledge_chunks"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_knowledge_embeddings")),
    )
    op.create_index(op.f("ix_knowledge_embeddings_chunk_id"), "knowledge_embeddings", ["chunk_id"], unique=False)

    op.create_table(
        "astrology_rules",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("rule_code", sa.String(length=80), nullable=False),
        sa.Column("astrology_system", sa.String(length=48), nullable=False),
        sa.Column("category", sa.String(length=64), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("condition_json", _JSONB, nullable=False),
        sa.Column("interpretation_template", sa.Text(), nullable=False),
        sa.Column("source_id", sa.Uuid(), nullable=True),
        sa.Column("chapter_verse", sa.String(length=120), nullable=True),
        sa.Column("approval_status", sa.String(length=32), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("approved_by", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["approved_by"], ["users.id"], name=op.f("fk_astrology_rules_approved_by_users"), ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["source_id"], ["knowledge_sources.id"], name=op.f("fk_astrology_rules_source_id_knowledge_sources"), ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_astrology_rules")),
        sa.UniqueConstraint("rule_code", name=op.f("uq_astrology_rules_rule_code")),
    )
    op.create_index(op.f("ix_astrology_rules_approval_status"), "astrology_rules", ["approval_status"], unique=False)
    op.create_index(op.f("ix_astrology_rules_astrology_system"), "astrology_rules", ["astrology_system"], unique=False)
    op.create_index(op.f("ix_astrology_rules_category"), "astrology_rules", ["category"], unique=False)
    op.create_index(op.f("ix_astrology_rules_rule_code"), "astrology_rules", ["rule_code"], unique=False)

    # 3. Combined Analysis & AI Messages
    op.create_table(
        "combined_analysis",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("case_id", sa.Uuid(), nullable=False),
        sa.Column("customer_id", sa.Uuid(), nullable=False),
        sa.Column("calculation_run_id", sa.Uuid(), nullable=True),
        sa.Column("analysis_version", sa.Integer(), nullable=False),
        sa.Column("question", sa.Text(), nullable=True),
        sa.Column("language", sa.String(length=32), nullable=False),
        sa.Column("analysis_mode", sa.String(length=48), nullable=False),
        sa.Column("response_payload", _JSONB, nullable=False),
        sa.Column("review_status", sa.String(length=32), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=False),
        sa.Column("approved_by", sa.Uuid(), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["approved_by"], ["users.id"], name=op.f("fk_combined_analysis_approved_by_users"), ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["calculation_run_id"], ["calculation_runs.id"], name=op.f("fk_combined_analysis_calculation_run_id_calculation_runs"), ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["case_id"], ["customer_cases.id"], name=op.f("fk_combined_analysis_case_id_customer_cases"), ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], name=op.f("fk_combined_analysis_created_by_users"), ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["customer_id"], ["customers.id"], name=op.f("fk_combined_analysis_customer_id_customers"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_combined_analysis")),
    )
    op.create_index(op.f("ix_combined_analysis_case_id"), "combined_analysis", ["case_id"], unique=False)
    op.create_index(op.f("ix_combined_analysis_customer_id"), "combined_analysis", ["customer_id"], unique=False)
    op.create_index(op.f("ix_combined_analysis_review_status"), "combined_analysis", ["review_status"], unique=False)

    op.create_table(
        "astrologer_ai_messages",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("case_id", sa.Uuid(), nullable=False),
        sa.Column("astrologer_id", sa.Uuid(), nullable=False),
        sa.Column("combined_analysis_id", sa.Uuid(), nullable=True),
        sa.Column("question", sa.Text(), nullable=False),
        sa.Column("language", sa.String(length=32), nullable=False),
        sa.Column("analysis_mode", sa.String(length=48), nullable=False),
        sa.Column("question_classification", _JSONB, nullable=False),
        sa.Column("selected_modules", _JSONB, nullable=False),
        sa.Column("response_payload", _JSONB, nullable=False),
        sa.Column("model_name", sa.String(length=64), nullable=True),
        sa.Column("token_usage", _JSONB, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["astrologer_id"], ["users.id"], name=op.f("fk_astrologer_ai_messages_astrologer_id_users"), ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["case_id"], ["customer_cases.id"], name=op.f("fk_astrologer_ai_messages_case_id_customer_cases"), ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["combined_analysis_id"], ["combined_analysis.id"], name=op.f("fk_astrologer_ai_messages_combined_analysis_id_combined_analysis"), ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_astrologer_ai_messages")),
    )
    op.create_index(op.f("ix_astrologer_ai_messages_astrologer_id"), "astrologer_ai_messages", ["astrologer_id"], unique=False)
    op.create_index(op.f("ix_astrologer_ai_messages_case_id"), "astrologer_ai_messages", ["case_id"], unique=False)

    # 4. Remedies
    op.create_table(
        "remedies",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("remedy_code", sa.String(length=64), nullable=False),
        sa.Column("remedy_name", sa.String(length=180), nullable=False),
        sa.Column("remedy_type", sa.String(length=32), nullable=False),
        sa.Column("astrology_system", sa.String(length=48), nullable=False),
        sa.Column("related_planet", sa.String(length=32), nullable=True),
        sa.Column("traditional_purpose", sa.Text(), nullable=False),
        sa.Column("instructions", sa.Text(), nullable=False),
        sa.Column("materials", _JSONB, nullable=False),
        sa.Column("day_and_time", sa.String(length=160), nullable=True),
        sa.Column("duration", sa.String(length=120), nullable=True),
        sa.Column("precautions", sa.Text(), nullable=False),
        sa.Column("alternative_remedy", sa.Text(), nullable=True),
        sa.Column("source_reference", sa.String(length=255), nullable=False),
        sa.Column("cost_tier", sa.String(length=32), nullable=False),
        sa.Column("approval_status", sa.String(length=32), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_remedies")),
        sa.UniqueConstraint("remedy_code", name=op.f("uq_remedies_remedy_code")),
    )
    op.create_index(op.f("ix_remedies_astrology_system"), "remedies", ["astrology_system"], unique=False)
    op.create_index(op.f("ix_remedies_related_planet"), "remedies", ["related_planet"], unique=False)
    op.create_index(op.f("ix_remedies_remedy_code"), "remedies", ["remedy_code"], unique=False)
    op.create_index(op.f("ix_remedies_remedy_type"), "remedies", ["remedy_type"], unique=False)

    op.create_table(
        "remedy_rules",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("remedy_id", sa.Uuid(), nullable=False),
        sa.Column("condition_name", sa.String(length=160), nullable=False),
        sa.Column("astrology_system", sa.String(length=48), nullable=False),
        sa.Column("planet", sa.String(length=32), nullable=True),
        sa.Column("dosha_name", sa.String(length=64), nullable=True),
        sa.Column("problem_category", sa.String(length=64), nullable=True),
        sa.Column("condition_json", _JSONB, nullable=False),
        sa.Column("exception_json", _JSONB, nullable=True),
        sa.Column("conflicting_remedy_codes", _JSONB, nullable=True),
        sa.Column("priority", sa.Integer(), nullable=False),
        sa.Column("approval_status", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["remedy_id"], ["remedies.id"], name=op.f("fk_remedy_rules_remedy_id_remedies"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_remedy_rules")),
    )
    op.create_index(op.f("ix_remedy_rules_remedy_id"), "remedy_rules", ["remedy_id"], unique=False)

    op.create_table(
        "customer_remedies",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("case_id", sa.Uuid(), nullable=False),
        sa.Column("customer_id", sa.Uuid(), nullable=False),
        sa.Column("remedy_id", sa.Uuid(), nullable=True),
        sa.Column("combined_analysis_id", sa.Uuid(), nullable=True),
        sa.Column("remedy_code", sa.String(length=64), nullable=False),
        sa.Column("remedy_name", sa.String(length=180), nullable=False),
        sa.Column("remedy_type", sa.String(length=32), nullable=False),
        sa.Column("astrology_system", sa.String(length=48), nullable=False),
        sa.Column("related_planet_or_rule", sa.String(length=120), nullable=False),
        sa.Column("reason_for_selection", sa.Text(), nullable=False),
        sa.Column("traditional_purpose", sa.Text(), nullable=False),
        sa.Column("instructions", sa.Text(), nullable=False),
        sa.Column("materials", _JSONB, nullable=False),
        sa.Column("day_and_time", sa.String(length=160), nullable=True),
        sa.Column("duration", sa.String(length=120), nullable=True),
        sa.Column("precautions", sa.Text(), nullable=False),
        sa.Column("alternative_remedy", sa.Text(), nullable=True),
        sa.Column("source_reference", sa.String(length=255), nullable=False),
        sa.Column("conflicts_detected", _JSONB, nullable=True),
        sa.Column("approval_status", sa.String(length=32), nullable=False),
        sa.Column("reviewed_by", sa.Uuid(), nullable=True),
        sa.Column("review_notes", sa.Text(), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["case_id"], ["customer_cases.id"], name=op.f("fk_customer_remedies_case_id_customer_cases"), ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["combined_analysis_id"], ["combined_analysis.id"], name=op.f("fk_customer_remedies_combined_analysis_id_combined_analysis"), ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["customer_id"], ["customers.id"], name=op.f("fk_customer_remedies_customer_id_customers"), ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["remedy_id"], ["remedies.id"], name=op.f("fk_customer_remedies_remedy_id_remedies"), ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["reviewed_by"], ["users.id"], name=op.f("fk_customer_remedies_reviewed_by_users"), ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_customer_remedies")),
    )
    op.create_index(op.f("ix_customer_remedies_approval_status"), "customer_remedies", ["approval_status"], unique=False)
    op.create_index(op.f("ix_customer_remedies_case_id"), "customer_remedies", ["case_id"], unique=False)
    op.create_index(op.f("ix_customer_remedies_customer_id"), "customer_remedies", ["customer_id"], unique=False)

    # 5. Review, Consultation, Reports, Background Jobs
    op.create_table(
        "astrologer_reviews",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("case_id", sa.Uuid(), nullable=False),
        sa.Column("combined_analysis_id", sa.Uuid(), nullable=False),
        sa.Column("reviewer_id", sa.Uuid(), nullable=False),
        sa.Column("decision", sa.String(length=32), nullable=False),
        sa.Column("original_ai_snapshot", _JSONB, nullable=False),
        sa.Column("manual_corrections", _JSONB, nullable=True),
        sa.Column("review_notes", sa.Text(), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["case_id"], ["customer_cases.id"], name=op.f("fk_astrologer_reviews_case_id_customer_cases"), ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["combined_analysis_id"], ["combined_analysis.id"], name=op.f("fk_astrologer_reviews_combined_analysis_id_combined_analysis"), ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["reviewer_id"], ["users.id"], name=op.f("fk_astrologer_reviews_reviewer_id_users"), ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_astrologer_reviews")),
    )
    op.create_index(op.f("ix_astrologer_reviews_case_id"), "astrologer_reviews", ["case_id"], unique=False)
    op.create_index(op.f("ix_astrologer_reviews_combined_analysis_id"), "astrologer_reviews", ["combined_analysis_id"], unique=False)

    op.create_table(
        "consultation_notes",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("case_id", sa.Uuid(), nullable=False),
        sa.Column("astrologer_id", sa.Uuid(), nullable=False),
        sa.Column("language", sa.String(length=32), nullable=False),
        sa.Column("summary_notes", sa.Text(), nullable=False),
        sa.Column("customer_feedback", sa.Text(), nullable=True),
        sa.Column("action_items", _JSONB, nullable=True),
        sa.Column("consultation_duration_minutes", sa.Integer(), nullable=True),
        sa.Column("consultation_datetime", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["astrologer_id"], ["users.id"], name=op.f("fk_consultation_notes_astrologer_id_users"), ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["case_id"], ["customer_cases.id"], name=op.f("fk_consultation_notes_case_id_customer_cases"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_consultation_notes")),
    )
    op.create_index(op.f("ix_consultation_notes_case_id"), "consultation_notes", ["case_id"], unique=False)

    op.create_table(
        "customer_reports",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("case_id", sa.Uuid(), nullable=False),
        sa.Column("customer_id", sa.Uuid(), nullable=False),
        sa.Column("combined_analysis_id", sa.Uuid(), nullable=False),
        sa.Column("report_number", sa.String(length=48), nullable=False),
        sa.Column("language", sa.String(length=32), nullable=False),
        sa.Column("file_name", sa.String(length=255), nullable=False),
        sa.Column("storage_key", sa.String(length=512), nullable=False),
        sa.Column("sha256_checksum", sa.String(length=64), nullable=False),
        sa.Column("file_size_bytes", sa.Integer(), nullable=False),
        sa.Column("is_approved_snapshot", sa.Boolean(), nullable=False),
        sa.Column("generated_by", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["case_id"], ["customer_cases.id"], name=op.f("fk_customer_reports_case_id_customer_cases"), ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["combined_analysis_id"], ["combined_analysis.id"], name=op.f("fk_customer_reports_combined_analysis_id_combined_analysis"), ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["customer_id"], ["customers.id"], name=op.f("fk_customer_reports_customer_id_customers"), ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["generated_by"], ["users.id"], name=op.f("fk_customer_reports_generated_by_users"), ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_customer_reports")),
        sa.UniqueConstraint("report_number", name=op.f("uq_customer_reports_report_number")),
        sa.UniqueConstraint("storage_key", name=op.f("uq_customer_reports_storage_key")),
    )
    op.create_index(op.f("ix_customer_reports_case_id"), "customer_reports", ["case_id"], unique=False)
    op.create_index(op.f("ix_customer_reports_customer_id"), "customer_reports", ["customer_id"], unique=False)
    op.create_index(op.f("ix_customer_reports_report_number"), "customer_reports", ["report_number"], unique=False)

    op.create_table(
        "background_jobs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("job_type", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("case_id", sa.Uuid(), nullable=True),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("celery_task_id", sa.String(length=128), nullable=True),
        sa.Column("payload", _JSONB, nullable=True),
        sa.Column("result_payload", _JSONB, nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["case_id"], ["customer_cases.id"], name=op.f("fk_background_jobs_case_id_customer_cases"), ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], name=op.f("fk_background_jobs_created_by_users"), ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_background_jobs")),
    )
    op.create_index(op.f("ix_background_jobs_case_id"), "background_jobs", ["case_id"], unique=False)
    op.create_index(op.f("ix_background_jobs_job_type"), "background_jobs", ["job_type"], unique=False)
    op.create_index(op.f("ix_background_jobs_status"), "background_jobs", ["status"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_background_jobs_status"), table_name="background_jobs")
    op.drop_index(op.f("ix_background_jobs_job_type"), table_name="background_jobs")
    op.drop_index(op.f("ix_background_jobs_case_id"), table_name="background_jobs")
    op.drop_table("background_jobs")
    op.drop_index(op.f("ix_customer_reports_report_number"), table_name="customer_reports")
    op.drop_index(op.f("ix_customer_reports_customer_id"), table_name="customer_reports")
    op.drop_index(op.f("ix_customer_reports_case_id"), table_name="customer_reports")
    op.drop_table("customer_reports")
    op.drop_index(op.f("ix_consultation_notes_case_id"), table_name="consultation_notes")
    op.drop_table("consultation_notes")
    op.drop_index(op.f("ix_astrologer_reviews_combined_analysis_id"), table_name="astrologer_reviews")
    op.drop_index(op.f("ix_astrologer_reviews_case_id"), table_name="astrologer_reviews")
    op.drop_table("astrologer_reviews")
    op.drop_index(op.f("ix_customer_remedies_customer_id"), table_name="customer_remedies")
    op.drop_index(op.f("ix_customer_remedies_case_id"), table_name="customer_remedies")
    op.drop_index(op.f("ix_customer_remedies_approval_status"), table_name="customer_remedies")
    op.drop_table("customer_remedies")
    op.drop_index(op.f("ix_remedy_rules_remedy_id"), table_name="remedy_rules")
    op.drop_table("remedy_rules")
    op.drop_index(op.f("ix_remedies_remedy_type"), table_name="remedies")
    op.drop_index(op.f("ix_remedies_remedy_code"), table_name="remedies")
    op.drop_index(op.f("ix_remedies_related_planet"), table_name="remedies")
    op.drop_index(op.f("ix_remedies_astrology_system"), table_name="remedies")
    op.drop_table("remedies")
    op.drop_index(op.f("ix_astrologer_ai_messages_case_id"), table_name="astrologer_ai_messages")
    op.drop_index(op.f("ix_astrologer_ai_messages_astrologer_id"), table_name="astrologer_ai_messages")
    op.drop_table("astrologer_ai_messages")
    op.drop_index(op.f("ix_combined_analysis_review_status"), table_name="combined_analysis")
    op.drop_index(op.f("ix_combined_analysis_customer_id"), table_name="combined_analysis")
    op.drop_index(op.f("ix_combined_analysis_case_id"), table_name="combined_analysis")
    op.drop_table("combined_analysis")
    op.drop_index(op.f("ix_astrology_rules_rule_code"), table_name="astrology_rules")
    op.drop_index(op.f("ix_astrology_rules_category"), table_name="astrology_rules")
    op.drop_index(op.f("ix_astrology_rules_astrology_system"), table_name="astrology_rules")
    op.drop_index(op.f("ix_astrology_rules_approval_status"), table_name="astrology_rules")
    op.drop_table("astrology_rules")
    op.drop_index(op.f("ix_knowledge_embeddings_chunk_id"), table_name="knowledge_embeddings")
    op.drop_table("knowledge_embeddings")
    op.drop_index(op.f("ix_knowledge_chunks_source_id"), table_name="knowledge_chunks")
    op.drop_index(op.f("ix_knowledge_chunks_document_id"), table_name="knowledge_chunks")
    op.drop_index(op.f("ix_knowledge_chunks_astrology_system"), table_name="knowledge_chunks")
    op.drop_table("knowledge_chunks")
    op.drop_index(op.f("ix_knowledge_documents_source_id"), table_name="knowledge_documents")
    op.drop_index(op.f("ix_knowledge_documents_approval_status"), table_name="knowledge_documents")
    op.drop_table("knowledge_documents")
    op.drop_index(op.f("ix_knowledge_sources_source_key"), table_name="knowledge_sources")
    op.drop_index(op.f("ix_knowledge_sources_astrology_system"), table_name="knowledge_sources")
    op.drop_table("knowledge_sources")
    op.drop_index(op.f("ix_api_usage_logs_user_id"), table_name="api_usage_logs")
    op.drop_index(op.f("ix_api_usage_logs_provider_name"), table_name="api_usage_logs")
    op.drop_index(op.f("ix_api_usage_logs_feature_key"), table_name="api_usage_logs")
    op.drop_index(op.f("ix_api_usage_logs_created_at"), table_name="api_usage_logs")
    op.drop_index(op.f("ix_api_usage_logs_case_id"), table_name="api_usage_logs")
    op.drop_table("api_usage_logs")
    op.drop_index(op.f("ix_astrology_api_responses_request_hash"), table_name="astrology_api_responses")
    op.drop_index(op.f("ix_astrology_api_responses_provider_name"), table_name="astrology_api_responses")
    op.drop_table("astrology_api_responses")
    op.drop_index(op.f("ix_astrology_calculations_system_key"), table_name="astrology_calculations")
    op.drop_index(op.f("ix_astrology_calculations_provider_name"), table_name="astrology_calculations")
    op.drop_index(op.f("ix_astrology_calculations_customer_id"), table_name="astrology_calculations")
    op.drop_index(op.f("ix_astrology_calculations_case_id"), table_name="astrology_calculations")
    op.drop_index(op.f("ix_astrology_calculations_cache_key"), table_name="astrology_calculations")
    op.drop_table("astrology_calculations")
    op.drop_index(op.f("ix_provider_capabilities_provider_id"), table_name="provider_capabilities")
    op.drop_index(op.f("ix_provider_capabilities_feature_key"), table_name="provider_capabilities")
    op.drop_table("provider_capabilities")
    op.drop_index(op.f("ix_astrology_providers_provider_key"), table_name="astrology_providers")
    op.drop_table("astrology_providers")
