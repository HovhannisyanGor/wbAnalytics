"""Celery application + Beat schedule (daily collection)."""

from __future__ import annotations

from celery import Celery
from celery.schedules import crontab

from app.config import settings

celery_app = Celery(
    "wb_analytics",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
    include=["app.tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    enable_utc=True,
    # Keep concurrency low and rely on staggered dispatch so we never hit WB in
    # bursts (see app.tasks.collect_all_snapshots).
    worker_prefetch_multiplier=1,
)

# Daily collection at 03:00 UTC.
celery_app.conf.beat_schedule = {
    "collect-all-daily": {
        "task": "app.tasks.collect_all_snapshots",
        "schedule": crontab(hour=3, minute=0),
    },
}
