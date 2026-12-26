"""Celery application and queue topology for StudyNest workers."""

from __future__ import annotations

from celery import Celery

from app.core.config import get_settings


def create_celery_app() -> Celery:
    """Create configured Celery instance with explicit queue routing."""
    settings = get_settings()
    celery_app = Celery(
        "studynest",
        broker=settings.effective_celery_broker_url,
        backend=settings.effective_celery_result_backend,
        include=["app.tasks.smoke", "app.tasks.ingestion"],
    )
    celery_app.conf.update(
        task_serializer="json",
        result_serializer="json",
        accept_content=["json"],
        timezone="UTC",
        enable_utc=True,
        task_acks_late=True,
        worker_prefetch_multiplier=1,
        task_default_queue="default",
        task_routes={
            "app.tasks.smoke.*": {"queue": "default"},
            "app.tasks.ingestion.*": {"queue": "ingestion"},
        },
        beat_schedule={"remove-objects": {"task": "app.tasks.ingestion.remove_objects", "schedule": 60.0}},
    )
    return celery_app


celery_app = create_celery_app()
