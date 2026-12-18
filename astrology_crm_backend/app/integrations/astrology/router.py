"""Operational API endpoints for provider health, capabilities, usage telemetry, and background jobs."""

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import require_any_staff
from app.core.exceptions import NotFoundError
from app.integrations.astrology.models import ApiUsageLog
from app.integrations.astrology.registry import provider_registry
from app.modules.users.models import User
from app.workers.models import BackgroundJob

router = APIRouter(tags=["Operational & Integrations"])


@router.get("/integrations/providers")
async def list_providers_endpoint(
    current_user: Annotated[User, Depends(require_any_staff)],
) -> dict[str, Any]:
    """List all configured Astrology providers and their live configuration/health status."""
    providers = await provider_registry.list_providers_health()
    return {"providers": providers}


@router.get("/integrations/capabilities")
async def list_capabilities_endpoint(
    current_user: Annotated[User, Depends(require_any_staff)],
) -> dict[str, Any]:
    """Return verified provider capability matrix and 19-module capability registry."""
    return provider_registry.get_capability_matrix()


@router.get("/integrations/usage")
async def get_integration_usage_endpoint(
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> dict[str, Any]:
    """Return aggregated API call counts, cache hit rate, and configured estimated cost."""
    agg_rows = (
        await db.execute(
            select(
                ApiUsageLog.provider_name,
                func.count(ApiUsageLog.id).label("total_calls"),
                func.sum(ApiUsageLog.estimated_cost_usd).label("total_cost_usd"),
            ).group_by(ApiUsageLog.provider_name)
        )
    ).all()

    recent_rows = (
        (
            await db.execute(
                select(ApiUsageLog).order_by(ApiUsageLog.created_at.desc()).limit(limit)
            )
        )
        .scalars()
        .all()
    )

    return {
        "summary_by_provider": [
            {
                "provider": r[0],
                "total_calls": int(r[1] or 0),
                "total_estimated_cost_usd": round(float(r[2] or 0.0), 6),
            }
            for r in agg_rows
        ],
        "recent_logs": [
            {
                "id": str(log.id),
                "provider_name": log.provider_name,
                "feature_key": log.feature_key,
                "endpoint": log.endpoint,
                "cache_hit": log.cache_hit,
                "status_code": log.status_code,
                "latency_ms": log.latency_ms,
                "estimated_cost_usd": log.estimated_cost_usd,
                "error_message": log.error_message,
                "created_at": log.created_at.isoformat(),
            }
            for log in recent_rows
        ],
    }


@router.get("/jobs/{job_id}")
async def get_background_job_endpoint(
    job_id: uuid.UUID,
    current_user: Annotated[User, Depends(require_any_staff)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """Inspect status and result payload of a tracked background job."""
    job = (
        await db.execute(select(BackgroundJob).where(BackgroundJob.id == job_id))
    ).scalar_one_or_none()
    if job is None:
        raise NotFoundError(detail="Background job not found", error_code="JOB_NOT_FOUND")
    return {
        "id": str(job.id),
        "job_type": job.job_type,
        "status": job.status.value,
        "case_id": str(job.case_id) if job.case_id else None,
        "celery_task_id": job.celery_task_id,
        "result_payload": job.result_payload,
        "error_message": job.error_message,
        "created_at": job.created_at.isoformat(),
        "completed_at": job.completed_at.isoformat() if job.completed_at else None,
    }
