"""Phase 3 integration tests: subjects CRUD, pagination, dashboard counts, and cross-tenant isolation."""

from __future__ import annotations

import time
import uuid

import jwt
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app

TEST_SECRET = "test-only-hs256-signing-secret-32-bytes-minimum"
TEST_ISSUER = "https://example.supabase.co/auth/v1"


def _auth_headers(user_id: uuid.UUID) -> dict[str, str]:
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


def test_subjects_crud_pagination_dashboard_and_tenant_isolation() -> None:
    app = create_app(
        Settings(app_env="test", supabase_url="https://example.supabase.co"),
        jwt_hs256_secret=TEST_SECRET,
    )
    client = TestClient(app)

    user_a = uuid.uuid4()
    user_b = uuid.uuid4()
    headers_a = _auth_headers(user_a)
    headers_b = _auth_headers(user_b)

    ws_a = client.get("/api/v1/me", headers=headers_a).json()["workspace"]["id"]
    ws_b = client.get("/api/v1/me", headers=headers_b).json()["workspace"]["id"]
    assert ws_a != ws_b

    # Empty dashboard starts at honest zeros
    dash_empty = client.get(f"/api/v1/workspaces/{ws_a}/dashboard", headers=headers_a)
    assert dash_empty.status_code == 200
    assert dash_empty.json()["subject_count"] == 0

    # Create two subjects
    s1 = client.post(
        f"/api/v1/workspaces/{ws_a}/subjects",
        headers=headers_a,
        json={"name": "Organic Chemistry", "description": "Reactions & mechanisms"},
    )
    assert s1.status_code == 201
    s1_id = s1.json()["id"]

    s2 = client.post(
        f"/api/v1/workspaces/{ws_a}/subjects",
        headers=headers_a,
        json={"name": "Linear Algebra", "color_key": "violet", "icon_key": "calculator"},
    )
    assert s2.status_code == 201

    # Duplicate active name rejected
    dup = client.post(
        f"/api/v1/workspaces/{ws_a}/subjects",
        headers=headers_a,
        json={"name": "  organic chemistry  "},
    )
    assert dup.status_code == 409

    # Search and pagination
    filtered = client.get(
        f"/api/v1/workspaces/{ws_a}/subjects?search=algebra&limit=1&offset=0",
        headers=headers_a,
    )
    assert filtered.status_code == 200
    assert filtered.json()["total"] == 1
    assert filtered.json()["items"][0]["name"] == "Linear Algebra"

    # Cross-tenant isolation: User B cannot read or mutate User A's workspace/subjects
    assert client.get(f"/api/v1/workspaces/{ws_a}/subjects", headers=headers_b).status_code == 404
    assert (
        client.get(f"/api/v1/workspaces/{ws_a}/subjects/{s1_id}", headers=headers_b).status_code
        == 404
    )
    assert (
        client.patch(
            f"/api/v1/workspaces/{ws_a}/subjects/{s1_id}",
            headers=headers_b,
            json={"name": "Hijacked"},
        ).status_code
        == 404
    )
    assert client.get(f"/api/v1/workspaces/{ws_a}/dashboard", headers=headers_b).status_code == 404

    # Rename & archive & delete
    patched = client.patch(
        f"/api/v1/workspaces/{ws_a}/subjects/{s1_id}",
        headers=headers_a,
        json={"name": "Advanced Organic Chemistry", "archived": True},
    )
    assert patched.status_code == 200
    assert patched.json()["archived_at"] is not None

    # Active dashboard count reflects 1 unarchived subject
    dash_after = client.get(f"/api/v1/workspaces/{ws_a}/dashboard", headers=headers_a)
    assert dash_after.json()["subject_count"] == 1

    deleted = client.delete(f"/api/v1/workspaces/{ws_a}/subjects/{s1_id}", headers=headers_a)
    assert deleted.status_code == 204
    assert (
        client.get(f"/api/v1/workspaces/{ws_a}/subjects/{s1_id}", headers=headers_a).status_code
        == 404
    )
