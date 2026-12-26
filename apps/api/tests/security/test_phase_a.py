"""Phase A production configuration, storage and role regressions."""

import secrets
import time
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import httpx
import jwt
import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.errors import AppError
from app.db.repository import StudyNestRepository
from app.integrations.storage import InMemoryStorageAdapter
from app.integrations.supabase_storage import SupabaseStorage
from app.main import create_app
from app.services.quotas import QuotaService


def test_production_rejects_memory_and_missing_server_storage() -> None:
    for persistence in ("memory", "auto"):
        with pytest.raises(RuntimeError, match="Production requires"):
            create_app(
                Settings(
                    _env_file=None,
                    app_env="production",
                    persistence=persistence,
                    database_url="postgresql://localhost/test",
                    supabase_url="https://fixture.invalid",
                    supabase_jwks_url="https://fixture.invalid/jwks",
                    supabase_service_role_key=None,
                    billing_webhook_secret=secrets.token_urlsafe(),
                )
            )


def test_local_storage_direction_and_expiry() -> None:
    store = InMemoryStorageAdapter()
    url = store.create_signed_upload_url("bucket", "file")
    params = httpx.URL(url).params
    grant = ("bucket", "file", int(params["exp"]), params["sig"])
    assert store.verify_signed_token(*grant, method="PUT")
    assert not store.verify_signed_token(*grant, method="GET")
    assert not InMemoryStorageAdapter().verify_signed_token(*grant, method="PUT")


def test_user_storage_credentials_and_safe_failures() -> None:
    def handle(req: httpx.Request) -> httpx.Response:
        assert req.headers["Authorization"] == "Bearer session"
        assert req.headers["apikey"] == "public"
        assert not req.url.query
        return httpx.Response(500, text="sensitive upstream diagnostic")

    store = SupabaseStorage(
        Settings(
            _env_file=None,
            supabase_url="https://fixture.invalid",
            supabase_publishable_key="public",
            supabase_service_role_key=None,
        ),
        "session",
        transport=httpx.MockTransport(handle),
    )
    with pytest.raises(AppError) as exc:
        store.get_bytes("studynest-private", "private/fixture")
    assert exc.value.status_code == 503 and "diagnostic" not in exc.value.message


def test_admin_write_matrix() -> None:
    repo = StudyNestRepository()
    secret = secrets.token_urlsafe(48)
    client = TestClient(
        create_app(
            Settings(_env_file=None, app_env="test", supabase_url=None), repository=repo, jwt_hs256_secret=secret
        )
    )
    target = uuid4()
    repo.ensure_user_bootstrap(target)
    for role in ("support", "admin", "super_admin"):
        uid = uuid4()
        repo.grant_platform_admin_server_only(uid, role)
        token = jwt.encode(
            {"sub": str(uid), "exp": int(time.time()) + 600, "aud": "authenticated"}, secret, algorithm="HS256"
        )
        h = {"Authorization": "Bearer " + token}
        assert client.get("/api/v1/admin/overview", headers=h).status_code == 200
        result = client.patch(
            "/api/v1/admin/settings", headers=h, json={"reason": "Review controls", "ai_monthly_cost_cap_usd": 20}
        )
        assert result.status_code == (200 if role == "super_admin" else 403)
        status = client.post(
            f"/api/v1/admin/users/{target}/status",
            headers=h,
            json={"account_status": "suspended", "reason": "Support review"},
        )
        assert status.status_code == (403 if role == "support" else 200)


def test_quota_boundary_and_released_retry() -> None:
    wid = uuid4()
    q = QuotaService()
    bucket = q.get_or_create_bucket(wid, "ai_questions_monthly")
    bucket.consumed = 25
    bucket.period_end = datetime.now(UTC) - timedelta(seconds=1)
    assert q.get_or_create_bucket(wid, "ai_questions_monthly").consumed == 0
    for _ in range(2):
        r = q.reserve(workspace_id=wid, operation_id="logical-action", metric="ai_questions_monthly", amount=1)
        assert r.status == "reserved"
        q.release(wid, "logical-action")
