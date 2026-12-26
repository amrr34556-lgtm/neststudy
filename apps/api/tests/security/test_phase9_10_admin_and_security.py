"""Phase 9 & 10 security tests: admin RBAC, audit logging, metadata-only docs, quotas, headers."""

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


def _headers(user_id: uuid.UUID) -> dict[str, str]:
    now = int(time.time())
    token = jwt.encode(
        {
            "sub": str(user_id),
            "aud": "authenticated",
            "iss": TEST_ISSUER,
            "iat": now,
            "exp": now + 3600,
            "role": "authenticated",
        },
        TEST_SECRET,
        algorithm="HS256",
    )
    return {"Authorization": f"Bearer {token}"}


def test_admin_rbac_audit_metadata_only_and_security_headers() -> None:
    repo = StudyNestRepository()
    app = create_app(
        Settings(
            app_env="test",
            supabase_url="https://example.supabase.co",
            default_embedding_profile="e002_test",
            ai_primary_provider="mock",
            ai_fallback_provider="none",
        ),
        jwt_hs256_secret=TEST_SECRET,
        repository=repo,
    )
    client = TestClient(app)

    student_id = uuid.uuid4()
    admin_id = uuid.uuid4()
    s_headers = _headers(student_id)
    a_headers = _headers(admin_id)

    # Bootstrap student and upload a private document with secret content
    ws_id = client.get("/api/v1/me", headers=s_headers).json()["workspace"]["id"]
    raw = b"PRIVATE_STUDENT_SECRET_NOTES_999"
    init = client.post(
        f"/api/v1/workspaces/{ws_id}/uploads",
        headers=s_headers,
        json={"filename": "private.txt", "file_bytes": len(raw), "mime_type": "text/plain"},
    )
    assert client.put(init.json()["signed_upload_url"], content=raw).status_code == 200
    assert client.post(f"/api/v1/uploads/{init.json()['upload_id']}/complete", headers=s_headers).status_code == 200

    # Student denied all admin endpoints
    for path in [
        "/api/v1/admin/overview",
        "/api/v1/admin/users",
        "/api/v1/admin/documents",
        "/api/v1/admin/subscriptions",
        "/api/v1/admin/settings",
        "/api/v1/admin/audit",
    ]:
        res = client.get(path, headers=s_headers)
        assert res.status_code == 403

    # Grant admin server-side
    repo.grant_platform_admin_server_only(admin_id, role="super_admin")

    # Security headers present
    ov = client.get("/api/v1/admin/overview", headers=a_headers)
    assert ov.status_code == 200
    assert ov.headers["X-Frame-Options"] == "DENY"
    assert ov.headers["X-Content-Type-Options"] == "nosniff"
    assert ov.headers["Referrer-Policy"] == "strict-origin-when-cross-origin"

    # Admin documents view is strictly metadata-only (NEVER leaks extracted text)
    docs_res = client.get("/api/v1/admin/documents", headers=a_headers)
    assert docs_res.status_code == 200
    assert "PRIVATE_STUDENT_SECRET_NOTES_999" not in docs_res.text

    # Admin suspends student with reason -> audited -> student immediately blocked (403)
    susp = client.post(
        f"/api/v1/admin/users/{student_id}/status",
        headers=a_headers,
        json={"account_status": "suspended", "reason": "Abuse investigation ticket #42"},
    )
    assert susp.status_code == 200
    assert client.get("/api/v1/me", headers=s_headers).status_code == 403

    # Admin settings rejects arbitrary secret keys (extra="forbid")
    bad_settings = client.patch(
        "/api/v1/admin/settings",
        headers=a_headers,
        json={"openai_api_key": "sk-never-allowed", "reason": "Attempt secret write"},
    )
    assert bad_settings.status_code == 422

    # Valid settings update increments config_version and writes audit log
    good_settings = client.patch(
        "/api/v1/admin/settings",
        headers=a_headers,
        json={"ai_monthly_cost_cap_usd": 120.0, "reason": "Approved staging budget increase"},
    )
    assert good_settings.status_code == 200
    assert good_settings.json()["config_version"] == 2

    audit_entries = client.get("/api/v1/admin/audit", headers=a_headers).json()
    actions = [e["action"] for e in audit_entries]
    assert "user.status_updated" in actions
    assert "platform.settings_updated" in actions


def test_quota_cap_enforced_at_25_free_ai_questions() -> None:
    app = create_app(
        Settings(
            app_env="test",
            supabase_url="https://example.supabase.co",
            default_embedding_profile="e002_test",
            ai_primary_provider="mock",
            ai_fallback_provider="none",
        ),
        jwt_hs256_secret=TEST_SECRET,
    )
    client = TestClient(app)
    uid = uuid.uuid4()
    headers = _headers(uid)
    ws_id = client.get("/api/v1/me", headers=headers).json()["workspace"]["id"]
    conv_id = client.post(
        f"/api/v1/workspaces/{ws_id}/conversations",
        headers=headers,
        json={"title": "Quota Test"},
    ).json()["id"]

    # Exhaust Free tier cap of 25 AI questions
    for i in range(25):
        r = client.post(
            f"/api/v1/conversations/{conv_id}/messages",
            headers=headers,
            json={"content": f"Question {i}"},
        )
        assert r.status_code == 201

    # 26th request blocked with 429 QUOTA_EXCEEDED
    blocked = client.post(
        f"/api/v1/conversations/{conv_id}/messages",
        headers=headers,
        json={"content": "Question 26"},
    )
    assert blocked.status_code == 429
    assert blocked.json()["code"] == "QUOTA_EXCEEDED"
