"""Phase 4 integration & security tests: upload validation, ingestion, pgvector profile, isolation."""

from __future__ import annotations

import io
import time
import uuid

import jwt
from docx import Document as DocxDocument
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.db.repository import StudyNestRepository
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


def _build_docx_bytes(text: str) -> bytes:
    doc = DocxDocument()
    doc.add_paragraph(text)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def test_full_upload_ingestion_dedupe_delete_and_cross_tenant_denial() -> None:
    repo = StudyNestRepository()
    app = create_app(
        Settings(
            app_env="test",
            supabase_url="https://example.supabase.co",
            storage_max_file_bytes=1024 * 1024,
            default_embedding_profile="e002_test",
        ),
        jwt_hs256_secret=TEST_SECRET,
        repository=repo,
    )
    client = TestClient(app)

    user_a = uuid.uuid4()
    user_b = uuid.uuid4()
    headers_a = _auth_headers(user_a)
    headers_b = _auth_headers(user_b)

    ws_a = client.get("/api/v1/me", headers=headers_a).json()["workspace"]["id"]
    ws_b = client.get("/api/v1/me", headers=headers_b).json()["workspace"]["id"]

    # 1. Reject unsupported extension and oversized upload
    bad_ext = client.post(
        f"/api/v1/workspaces/{ws_a}/uploads",
        headers=headers_a,
        json={"filename": "payload.exe", "file_bytes": 100, "mime_type": "application/octet-stream"},
    )
    assert bad_ext.status_code == 422

    too_big = client.post(
        f"/api/v1/workspaces/{ws_a}/uploads",
        headers=headers_a,
        json={"filename": "huge.txt", "file_bytes": 5 * 1024 * 1024, "mime_type": "text/plain"},
    )
    assert too_big.status_code == 413

    # 2. Spoofed PDF header rejected on completion
    spoof_init = client.post(
        f"/api/v1/workspaces/{ws_a}/uploads",
        headers=headers_a,
        json={"filename": "fake.pdf", "file_bytes": 20, "mime_type": "application/pdf"},
    )
    assert spoof_init.status_code == 201
    spoof_url = spoof_init.json()["signed_upload_url"]
    assert client.put(spoof_url, content=b"not a real pdf file!").status_code == 200
    spoof_complete = client.post(
        f"/api/v1/uploads/{spoof_init.json()['upload_id']}/complete",
        headers=headers_a,
    )
    assert spoof_complete.status_code == 422
    assert spoof_complete.json()["code"] == "MIME_MISMATCH"

    # 3. Valid DOCX upload -> signed PUT -> complete -> ready with chunks & fixed-dim embeddings
    docx_bytes = _build_docx_bytes(
        "Mitochondria generate ATP via oxidative phosphorylation across the inner membrane."
    )
    init = client.post(
        f"/api/v1/workspaces/{ws_a}/uploads",
        headers={**headers_a, "Idempotency-Key": "upload-docx-1"},
        json={
            "filename": "bioenergetics.docx",
            "file_bytes": len(docx_bytes),
            "mime_type": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        },
    )
    assert init.status_code == 201
    upload_id = init.json()["upload_id"]

    # Idempotent retry returns same upload_id
    init_retry = client.post(
        f"/api/v1/workspaces/{ws_a}/uploads",
        headers={**headers_a, "Idempotency-Key": "upload-docx-1"},
        json={
            "filename": "bioenergetics.docx",
            "file_bytes": len(docx_bytes),
            "mime_type": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        },
    )
    assert init_retry.json()["upload_id"] == upload_id

    assert client.put(init.json()["signed_upload_url"], content=docx_bytes).status_code == 200
    completed = client.post(f"/api/v1/uploads/{upload_id}/complete", headers=headers_a)
    assert completed.status_code == 200
    doc_id = completed.json()["document_id"]
    rev_id = completed.json()["revision_id"]
    assert completed.json()["status"] == "ready"
    assert completed.json()["duplicate_of_document_id"] is None

    # Verify chunks and 64-dim embeddings persisted for profile e002_test
    chunks = repo.get_ready_chunks(uuid.UUID(ws_a), uuid.UUID(doc_id))
    assert len(chunks) >= 1
    embeddings = repo.get_chunk_embeddings(uuid.UUID(rev_id), "e002_test")
    assert len(embeddings) == len(chunks)
    assert embeddings[0].dimensions == 64

    # 4. Cross-tenant isolation: User B cannot read doc, source-url, jobs, or delete
    assert client.get(f"/api/v1/documents/{doc_id}", headers=headers_b).status_code == 404
    assert client.get(f"/api/v1/documents/{doc_id}/source-url", headers=headers_b).status_code == 404
    assert client.delete(f"/api/v1/documents/{doc_id}", headers=headers_b).status_code == 404

    # Same file uploaded by User B does NOT reveal User A's duplicate
    init_b = client.post(
        f"/api/v1/workspaces/{ws_b}/uploads",
        headers=headers_b,
        json={
            "filename": "bioenergetics.docx",
            "file_bytes": len(docx_bytes),
            "mime_type": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        },
    )
    assert client.put(init_b.json()["signed_upload_url"], content=docx_bytes).status_code == 200
    comp_b = client.post(f"/api/v1/uploads/{init_b.json()['upload_id']}/complete", headers=headers_b)
    assert comp_b.status_code == 200
    assert comp_b.json()["duplicate_of_document_id"] is None

    # 5. Owner can get signed download URL and delete revokes chunks immediately
    src = client.get(f"/api/v1/documents/{doc_id}/source-url", headers=headers_a)
    assert src.status_code == 200
    assert client.get(src.json()["signed_url"]).status_code == 200

    assert client.delete(f"/api/v1/documents/{doc_id}", headers=headers_a).status_code == 204
    assert client.get(f"/api/v1/documents/{doc_id}", headers=headers_a).status_code == 404
    assert repo.get_ready_chunks(uuid.UUID(ws_a), uuid.UUID(doc_id)) == []
