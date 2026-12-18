"""Celery application and background task runner with eager DB-tracked fallback."""

from celery import Celery

from app.core.config import settings

celery_app = Celery(
    "astrology_crm_workers",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
)
celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    enable_utc=True,
)
