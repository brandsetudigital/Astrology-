"""SQLAlchemy models for Sampoorna Jeevan Vishleshan (Complete Life Analysis) persistence."""

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy import Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, JSONBType, UUIDType
from app.core.enums import ReviewStatus


def _utcnow() -> datetime:
    return datetime.now(UTC)


def _review_status_col(*, default: ReviewStatus = ReviewStatus.DRAFT, index: bool = False) -> Any:
    return mapped_column(
        SAEnum(
            ReviewStatus,
            name="review_status",
            values_callable=lambda enum_cls: [m.value for m in enum_cls],
            native_enum=False,
            length=32,
        ),
        default=default,
        nullable=False,
        index=index,
    )


class LifeAnalysisRun(Base):
    """Master versioned Complete Life Analysis run (initially DRAFT until Astrologer approval)."""

    __tablename__ = "life_analysis_runs"

    id: Mapped[uuid.UUID] = mapped_column(UUIDType, primary_key=True, default=uuid.uuid4)
    case_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType, ForeignKey("customer_cases.id", ondelete="CASCADE"), nullable=False, index=True
    )
    customer_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType, ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    birth_profile_id: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType, ForeignKey("customer_birth_profiles.id", ondelete="SET NULL"), nullable=True
    )
    birth_profile_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    calculation_run_id: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType, ForeignKey("calculation_runs.id", ondelete="SET NULL"), nullable=True
    )
    combined_analysis_id: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType, ForeignKey("combined_analysis.id", ondelete="SET NULL"), nullable=True
    )
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    language: Mapped[str] = mapped_column(String(32), default="hinglish", nullable=False)
    astrology_module: Mapped[str] = mapped_column(
        String(48), default="sampoorna_jeevan_vishleshan", nullable=False
    )
    rule_version: Mapped[str] = mapped_column(String(32), default="v2.0", nullable=False)
    knowledge_source: Mapped[str | None] = mapped_column(String(255), nullable=True)
    response_payload: Mapped[dict[str, Any]] = mapped_column(JSONBType, nullable=False)
    review_status: Mapped[ReviewStatus] = _review_status_col(default=ReviewStatus.DRAFT, index=True)
    created_by: Mapped[uuid.UUID] = mapped_column(
        UUIDType, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    approved_by: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    is_invalidated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    invalidated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    invalidated_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class PastPeriodAnalysis(Base):
    """Historical Dasha/annual period analysis vs optional customer-confirmed events."""

    __tablename__ = "past_period_analysis"

    id: Mapped[uuid.UUID] = mapped_column(UUIDType, primary_key=True, default=uuid.uuid4)
    life_analysis_run_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType, ForeignKey("life_analysis_runs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    customer_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType, ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    case_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType, ForeignKey("customer_cases.id", ondelete="CASCADE"), nullable=False, index=True
    )
    birth_profile_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    calculation_run_id: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType, ForeignKey("calculation_runs.id", ondelete="SET NULL"), nullable=True
    )
    astrology_module: Mapped[str] = mapped_column(String(48), default="vedic", nullable=False)
    rule_version: Mapped[str] = mapped_column(String(32), default="v2.0", nullable=False)
    knowledge_source: Mapped[str | None] = mapped_column(String(255), nullable=True)
    period_type: Mapped[str] = mapped_column(String(48), nullable=False)
    lord_or_cycle: Mapped[str] = mapped_column(String(96), nullable=False)
    start_date: Mapped[str | None] = mapped_column(String(32), nullable=True)
    end_date: Mapped[str | None] = mapped_column(String(32), nullable=True)
    traditional_interpretation: Mapped[str] = mapped_column(Text, nullable=False)
    customer_reported_event: Mapped[str | None] = mapped_column(Text, nullable=True)
    comparison_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    review_status: Mapped[ReviewStatus] = _review_status_col(default=ReviewStatus.DRAFT)
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class PresentPeriodAnalysis(Base):
    """Current Dasha, Gochar, life themes, and reported problems separation."""

    __tablename__ = "present_period_analysis"

    id: Mapped[uuid.UUID] = mapped_column(UUIDType, primary_key=True, default=uuid.uuid4)
    life_analysis_run_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType, ForeignKey("life_analysis_runs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    customer_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType, ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    case_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType, ForeignKey("customer_cases.id", ondelete="CASCADE"), nullable=False, index=True
    )
    birth_profile_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    calculation_run_id: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType, ForeignKey("calculation_runs.id", ondelete="SET NULL"), nullable=True
    )
    astrology_module: Mapped[str] = mapped_column(String(48), default="vedic", nullable=False)
    rule_version: Mapped[str] = mapped_column(String(32), default="v2.0", nullable=False)
    knowledge_source: Mapped[str | None] = mapped_column(String(255), nullable=True)
    active_mahadasha: Mapped[str | None] = mapped_column(String(32), nullable=True)
    active_antardasha: Mapped[str | None] = mapped_column(String(32), nullable=True)
    active_pratyantardasha: Mapped[str | None] = mapped_column(String(32), nullable=True)
    current_transits: Mapped[list[dict[str, Any]]] = mapped_column(JSONBType, default=list, nullable=False)
    reported_difficulties: Mapped[list[dict[str, Any]]] = mapped_column(JSONBType, default=list, nullable=False)
    life_area_themes: Mapped[dict[str, Any]] = mapped_column(JSONBType, default=dict, nullable=False)
    practical_priorities: Mapped[list[str]] = mapped_column(JSONBType, default=list, nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    review_status: Mapped[ReviewStatus] = _review_status_col(default=ReviewStatus.DRAFT)
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class FuturePeriodAnalysis(Base):
    """Future traditional analysis across 30d, 3m, 6m, 12m, 2y, 5y, and long-term Dasha."""

    __tablename__ = "future_period_analysis"

    id: Mapped[uuid.UUID] = mapped_column(UUIDType, primary_key=True, default=uuid.uuid4)
    life_analysis_run_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType, ForeignKey("life_analysis_runs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    customer_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType, ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    case_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType, ForeignKey("customer_cases.id", ondelete="CASCADE"), nullable=False, index=True
    )
    birth_profile_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    calculation_run_id: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType, ForeignKey("calculation_runs.id", ondelete="SET NULL"), nullable=True
    )
    astrology_module: Mapped[str] = mapped_column(String(48), default="vedic", nullable=False)
    rule_version: Mapped[str] = mapped_column(String(32), default="v2.0", nullable=False)
    knowledge_source: Mapped[str | None] = mapped_column(String(255), nullable=True)
    horizon_key: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    start_date: Mapped[str] = mapped_column(String(32), nullable=False)
    end_date: Mapped[str] = mapped_column(String(32), nullable=False)
    applicable_dasha: Mapped[dict[str, Any]] = mapped_column(JSONBType, default=dict, nullable=False)
    applicable_transits: Mapped[list[dict[str, Any]]] = mapped_column(JSONBType, default=list, nullable=False)
    matched_rules: Mapped[list[dict[str, Any]]] = mapped_column(JSONBType, default=list, nullable=False)
    traditional_opportunities: Mapped[list[str]] = mapped_column(JSONBType, default=list, nullable=False)
    traditional_challenges: Mapped[list[str]] = mapped_column(JSONBType, default=list, nullable=False)
    practical_guidance: Mapped[list[str]] = mapped_column(JSONBType, default=list, nullable=False)
    limitations: Mapped[str] = mapped_column(Text, nullable=False)
    review_status: Mapped[ReviewStatus] = _review_status_col(default=ReviewStatus.DRAFT)
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class LifeAreaAnalysis(Base):
    """Dedicated life-area traditional & practical analysis (career, business, finance, marriage, etc.)."""

    __tablename__ = "life_area_analysis"

    id: Mapped[uuid.UUID] = mapped_column(UUIDType, primary_key=True, default=uuid.uuid4)
    life_analysis_run_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType, ForeignKey("life_analysis_runs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    customer_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType, ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    case_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType, ForeignKey("customer_cases.id", ondelete="CASCADE"), nullable=False, index=True
    )
    birth_profile_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    calculation_run_id: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType, ForeignKey("calculation_runs.id", ondelete="SET NULL"), nullable=True
    )
    astrology_module: Mapped[str] = mapped_column(String(48), default="multi_system", nullable=False)
    rule_version: Mapped[str] = mapped_column(String(32), default="v2.0", nullable=False)
    knowledge_source: Mapped[str | None] = mapped_column(String(255), nullable=True)
    area_key: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    relevant_houses: Mapped[list[dict[str, Any]]] = mapped_column(JSONBType, default=list, nullable=False)
    relevant_planets: Mapped[list[dict[str, Any]]] = mapped_column(JSONBType, default=list, nullable=False)
    divisional_factors: Mapped[dict[str, Any]] = mapped_column(JSONBType, default=dict, nullable=False)
    traditional_themes: Mapped[list[str]] = mapped_column(JSONBType, default=list, nullable=False)
    opportunities: Mapped[list[str]] = mapped_column(JSONBType, default=list, nullable=False)
    challenges: Mapped[list[str]] = mapped_column(JSONBType, default=list, nullable=False)
    practical_guidance: Mapped[list[str]] = mapped_column(JSONBType, default=list, nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    review_status: Mapped[ReviewStatus] = _review_status_col(default=ReviewStatus.DRAFT)
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class CustomerProblemAnalysis(Base):
    """Problem-wise astrology analysis for each customer-reported problem in a case."""

    __tablename__ = "customer_problem_analysis"

    id: Mapped[uuid.UUID] = mapped_column(UUIDType, primary_key=True, default=uuid.uuid4)
    life_analysis_run_id: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType, ForeignKey("life_analysis_runs.id", ondelete="CASCADE"), nullable=True, index=True
    )
    customer_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType, ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    case_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType, ForeignKey("customer_cases.id", ondelete="CASCADE"), nullable=False, index=True
    )
    problem_id: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType, ForeignKey("customer_problems.id", ondelete="SET NULL"), nullable=True
    )
    birth_profile_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    calculation_run_id: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType, ForeignKey("calculation_runs.id", ondelete="SET NULL"), nullable=True
    )
    astrology_module: Mapped[str] = mapped_column(String(48), default="problem_engine", nullable=False)
    rule_version: Mapped[str] = mapped_column(String(32), default="v2.0", nullable=False)
    knowledge_source: Mapped[str | None] = mapped_column(String(255), nullable=True)
    problem_category: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    problem_title: Mapped[str] = mapped_column(String(200), nullable=False)
    reported_facts: Mapped[dict[str, Any]] = mapped_column(JSONBType, default=dict, nullable=False)
    analyzed_factors: Mapped[dict[str, Any]] = mapped_column(JSONBType, default=dict, nullable=False)
    traditional_interpretation: Mapped[str] = mapped_column(Text, nullable=False)
    opportunity_windows: Mapped[list[dict[str, Any]]] = mapped_column(JSONBType, default=list, nullable=False)
    practical_guidance: Mapped[list[str]] = mapped_column(JSONBType, default=list, nullable=False)
    medical_disclaimer: Mapped[str | None] = mapped_column(Text, nullable=True)
    review_status: Mapped[ReviewStatus] = _review_status_col(default=ReviewStatus.DRAFT)
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class SuccessGuidance(Base):
    """Structured practical and traditional life-improvement action plans."""

    __tablename__ = "success_guidance"

    id: Mapped[uuid.UUID] = mapped_column(UUIDType, primary_key=True, default=uuid.uuid4)
    life_analysis_run_id: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType, ForeignKey("life_analysis_runs.id", ondelete="CASCADE"), nullable=True, index=True
    )
    customer_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType, ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    case_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType, ForeignKey("customer_cases.id", ondelete="CASCADE"), nullable=False, index=True
    )
    birth_profile_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    calculation_run_id: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType, ForeignKey("calculation_runs.id", ondelete="SET NULL"), nullable=True
    )
    astrology_module: Mapped[str] = mapped_column(String(48), default="success_engine", nullable=False)
    rule_version: Mapped[str] = mapped_column(String(32), default="v2.0", nullable=False)
    knowledge_source: Mapped[str | None] = mapped_column(String(255), nullable=True)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    horizon: Mapped[str] = mapped_column(String(32), nullable=False)
    practical_actions: Mapped[list[str]] = mapped_column(JSONBType, default=list, nullable=False)
    traditional_practices: Mapped[list[str]] = mapped_column(JSONBType, default=list, nullable=False)
    challenges_to_consider: Mapped[list[str]] = mapped_column(JSONBType, default=list, nullable=False)
    priority_level: Mapped[str] = mapped_column(String(24), default="medium", nullable=False)
    review_status: Mapped[ReviewStatus] = _review_status_col(default=ReviewStatus.DRAFT)
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class TraditionalTimingWindow(Base):
    """Calculated Dasha + Gochar traditional timing windows per domain."""

    __tablename__ = "traditional_timing_windows"

    id: Mapped[uuid.UUID] = mapped_column(UUIDType, primary_key=True, default=uuid.uuid4)
    life_analysis_run_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType, ForeignKey("life_analysis_runs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    customer_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType, ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    case_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType, ForeignKey("customer_cases.id", ondelete="CASCADE"), nullable=False, index=True
    )
    birth_profile_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    calculation_run_id: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType, ForeignKey("calculation_runs.id", ondelete="SET NULL"), nullable=True
    )
    astrology_module: Mapped[str] = mapped_column(String(48), default="timeline_engine", nullable=False)
    rule_version: Mapped[str] = mapped_column(String(32), default="v2.0", nullable=False)
    knowledge_source: Mapped[str | None] = mapped_column(String(255), nullable=True)
    domain: Mapped[str] = mapped_column(String(64), nullable=False)
    window_label: Mapped[str] = mapped_column(String(120), nullable=False)
    start_date: Mapped[str] = mapped_column(String(32), nullable=False)
    end_date: Mapped[str] = mapped_column(String(32), nullable=False)
    dasha_combination: Mapped[str] = mapped_column(String(120), nullable=False)
    transit_support: Mapped[str] = mapped_column(Text, nullable=False)
    traditional_theme: Mapped[str] = mapped_column(Text, nullable=False)
    limitations: Mapped[str] = mapped_column(Text, nullable=False)
    review_status: Mapped[ReviewStatus] = _review_status_col(default=ReviewStatus.DRAFT)
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class CustomerQuestionAnswer(Base):
    """Structured multi-system answer for each specific customer question."""

    __tablename__ = "customer_question_answers"

    id: Mapped[uuid.UUID] = mapped_column(UUIDType, primary_key=True, default=uuid.uuid4)
    life_analysis_run_id: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType, ForeignKey("life_analysis_runs.id", ondelete="CASCADE"), nullable=True, index=True
    )
    customer_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType, ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    case_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType, ForeignKey("customer_cases.id", ondelete="CASCADE"), nullable=False, index=True
    )
    birth_profile_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    calculation_run_id: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType, ForeignKey("calculation_runs.id", ondelete="SET NULL"), nullable=True
    )
    astrology_module: Mapped[str] = mapped_column(String(48), default="question_engine", nullable=False)
    rule_version: Mapped[str] = mapped_column(String(32), default="v2.0", nullable=False)
    knowledge_source: Mapped[str | None] = mapped_column(String(255), nullable=True)
    question_text: Mapped[str] = mapped_column(Text, nullable=False)
    question_category: Mapped[str] = mapped_column(String(64), nullable=False)
    language: Mapped[str] = mapped_column(String(32), default="hinglish", nullable=False)
    reported_facts: Mapped[list[Any]] = mapped_column(JSONBType, default=list, nullable=False)
    calculated_data: Mapped[dict[str, Any]] = mapped_column(JSONBType, default=dict, nullable=False)
    individual_results: Mapped[list[dict[str, Any]]] = mapped_column(JSONBType, default=list, nullable=False)
    matched_rules: Mapped[list[dict[str, Any]]] = mapped_column(JSONBType, default=list, nullable=False)
    combined_interpretation: Mapped[str] = mapped_column(Text, nullable=False)
    timing_windows: Mapped[list[dict[str, Any]]] = mapped_column(JSONBType, default=list, nullable=False)
    practical_action_plan: Mapped[list[str]] = mapped_column(JSONBType, default=list, nullable=False)
    eligible_remedies: Mapped[list[dict[str, Any]]] = mapped_column(JSONBType, default=list, nullable=False)
    sources: Mapped[list[str]] = mapped_column(JSONBType, default=list, nullable=False)
    limitations: Mapped[list[str]] = mapped_column(JSONBType, default=list, nullable=False)
    consultation_explanation: Mapped[str] = mapped_column(Text, nullable=False)
    review_status: Mapped[ReviewStatus] = _review_status_col(default=ReviewStatus.DRAFT)
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class AnalysisSource(Base):
    """Tracked classical and rule-engine provenance citations per life analysis run."""

    __tablename__ = "analysis_sources"

    id: Mapped[uuid.UUID] = mapped_column(UUIDType, primary_key=True, default=uuid.uuid4)
    life_analysis_run_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType, ForeignKey("life_analysis_runs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    customer_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType, ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    case_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType, ForeignKey("customer_cases.id", ondelete="CASCADE"), nullable=False, index=True
    )
    birth_profile_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    calculation_run_id: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType, ForeignKey("calculation_runs.id", ondelete="SET NULL"), nullable=True
    )
    astrology_module: Mapped[str] = mapped_column(String(48), nullable=False)
    rule_version: Mapped[str] = mapped_column(String(32), default="v2.0", nullable=False)
    knowledge_source: Mapped[str] = mapped_column(String(255), nullable=False)
    citation_detail: Mapped[str | None] = mapped_column(String(255), nullable=True)
    source_type: Mapped[str] = mapped_column(String(48), default="classical_reference", nullable=False)
    review_status: Mapped[ReviewStatus] = _review_status_col(default=ReviewStatus.DRAFT)
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
