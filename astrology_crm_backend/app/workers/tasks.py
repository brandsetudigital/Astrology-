"""Celery background tasks for async multi-module execution, ingestion, and report generation."""

import asyncio
import uuid
from datetime import UTC, datetime
from typing import Any

from app.core.database import AsyncSessionLocal
from app.core.enums import JobStatus
from app.workers.celery_app import celery_app
from app.workers.models import BackgroundJob


async def _update_job_status(
    job_id: uuid.UUID,
    status: JobStatus,
    result_payload: dict[str, Any] | None = None,
    error_message: str | None = None,
) -> None:
    async with AsyncSessionLocal() as db:
        job = await db.get(BackgroundJob, job_id)
        if job is not None:
            job.status = status
            if status == JobStatus.RUNNING:
                job.started_at = datetime.now(UTC)
            if status in (JobStatus.COMPLETED, JobStatus.FAILED):
                job.completed_at = datetime.now(UTC)
            job.result_payload = result_payload
            job.error_message = error_message
            await db.commit()


@celery_app.task(name="astrology_crm.run_case_analysis_task")
def run_case_analysis_task(job_id_str: str, case_id_str: str, actor_id_str: str) -> dict[str, Any]:
    """Celery task wrapper to execute multi-astrology calculation and combined analysis asynchronously."""
    async def _exec() -> dict[str, Any]:
        from app.engines.combined_analysis.service import generate_combined_analysis_for_case
        from app.modules.users.models import User

        job_id = uuid.UUID(job_id_str)
        await _update_job_status(job_id, JobStatus.RUNNING)
        try:
            async with AsyncSessionLocal() as db:
                actor = await db.get(User, uuid.UUID(actor_id_str))
                if actor is None:
                    raise ValueError("Actor user not found")
                row, _ = await generate_combined_analysis_for_case(
                    db, case_id=uuid.UUID(case_id_str), actor=actor
                )
                res = {"combined_analysis_id": str(row.id), "version": row.analysis_version}
            await _update_job_status(job_id, JobStatus.COMPLETED, result_payload=res)
            return res
        except Exception as exc:
            await _update_job_status(job_id, JobStatus.FAILED, error_message=str(exc))
            raise

    return asyncio.run(_exec())
