"""Phase 2 security & auth tests: JWT validation, tenant isolation, admin guard, rate limit."""

from __future__ import annotations

import time
import uuid

import jwt
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.db.repository import StudyNestRepository
from app.main import create_app

TEST_SECRET = "test-only-hs256-signing-secret-32-bytes-minimum"
TEST_ISSUER = "https://example.supabase.co/auth/v1"


def _make_token(
    user_id: uuid.UUID,
    *,
    secret: str = TEST_SECRET,
    exp_offset: int = 3600,
    aud: str = "authenticated",
) -> str:
    now = int(time.time())
    return jwt.encode(
        {
            "sub": str(user_id),
            "aud": aud,
            "iss": TEST_ISSUER,
            "iat": now,
            "exp": now + exp_offset,
            "role": "authenticated",
            "email": f"{user_id}@example.com",
        },
        secret,
        algorithm="HS256",
    )


def _make_client() -> tuple[TestClient, StudyNestRepository]:
    repo = StudyNestRepository()
    app = create_app(
        Settings(app_env="test", supabase_url="https://example.supabase.co"),
        jwt_hs256_secret=TEST_SECRET,
        repository=repo,
    )
    return TestClient(app), repo


def test_rejects_missing_malformed_wrong_secret_and_expired_jwt() -> None:
    client, _ = _make_client()
    uid = uuid.uuid4()

    assert client.get("/api/v1/me").status_code == 401
    assert client.get("/api/v1/me", headers={"Authorization": "Bearer not-a-jwt"}).status_code == 401

    wrong_sig = _make_token(uid, secret="another-wrong-secret-32-bytes-long")
    assert client.get("/api/v1/me", headers={"Authorization": f"Bearer {wrong_sig}"}).status_code == 401

    expired = _make_token(uid, exp_offset=-10)
    res = client.get("/api/v1/me", headers={"Authorization": f"Bearer {expired}"})
    assert res.status_code == 401
    assert res.json()["code"] == "TOKEN_EXPIRED"


def test_idempotent_onboarding_and_profile_update_blocks_status_escalation() -> None:
    client, _ = _make_client()
    uid = uuid.uuid4()
    headers = {"Authorization": f"Bearer {_make_token(uid)}"}

    first = client.post(
        "/api/v1/onboarding",
        headers=headers,
        json={
            "display_name": "Ayesha",
            "timezone": "Asia/Karachi",
            "learning_level": "university",
            "response_style": "socratic",
        },
    )
    assert first.status_code == 200
    ws_id_1 = first.json()["workspace"]["id"]
    assert first.json()["profile"]["onboarded_at"] is not None

    second = client.post(
        "/api/v1/onboarding",
        headers=headers,
        json={"display_name": "Ayesha Khan"},
    )
    assert second.status_code == 200
    assert second.json()["workspace"]["id"] == ws_id_1

    # Attempt to inject account_status or role via PUT /me must fail validation (extra="forbid")
    escalation = client.put(
        "/api/v1/me",
        headers=headers,
        json={"display_name": "Ayesha", "account_status": "active", "role": "super_admin"},
    )
    assert escalation.status_code == 422


def test_suspended_account_and_admin_guard() -> None:
    client, repo = _make_client()
    student_id = uuid.uuid4()
    admin_id = uuid.uuid4()

    student_headers = {"Authorization": f"Bearer {_make_token(student_id)}"}
    admin_headers = {"Authorization": f"Bearer {_make_token(admin_id)}"}

    assert client.get("/api/v1/admin/ping", headers=student_headers).status_code == 403

    repo.grant_platform_admin_server_only(admin_id, role="super_admin")
    ok_admin = client.get("/api/v1/admin/ping", headers=admin_headers)
    assert ok_admin.status_code == 200
    assert ok_admin.json()["admin_role"] == "super_admin"

    repo.set_account_status_server_only(student_id, "suspended")
    suspended = client.get("/api/v1/me", headers=student_headers)
    assert suspended.status_code == 403
    assert suspended.json()["code"] == "ACCOUNT_SUSPENDED"


def test_password_reset_no_enumeration_and_rate_limit() -> None:
    client, _ = _make_client()
    for _ in range(5):
        res = client.post(
            "/api/v1/auth/password-reset-request",
            json={"email": "student@example.com"},
        )
        assert res.status_code == 200
        assert "If an account matches" in res.json()["message"]

    throttled = client.post(
        "/api/v1/auth/password-reset-request",
        json={"email": "student@example.com"},
    )
    assert throttled.status_code == 429
    assert throttled.json()["code"] == "RATE_LIMITED"
