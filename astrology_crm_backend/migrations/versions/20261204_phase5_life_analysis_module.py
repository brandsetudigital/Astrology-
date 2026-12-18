"""phase5_life_analysis_module

Revision ID: b7e9d1a4c302
Revises: 8a4f2c9d1b30
Create Date: 2026-12-04 12:30:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "b7e9d1a4c302"
down_revision: Union[str, None] = "8a4f2c9d1b30"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_JSONB = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def _std_meta_cols() -> list[sa.Column]:
    return [
        sa.Column("customer_id", sa.Uuid(), nullable=False),
        sa.Column("case_id", sa.Uuid(), nullable=False),
        sa.Column("birth_profile_version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("calculation_run_id", sa.Uuid(), nullable=True),
        sa.Column("astrology_module", sa.String(length=48), nullable=False),
        sa.Column("rule_version", sa.String(length=32), nullable=False, server_default="v2.0"),
        sa.Column("knowledge_source", sa.String(length=255), nullable=True),
        sa.Column("review_status", sa.String(length=32), nullable=False, server_default="draft"),
        sa.Column("reviewed_by", sa.Uuid(), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    ]


def upgrade() -> None:
    # 1. Life Analysis Master Runs
    op.create_table(
        "life_analysis_runs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("case_id", sa.Uuid(), nullable=False),
        sa.Column("customer_id", sa.Uuid(), nullable=False),
        sa.Column("birth_profile_id", sa.Uuid(), nullable=True),
        sa.Column("birth_profile_version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("calculation_run_id", sa.Uuid(), nullable=True),
        sa.Column("combined_analysis_id", sa.Uuid(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("language", sa.String(length=32), nullable=False, server_default="hinglish"),
        sa.Column("astrology_module", sa.String(length=48), nullable=False),
        sa.Column("rule_version", sa.String(length=32), nullable=False),
        sa.Column("knowledge_source", sa.String(length=255), nullable=True),
        sa.Column("response_payload", _JSONB, nullable=False),
        sa.Column("review_status", sa.String(length=32), nullable=False, server_default="draft"),
        sa.Column("created_by", sa.Uuid(), nullable=False),
        sa.Column("reviewed_by", sa.Uuid(), nullable=True),
        sa.Column("approved_by", sa.Uuid(), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["case_id"], ["customer_cases.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["customer_id"], ["customers.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["birth_profile_id"], ["customer_birth_profiles.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["calculation_run_id"], ["calculation_runs.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["combined_analysis_id"], ["combined_analysis.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["reviewed_by"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["approved_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_life_analysis_runs")),
    )
    op.create_index(op.f("ix_life_analysis_runs_case_id"), "life_analysis_runs", ["case_id"])
    op.create_index(op.f("ix_life_analysis_runs_customer_id"), "life_analysis_runs", ["customer_id"])
    op.create_index(op.f("ix_life_analysis_runs_review_status"), "life_analysis_runs", ["review_status"])

    # 2. Past Period Analysis
    op.create_table(
        "past_period_analysis",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("life_analysis_run_id", sa.Uuid(), nullable=False),
        *_std_meta_cols(),
        sa.Column("period_type", sa.String(length=48), nullable=False),
        sa.Column("lord_or_cycle", sa.String(length=96), nullable=False),
        sa.Column("start_date", sa.String(length=32), nullable=True),
        sa.Column("end_date", sa.String(length=32), nullable=True),
        sa.Column("traditional_interpretation", sa.Text(), nullable=False),
        sa.Column("customer_reported_event", sa.Text(), nullable=True),
        sa.Column("comparison_notes", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(["life_analysis_run_id"], ["life_analysis_runs.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["customer_id"], ["customers.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["case_id"], ["customer_cases.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["calculation_run_id"], ["calculation_runs.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["reviewed_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_past_period_analysis")),
    )
    op.create_index(op.f("ix_past_period_analysis_case_id"), "past_period_analysis", ["case_id"])
    op.create_index(op.f("ix_past_period_analysis_life_analysis_run_id"), "past_period_analysis", ["life_analysis_run_id"])

    # 3. Present Period Analysis
    op.create_table(
        "present_period_analysis",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("life_analysis_run_id", sa.Uuid(), nullable=False),
        *_std_meta_cols(),
        sa.Column("active_mahadasha", sa.String(length=32), nullable=True),
        sa.Column("active_antardasha", sa.String(length=32), nullable=True),
        sa.Column("active_pratyantardasha", sa.String(length=32), nullable=True),
        sa.Column("current_transits", _JSONB, nullable=False),
        sa.Column("reported_difficulties", _JSONB, nullable=False),
        sa.Column("life_area_themes", _JSONB, nullable=False),
        sa.Column("practical_priorities", _JSONB, nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(["life_analysis_run_id"], ["life_analysis_runs.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["customer_id"], ["customers.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["case_id"], ["customer_cases.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["calculation_run_id"], ["calculation_runs.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["reviewed_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_present_period_analysis")),
    )
    op.create_index(op.f("ix_present_period_analysis_case_id"), "present_period_analysis", ["case_id"])

    # 4. Future Period Analysis
    op.create_table(
        "future_period_analysis",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("life_analysis_run_id", sa.Uuid(), nullable=False),
        *_std_meta_cols(),
        sa.Column("horizon_key", sa.String(length=32), nullable=False),
        sa.Column("start_date", sa.String(length=32), nullable=False),
        sa.Column("end_date", sa.String(length=32), nullable=False),
        sa.Column("applicable_dasha", _JSONB, nullable=False),
        sa.Column("applicable_transits", _JSONB, nullable=False),
        sa.Column("matched_rules", _JSONB, nullable=False),
        sa.Column("traditional_opportunities", _JSONB, nullable=False),
        sa.Column("traditional_challenges", _JSONB, nullable=False),
        sa.Column("practical_guidance", _JSONB, nullable=False),
        sa.Column("limitations", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(["life_analysis_run_id"], ["life_analysis_runs.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["customer_id"], ["customers.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["case_id"], ["customer_cases.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["calculation_run_id"], ["calculation_runs.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["reviewed_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_future_period_analysis")),
    )
    op.create_index(op.f("ix_future_period_analysis_case_id"), "future_period_analysis", ["case_id"])
    op.create_index(op.f("ix_future_period_analysis_horizon_key"), "future_period_analysis", ["horizon_key"])

    # 5. Life Area Analysis
    op.create_table(
        "life_area_analysis",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("life_analysis_run_id", sa.Uuid(), nullable=False),
        *_std_meta_cols(),
        sa.Column("area_key", sa.String(length=32), nullable=False),
        sa.Column("relevant_houses", _JSONB, nullable=False),
        sa.Column("relevant_planets", _JSONB, nullable=False),
        sa.Column("divisional_factors", _JSONB, nullable=False),
        sa.Column("traditional_themes", _JSONB, nullable=False),
        sa.Column("opportunities", _JSONB, nullable=False),
        sa.Column("challenges", _JSONB, nullable=False),
        sa.Column("practical_guidance", _JSONB, nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(["life_analysis_run_id"], ["life_analysis_runs.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["customer_id"], ["customers.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["case_id"], ["customer_cases.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["calculation_run_id"], ["calculation_runs.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["reviewed_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_life_area_analysis")),
    )
    op.create_index(op.f("ix_life_area_analysis_case_id"), "life_area_analysis", ["case_id"])

    # 6. Customer Problem Analysis
    op.create_table(
        "customer_problem_analysis",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("life_analysis_run_id", sa.Uuid(), nullable=True),
        sa.Column("problem_id", sa.Uuid(), nullable=True),
        *_std_meta_cols(),
        sa.Column("problem_category", sa.String(length=64), nullable=False),
        sa.Column("problem_title", sa.String(length=200), nullable=False),
        sa.Column("reported_facts", _JSONB, nullable=False),
        sa.Column("analyzed_factors", _JSONB, nullable=False),
        sa.Column("traditional_interpretation", sa.Text(), nullable=False),
        sa.Column("opportunity_windows", _JSONB, nullable=False),
        sa.Column("practical_guidance", _JSONB, nullable=False),
        sa.Column("medical_disclaimer", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(["life_analysis_run_id"], ["life_analysis_runs.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["problem_id"], ["customer_problems.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["customer_id"], ["customers.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["case_id"], ["customer_cases.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["calculation_run_id"], ["calculation_runs.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["reviewed_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_customer_problem_analysis")),
    )
    op.create_index(op.f("ix_customer_problem_analysis_case_id"), "customer_problem_analysis", ["case_id"])

    # 7. Success Guidance
    op.create_table(
        "success_guidance",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("life_analysis_run_id", sa.Uuid(), nullable=True),
        *_std_meta_cols(),
        sa.Column("category", sa.String(length=64), nullable=False),
        sa.Column("horizon", sa.String(length=32), nullable=False),
        sa.Column("practical_actions", _JSONB, nullable=False),
        sa.Column("traditional_practices", _JSONB, nullable=False),
        sa.Column("challenges_to_consider", _JSONB, nullable=False),
        sa.Column("priority_level", sa.String(length=24), nullable=False),
        sa.ForeignKeyConstraint(["life_analysis_run_id"], ["life_analysis_runs.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["customer_id"], ["customers.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["case_id"], ["customer_cases.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["calculation_run_id"], ["calculation_runs.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["reviewed_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_success_guidance")),
    )
    op.create_index(op.f("ix_success_guidance_case_id"), "success_guidance", ["case_id"])

    # 8. Traditional Timing Windows
    op.create_table(
        "traditional_timing_windows",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("life_analysis_run_id", sa.Uuid(), nullable=False),
        *_std_meta_cols(),
        sa.Column("domain", sa.String(length=64), nullable=False),
        sa.Column("window_label", sa.String(length=120), nullable=False),
        sa.Column("start_date", sa.String(length=32), nullable=False),
        sa.Column("end_date", sa.String(length=32), nullable=False),
        sa.Column("dasha_combination", sa.String(length=120), nullable=False),
        sa.Column("transit_support", sa.Text(), nullable=False),
        sa.Column("traditional_theme", sa.Text(), nullable=False),
        sa.Column("limitations", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(["life_analysis_run_id"], ["life_analysis_runs.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["customer_id"], ["customers.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["case_id"], ["customer_cases.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["calculation_run_id"], ["calculation_runs.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["reviewed_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_traditional_timing_windows")),
    )
    op.create_index(op.f("ix_traditional_timing_windows_case_id"), "traditional_timing_windows", ["case_id"])

    # 9. Customer Question Answers
    op.create_table(
        "customer_question_answers",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("life_analysis_run_id", sa.Uuid(), nullable=True),
        *_std_meta_cols(),
        sa.Column("question_text", sa.Text(), nullable=False),
        sa.Column("question_category", sa.String(length=64), nullable=False),
        sa.Column("language", sa.String(length=32), nullable=False),
        sa.Column("reported_facts", _JSONB, nullable=False),
        sa.Column("calculated_data", _JSONB, nullable=False),
        sa.Column("individual_results", _JSONB, nullable=False),
        sa.Column("matched_rules", _JSONB, nullable=False),
        sa.Column("combined_interpretation", sa.Text(), nullable=False),
        sa.Column("timing_windows", _JSONB, nullable=False),
        sa.Column("practical_action_plan", _JSONB, nullable=False),
        sa.Column("eligible_remedies", _JSONB, nullable=False),
        sa.Column("sources", _JSONB, nullable=False),
        sa.Column("limitations", _JSONB, nullable=False),
        sa.Column("consultation_explanation", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(["life_analysis_run_id"], ["life_analysis_runs.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["customer_id"], ["customers.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["case_id"], ["customer_cases.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["calculation_run_id"], ["calculation_runs.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["reviewed_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_customer_question_answers")),
    )
    op.create_index(op.f("ix_customer_question_answers_case_id"), "customer_question_answers", ["case_id"])

    # 10. Analysis Sources
    op.create_table(
        "analysis_sources",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("life_analysis_run_id", sa.Uuid(), nullable=False),
        *_std_meta_cols(),
        sa.Column("citation_detail", sa.String(length=255), nullable=True),
        sa.Column("source_type", sa.String(length=48), nullable=False),
        sa.ForeignKeyConstraint(["life_analysis_run_id"], ["life_analysis_runs.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["customer_id"], ["customers.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["case_id"], ["customer_cases.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["calculation_run_id"], ["calculation_runs.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["reviewed_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_analysis_sources")),
    )
    op.create_index(op.f("ix_analysis_sources_case_id"), "analysis_sources", ["case_id"])

    # 11. Remedy Execution History & extended remedy columns
    op.create_table(
        "remedy_execution_history",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("customer_remedy_id", sa.Uuid(), nullable=False),
        sa.Column("case_id", sa.Uuid(), nullable=False),
        sa.Column("customer_id", sa.Uuid(), nullable=False),
        sa.Column("event_type", sa.String(length=48), nullable=False),
        sa.Column("actor_id", sa.Uuid(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("snapshot_json", _JSONB, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["customer_remedy_id"], ["customer_remedies.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["case_id"], ["customer_cases.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["customer_id"], ["customers.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["actor_id"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_remedy_execution_history")),
    )
    op.create_index(op.f("ix_remedy_execution_history_case_id"), "remedy_execution_history", ["case_id"])

    # 12. Consultation Scripts
    op.create_table(
        "consultation_scripts",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("case_id", sa.Uuid(), nullable=False),
        sa.Column("customer_id", sa.Uuid(), nullable=False),
        sa.Column("life_analysis_run_id", sa.Uuid(), nullable=True),
        sa.Column("birth_profile_version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("calculation_run_id", sa.Uuid(), nullable=True),
        sa.Column("astrology_module", sa.String(length=48), nullable=False),
        sa.Column("rule_version", sa.String(length=32), nullable=False),
        sa.Column("knowledge_source", sa.String(length=255), nullable=True),
        sa.Column("language", sa.String(length=32), nullable=False),
        sa.Column("situation_summary", sa.Text(), nullable=False),
        sa.Column("reported_problems", _JSONB, nullable=False),
        sa.Column("calculation_findings", _JSONB, nullable=False),
        sa.Column("traditional_interpretations", _JSONB, nullable=False),
        sa.Column("method_differences", _JSONB, nullable=False),
        sa.Column("confirmation_questions", _JSONB, nullable=False),
        sa.Column("missing_information", _JSONB, nullable=False),
        sa.Column("explanation_order", _JSONB, nullable=False),
        sa.Column("approved_remedies", _JSONB, nullable=False),
        sa.Column("practical_guidance", _JSONB, nullable=False),
        sa.Column("follow_up_points", _JSONB, nullable=False),
        sa.Column("customer_friendly_script", sa.Text(), nullable=False),
        sa.Column("review_status", sa.String(length=32), nullable=False, server_default="draft"),
        sa.Column("reviewed_by", sa.Uuid(), nullable=True),
        sa.Column("approved_by", sa.Uuid(), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["case_id"], ["customer_cases.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["customer_id"], ["customers.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["life_analysis_run_id"], ["life_analysis_runs.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["calculation_run_id"], ["calculation_runs.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["reviewed_by"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["approved_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_consultation_scripts")),
    )
    op.create_index(op.f("ix_consultation_scripts_case_id"), "consultation_scripts", ["case_id"])

    # 13. Report Versions & non-destructive column extensions on existing tables
    op.create_table(
        "report_versions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("report_id", sa.Uuid(), nullable=False),
        sa.Column("case_id", sa.Uuid(), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("report_type", sa.String(length=48), nullable=False),
        sa.Column("template_key", sa.String(length=48), nullable=False),
        sa.Column("language", sa.String(length=32), nullable=False),
        sa.Column("renderer", sa.String(length=48), nullable=False),
        sa.Column("file_name", sa.String(length=255), nullable=False),
        sa.Column("storage_key", sa.String(length=512), nullable=False),
        sa.Column("sha256_checksum", sa.String(length=64), nullable=False),
        sa.Column("file_size_bytes", sa.Integer(), nullable=False),
        sa.Column("is_approved_snapshot", sa.Boolean(), nullable=False),
        sa.Column("generated_by", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["report_id"], ["customer_reports.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["case_id"], ["customer_cases.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["generated_by"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_report_versions")),
    )
    op.create_index(op.f("ix_report_versions_report_id"), "report_versions", ["report_id"])
    op.create_index(op.f("ix_report_versions_case_id"), "report_versions", ["case_id"])

    with op.batch_alter_table("remedies") as batch:
        batch.add_column(sa.Column("mantra_text", sa.Text(), nullable=True))
        batch.add_column(sa.Column("repetition_count", sa.String(length=64), nullable=True))
        batch.add_column(sa.Column("estimated_cost", sa.String(length=64), nullable=True))
        batch.add_column(
            sa.Column("verification_status", sa.String(length=32), nullable=False, server_default="expert_verified")
        )

    with op.batch_alter_table("customer_remedies") as batch:
        batch.add_column(sa.Column("mantra_text", sa.Text(), nullable=True))
        batch.add_column(sa.Column("repetition_count", sa.String(length=64), nullable=True))
        batch.add_column(sa.Column("estimated_cost", sa.String(length=64), nullable=True))
        batch.add_column(
            sa.Column("verification_status", sa.String(length=32), nullable=False, server_default="expert_verified")
        )

    with op.batch_alter_table("customer_reports") as batch:
        batch.alter_column("combined_analysis_id", existing_type=sa.Uuid(), nullable=True)
        batch.add_column(sa.Column("life_analysis_run_id", sa.Uuid(), nullable=True))
        batch.add_column(
            sa.Column("report_type", sa.String(length=48), nullable=False, server_default="consultation_summary")
        )
        batch.add_column(sa.Column("template_key", sa.String(length=48), nullable=False, server_default="standard"))
        batch.add_column(sa.Column("version", sa.Integer(), nullable=False, server_default="1"))


def downgrade() -> None:
    with op.batch_alter_table("customer_reports") as batch:
        batch.drop_column("version")
        batch.drop_column("template_key")
        batch.drop_column("report_type")
        batch.drop_column("life_analysis_run_id")

    with op.batch_alter_table("customer_remedies") as batch:
        batch.drop_column("verification_status")
        batch.drop_column("estimated_cost")
        batch.drop_column("repetition_count")
        batch.drop_column("mantra_text")

    with op.batch_alter_table("remedies") as batch:
        batch.drop_column("verification_status")
        batch.drop_column("estimated_cost")
        batch.drop_column("repetition_count")
        batch.drop_column("mantra_text")

    op.drop_table("report_versions")
    op.drop_table("consultation_scripts")
    op.drop_table("remedy_execution_history")
    op.drop_table("analysis_sources")
    op.drop_table("customer_question_answers")
    op.drop_table("traditional_timing_windows")
    op.drop_table("success_guidance")
    op.drop_table("customer_problem_analysis")
    op.drop_table("life_area_analysis")
    op.drop_table("future_period_analysis")
    op.drop_table("present_period_analysis")
    op.drop_table("past_period_analysis")
    op.drop_table("life_analysis_runs")
