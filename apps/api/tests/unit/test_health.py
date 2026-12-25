"""Unit tests for health probes, structured errors, and request IDs."""

from __future__ import annotations

from fastapi import APIRouter
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.errors import AppError
from app.main import create_app


def test_healthz_returns_ok_and_request_id() -> None:
    app = create_app(Settings(app_env="test", database_url=None, redis_url=None))
    client = TestClient(app)

    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.headers["X-Request-Id"]
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.json() == {
        "status": "ok",
        "service": "studynest-api",
        "environment": "test",
    }


def test_readyz_distinguishes_not_configured_from_unavailable() -> None:
    app = create_app(
        Settings(
            app_env="test",
            database_url=None,
            redis_url=None,
            supabase_url=None,
            supabase_jwks_url=None,
        )
    )
    client = TestClient(app)

    response = client.get("/readyz")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "degraded"
    assert body["checks"]["database"]["status"] == "not_configured"
    assert body["checks"]["redis"]["status"] == "not_configured"
    assert body["checks"]["supabase_auth"]["status"] == "not_configured"


def test_readyz_returns_503_when_dependency_unavailable() -> None:
    app = create_app(
        Settings(
            app_env="test",
            database_url=None,
            redis_url="redis://127.0.0.1:6399/0",
            supabase_url=None,
            supabase_jwks_url=None,
        )
    )
    client = TestClient(app)

    response = client.get("/readyz")
    assert response.status_code == 503
    body = response.json()
    assert body["status"] == "not_ready"
    assert body["checks"]["redis"]["status"] == "unavailable"


def test_structured_error_format_and_sanitization() -> None:
    app = create_app(Settings(app_env="test", database_url=None, redis_url=None))
    router = APIRouter()

    @router.get("/boom-domain")
    async def boom_domain() -> None:
        raise AppError(status_code=403, code="FORBIDDEN", message="Access denied.")

    @router.get("/boom-unhandled")
    async def boom_unhandled() -> None:
        raise RuntimeError("secret-db-password-must-never-leak")

    app.include_router(router)
    client = TestClient(app, raise_server_exceptions=False)

    res_domain = client.get("/boom-domain", headers={"X-Request-Id": "req-123"})
    assert res_domain.status_code == 403
    assert res_domain.json() == {
        "code": "FORBIDDEN",
        "message": "Access denied.",
        "request_id": "req-123",
    }

    res_unhandled = client.get("/boom-unhandled", headers={"X-Request-Id": "req-456"})
    assert res_unhandled.status_code == 500
    body = res_unhandled.json()
    assert body["code"] == "INTERNAL_SERVER_ERROR"
    assert body["request_id"] == "req-456"
    assert "secret-db-password" not in body["message"]


def test_api_v1_info() -> None:
    app = create_app(Settings(app_env="test", database_url=None, redis_url=None))
    client = TestClient(app)

    response = client.get("/api/v1/info")
    assert response.status_code == 200
    assert response.json() == {
        "api_version": "v1",
        "service": "studynest-api",
        "status": "ok",
    }
