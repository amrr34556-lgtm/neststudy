"""Dependency health and readiness checks."""

from __future__ import annotations

import asyncio
from typing import Literal

import psycopg
import redis
from pydantic import BaseModel

from app.core.config import Settings

DependencyStatus = Literal["ok", "not_configured", "unavailable"]


class DependencyCheck(BaseModel):
    status: DependencyStatus
    detail: str | None = None


class HealthResponse(BaseModel):
    status: Literal["ok"]
    service: str
    environment: str


class ReadinessResponse(BaseModel):
    status: Literal["ready", "degraded", "not_ready"]
    service: str
    environment: str
    checks: dict[str, DependencyCheck]


def _check_postgres_sync(database_url: str, timeout_seconds: float = 8.0) -> DependencyCheck:
    try:
        with (
            psycopg.connect(database_url, connect_timeout=int(timeout_seconds)) as conn,
            conn.cursor() as cur,
        ):
            cur.execute("""select exists(select 1 from storage.buckets
                where id='studynest-private' and public=false)
                and to_regclass('app_private.workspace_state') is not null
                and to_regclass('app_private.object_removals') is not null
                and to_regprocedure('app_private.removal_pending(text)') is not null""")
            result = cur.fetchone()
            if not result or not result[0]:
                return DependencyCheck(status="unavailable", detail="Schema or private bucket unavailable.")
        return DependencyCheck(status="ok")
    except Exception:
        return DependencyCheck(
            status="unavailable",
            detail="Database connection failed.",
        )


def _check_redis_sync(redis_url: str, timeout_seconds: float = 2.0) -> DependencyCheck:
    try:
        client = redis.Redis.from_url(
            redis_url,
            socket_connect_timeout=timeout_seconds,
            socket_timeout=timeout_seconds,
        )
        try:
            if client.ping():
                return DependencyCheck(status="ok")
            return DependencyCheck(status="unavailable", detail="Redis ping failed.")
        finally:
            client.close()
    except Exception:
        return DependencyCheck(
            status="unavailable",
            detail="Redis connection failed.",
        )


async def evaluate_readiness(settings: Settings) -> ReadinessResponse:
    """Check configured dependencies, distinguishing not_configured from unavailable."""
    checks: dict[str, DependencyCheck] = {}

    if not settings.database_url:
        checks["database"] = DependencyCheck(
            status="not_configured",
            detail="DATABASE_URL is not configured.",
        )
    else:
        checks["database"] = await asyncio.to_thread(_check_postgres_sync, settings.database_url)

    if not settings.redis_url:
        checks["redis"] = DependencyCheck(
            status="not_configured",
            detail="REDIS_URL is not configured.",
        )
    else:
        checks["redis"] = await asyncio.to_thread(_check_redis_sync, settings.redis_url)

    checks["supabase_auth"] = (
        DependencyCheck(status="ok")
        if settings.supabase_url and settings.supabase_jwks_url
        else DependencyCheck(
            status="not_configured",
            detail="SUPABASE_URL or SUPABASE_JWKS_URL is not configured.",
        )
    )

    any_unavailable = any(c.status == "unavailable" for c in checks.values())
    all_ok = all(c.status == "ok" for c in checks.values())

    overall: Literal["ready", "degraded", "not_ready"]
    if any_unavailable:
        overall = "not_ready"
    elif all_ok:
        overall = "ready"
    else:
        overall = "degraded"

    return ReadinessResponse(
        status=overall,
        service="studynest-api",
        environment=settings.app_env,
        checks=checks,
    )
