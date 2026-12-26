"""Run only with an explicitly disposable local Supabase-compatible fixture."""

import json
import os
import time
import uuid
from urllib.parse import urlsplit

import httpx
import jwt
import psycopg
import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.integrations.supabase_storage import SupabaseStorage
from app.main import create_app

DSN = os.getenv("STUDYNEST_TEST_DATABASE")
SECRET = "isolated-test-jwt-key-at-least-thirty-two"
BASE = "https://fixture.invalid"


def headers(uid: uuid.UUID) -> dict[str, str]:
    token = jwt.encode(
        {"sub": str(uid), "exp": int(time.time()) + 300, "iss": BASE + "/auth/v1", "aud": "authenticated"},
        SECRET,
        algorithm="HS256",
    )
    return {"Authorization": "Bearer " + token}


def test_restart_and_isolation(monkeypatch: pytest.MonkeyPatch) -> None:
    if not DSN:
        pytest.skip("Requires disposable local PostgreSQL with migrations and auth.users fixture")
    assert urlsplit(DSN).hostname in ("127.0.0.1", "localhost")
    settings = Settings(
        _env_file=None,
        app_env="test",
        database_url=DSN,
        persistence="postgres",
        supabase_url=BASE,
        supabase_service_role_key="fixture",
        gemini_api_key=None,
        ai_primary_provider="mock",
        ai_fallback_provider="none",
        default_embedding_profile="e002_gemini",
        billing_webhook_secret="sandbox-fixture",
    )
    student, other, staff = [uuid.uuid4() for _ in range(3)]
    with psycopg.connect(DSN) as db:
        for user in (student, other, staff):
            db.execute("insert into auth.users(id) values (%s)", (user,))
        db.execute("insert into public.platform_admins(user_id,role) values (%s,'super_admin')", (staff,))
    objects: dict[str, bytes] = {}

    def send(req: httpx.Request) -> httpx.Response:
        assert req.url.host == "fixture.invalid"
        path = req.url.path.split("/object/")[1]
        if req.method == "DELETE":
            for key in json.loads(req.content)["prefixes"]:
                objects.pop(path + "/" + key, None)
            return httpx.Response(200, json=[])
        if path.startswith("sign/"):
            return httpx.Response(200, json={"signedURL": "/object/" + path + "?token=fixture"})
        if req.method == "POST":
            assert req.headers["content-type"] == "text/plain"
            objects[path] = req.content
            return httpx.Response(200, json={})
        return httpx.Response(200, content=objects[path.removeprefix("authenticated/")])

    original = SupabaseStorage.__init__

    def init(self: SupabaseStorage, config: Settings, token: str | None = None) -> None:
        original(self, config, token, transport=httpx.MockTransport(send))

    monkeypatch.setattr(SupabaseStorage, "__init__", init)

    def restart() -> TestClient:
        return TestClient(create_app(settings, jwt_hs256_secret=SECRET))

    h = headers(student)
    client = restart()
    me = client.get("/api/v1/me", headers=h)
    assert me.status_code == 200, me.text
    wid = me.json()["workspace"]["id"]
    base = "/api/v1/workspaces/" + wid
    subject = client.post(base + "/subjects", headers=h, json={"name": "Biology"})
    assert subject.status_code == 201, subject.text
    sid = subject.json()["id"]
    raw = b"Chlorophyll absorbs light for photosynthesis in green plant leaves."
    session = client.post(
        base + "/uploads",
        headers=h,
        json={"filename": "leaf.txt", "mime_type": "text/plain", "file_bytes": len(raw), "subject_id": sid},
    )
    assert session.status_code == 201, session.text
    url = session.json()["signed_upload_url"]
    key = session.json()["storage_key"]
    with psycopg.connect(DSN) as db:
        db.execute("set local role authenticated")
        db.execute("select set_config('request.jwt.claim.sub',%s,true)", (str(student),))
        assert db.execute("select app_private.permitted_object(%s,true)", (key,)).fetchone() == (True,)
        db.execute("select set_config('request.jwt.claim.sub',%s,true)", (str(other),))
        assert db.execute("select app_private.permitted_object(%s,true)", (key,)).fetchone() == (False,)
    assert restart().put(url, headers=headers(other), content=raw).status_code == 404
    assert restart().put(url, headers=h, content=raw).status_code == 200
    result = restart().post("/api/v1/uploads/" + session.json()["upload_id"] + "/complete", headers=h)
    assert result.status_code == 200 and result.json()["status"] == "ready", result.text
    document = "/api/v1/documents/" + result.json()["document_id"]
    from app.tasks import ingestion

    monkeypatch.setattr(ingestion, "get_settings", lambda: settings)
    # Re-delivery to a fresh worker resolves the committed job and does not publish twice.
    replay = ingestion.process_document_job.run(workspace_id=wid, job_id=result.json()["job_id"])
    assert replay["ok"] is True
    with psycopg.connect(DSN) as db:
        db.execute("set local role authenticated")
        db.execute("select set_config('request.jwt.claim.sub',%s,true)", (str(student),))
        assert db.execute("select app_private.permitted_object(%s,true)", (key,)).fetchone() == (False,)
        assert db.execute("select app_private.permitted_object(%s,false)", (key,)).fetchone() == (True,)
    assert restart().get(document + "/text", headers=h).json()["chunks"][0]["text_content"] == raw.decode()
    assert restart().get(document + "/source-url", headers=h).json()["signed_url"].startswith(BASE)
    assert restart().get(document, headers=headers(other)).status_code == 404
    assert restart().put(url, headers=h, content=raw).status_code == 409
    assert restart().get("/api/v1/admin/users", headers=h).status_code == 403
    from app.db.runtime import transaction

    with pytest.raises(RuntimeError, match="rollback probe"), transaction(settings, user=student) as state:
        state.repository.delete_document(uuid.UUID(wid), uuid.UUID(result.json()["document_id"]))
        state.repository.save(state)
        raise RuntimeError("rollback probe")
    assert restart().get(document, headers=h).status_code == 200
    assert restart().delete(base + "/subjects/" + sid, headers=h).status_code == 204
    assert restart().get(document, headers=h).json()["subject_id"] is None
    assert (
        restart().post(base + "/artifacts", headers=h, json={"title": "Notes", "content_markdown": "Study"}).status_code
        == 201
    )
    assert restart().get(base + "/artifacts", headers=h).json()[0]["title"] == "Notes"
    chat = restart().post(base + "/conversations", headers=h, json={"title": "Plant", "scope_type": "workspace"})
    messages = "/api/v1/conversations/" + chat.json()["id"] + "/messages"
    sent = restart().post(messages, headers=h, json={"content": "What is chlorophyll?"})
    assert sent.status_code == 201, sent.text
    assert len(restart().get(messages, headers=h).json()) == 2
    task = restart().post(base + "/tasks", headers=h, json={"title": "Learn", "priority": "high"})
    assert task.status_code == 201
    assert restart().get(base + "/tasks", headers=h).json()[0]["title"] == "Learn"
    source = result.json()["document_id"]
    deck = restart().post(
        base + "/decks/generate", headers=h, json={"title": "Deck", "document_ids": [source], "card_count": 2}
    )
    assert deck.status_code == 201, deck.text
    card = restart().get("/api/v1/decks/" + deck.json()["id"] + "/due", headers=h).json()[0]["id"]
    for _ in range(2):
        review = restart().post(
            "/api/v1/cards/" + card + "/review", headers=h, json={"rating": "good", "idempotency_key": "same-review"}
        )
        assert review.json()["review_count"] == 1
    quiz = restart().post(base + "/quizzes/generate", headers=h, json={"title": "Quiz", "document_ids": [source]})
    attempt = restart().post("/api/v1/quizzes/" + quiz.json()["id"] + "/attempts", headers=h).json()
    question = attempt["questions"][0]
    attempt_url = "/api/v1/attempts/" + attempt["id"]
    assert (
        restart()
        .put(attempt_url + "/answers/" + question["id"], headers=h, json={"option_id": question["options"][0]["id"]})
        .status_code
        == 200
    )
    assert restart().post(attempt_url + "/submit", headers=h).status_code == 200
    assert restart().get(attempt_url + "/results", headers=h).json()["score_points"] == 1
    payload = json.dumps(
        {
            "event_id": "fixture-" + wid,
            "event_type": "subscription.activated",
            "workspace_id": wid,
            "event_timestamp": int(time.time()),
            "plan_code": "plus",
        }
    ).encode()
    sig = client.app.state.billing_adapter.sign_webhook_payload(payload)
    for duplicate in (False, True):
        response = restart().post(
            "/api/v1/billing/webhooks/sandbox", content=payload, headers={"X-Billing-Signature": sig}
        )
        assert response.json()["deduplicated"] is duplicate, response.text
    assert restart().get(base + "/billing/subscription", headers=h).json()["plan_code"] == "plus"
    assert restart().delete(document, headers=h).status_code == 204
    assert not objects
    assert restart().get(document, headers=h).status_code == 404
    assert (
        restart()
        .post(
            "/api/v1/admin/users/" + str(student) + "/status",
            headers=headers(staff),
            json={"account_status": "suspended", "reason": "Integration fixture"},
        )
        .status_code
        == 200
    )
    assert restart().get("/api/v1/me", headers=h).status_code == 403
    audit = restart().get("/api/v1/admin/audit", headers=headers(staff)).json()
    assert audit[0]["action"] == "user.status_updated"
    with psycopg.connect(DSN) as db:
        assert db.execute("select count(*) from public.document_chunks where workspace_id=%s", (wid,)).fetchone() == (
            0,
        )
        assert db.execute(
            "select count(*) from public.chunk_embeddings_e002_gemini where workspace_id=%s", (wid,)
        ).fetchone() == (0,)
        assert db.execute(
            "select count(*) from app_private.object_removals where object_key=%s", (session.json()["storage_key"],)
        ).fetchone() == (0,)
