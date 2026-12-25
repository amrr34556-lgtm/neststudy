"""Deterministic unit test for Celery worker smoke task."""

from __future__ import annotations

from app.tasks.celery_app import celery_app
from app.tasks.smoke import echo_ping


def test_celery_smoke_task_eager_execution() -> None:
    celery_app.conf.task_always_eager = True
    try:
        result = echo_ping.delay("smoke-001", 21)
        assert result.get(timeout=5) == {
            "ok": True,
            "correlation_id": "smoke-001",
            "result": 42,
        }
    finally:
        celery_app.conf.task_always_eager = False
