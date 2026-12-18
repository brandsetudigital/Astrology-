"""Alembic migration environment importing all Phase 1 SQLAlchemy models."""

from logging.config import fileConfig
import os

from alembic import context
from sqlalchemy import engine_from_config, pool

from app.core.config import settings
from app.core.database import Base

# Import all ORM models so Base.metadata registers every table
from app.modules.auth.models import LoginHistory, RefreshToken  # noqa: F401
from app.modules.birth_profiles.models import CustomerBirthProfile  # noqa: F401
from app.modules.calls.models import CallLog  # noqa: F401
from app.modules.case_assignments.models import CaseAssignment  # noqa: F401
from app.modules.case_management.models import (  # noqa: F401
    CaseStatusHistory,
    CustomerCase,
)
from app.modules.customer_problems.models import CustomerProblem  # noqa: F401
from app.modules.customers.models import (  # noqa: F401
    Customer,
    CustomerConsent,
    CustomerDocument,
    CustomerProfileCorrection,
)
from app.modules.follow_ups.models import FollowUp  # noqa: F401
from app.modules.users.models import AuditLog, User  # noqa: F401
from app.integrations.astrology.models import (  # noqa: F401
    ApiUsageLog,
    AstrologyApiResponseLog,
    AstrologyCalculationCache,
    AstrologyProviderRecord,
    ProviderCapabilityRecord,
)
from app.engines.knowledge_engine.models import (  # noqa: F401
    AstrologyRule,
    KnowledgeChunk,
    KnowledgeDocument,
    KnowledgeEmbedding,
    KnowledgeSource,
)
from app.engines.combined_analysis.models import (  # noqa: F401
    AstrologerAIMessage,
    CombinedAnalysis,
)
from app.modules.remedies.models import (  # noqa: F401
    CustomerRemedy,
    Remedy,
    RemedyExecutionHistory,
    RemedyRule,
)
from app.modules.consultation.models import (  # noqa: F401
    AstrologerReview,
    ConsultationNote,
    ConsultationScript,
)
from app.modules.reports.models import CustomerReport, ReportVersion  # noqa: F401
from app.modules.life_analysis.models import (  # noqa: F401
    AnalysisSource,
    CustomerProblemAnalysis,
    CustomerQuestionAnswer,
    FuturePeriodAnalysis,
    LifeAnalysisRun,
    LifeAreaAnalysis,
    PastPeriodAnalysis,
    PresentPeriodAnalysis,
    SuccessGuidance,
    TraditionalTimingWindow,
)
from app.workers.models import BackgroundJob  # noqa: F401
from app.modules.ebooks.models import (  # noqa: F401
    EbookBook,
    EbookPackage,
    EbookTemplate,
    MonthlyChapter,
)
from app.modules.commerce.models import (  # noqa: F401
    AppSetting,
    DeliveryLog,
    DownloadLog,
    Invoice,
    Order,
    PaymentRecord,
    SignedDownloadToken,
)
from app.modules.vedic.models import (  # noqa: F401
    AstrologySystemCatalog,
    CalculationConfig,
    CalculationRun,
    CompatibilityReport,
    DashaPeriod,
    DivisionalChart,
    HousePosition,
    IndividualAstrologyResult,
    KundliChart,
    NumerologyReport,
    PanchangRecord,
    PlanetPosition,
    TransitRecord,
)

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def get_sync_url() -> str:
    """Resolve synchronous database URL from environment or application settings."""
    return os.environ.get("DATABASE_URL_SYNC") or settings.DATABASE_URL_SYNC


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode."""
    url = get_sync_url()
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode."""
    configuration = config.get_section(config.config_ini_section, {})
    configuration["sqlalchemy.url"] = get_sync_url()

    connectable = engine_from_config(
        configuration,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
