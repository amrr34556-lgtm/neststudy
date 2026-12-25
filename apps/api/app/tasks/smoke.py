"""Deterministic smoke task for verifying worker execution."""

from __future__ import annotations

from app.tasks.celery_app import celery_app


@celery_app.task(name="app.tasks.smoke.echo_ping")
def echo_ping(correlation_id: str, value: int) -> dict[str, object]:
    """Deterministic task used in Phase 0 smoke tests."""
    return {
        "ok": True,
        "correlation_id": correlation_id,
        "result": value * 2,
    }
