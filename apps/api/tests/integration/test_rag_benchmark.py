"""RAG benchmark suite: PPTX slides, structure-aware headings, multi-turn rewrite, RRF & SSE."""

from __future__ import annotations

import io
import time
import uuid
import zipfile

import jwt
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app
from app.rag.chunker import chunk_pages
from app.rag.parsers import ExtractedPage, extract_document_text
from app.rag.retrieval import rewrite_followup_query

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


def _build_pptx_bytes(slides: list[str]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for idx, text in enumerate(slides, start=1):
            xml = (
                '<?xml version="1.0" encoding="UTF-8"?>'
                '<p:sld xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" '
                'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">'
                f"<p:cSld><p:spTree><p:sp><p:txBody><a:p><a:r><a:t>{text}</a:t></a:r></a:p>"
                "</p:txBody></p:sp></p:spTree></p:cSld></p:sld>"
            )
            zf.writestr(f"ppt/slides/slide{idx}.xml", xml)
    return buf.getvalue()


def test_structure_aware_heading_chunking_and_pptx_slide_extraction() -> None:
    md_page = ExtractedPage(
        page_no=1,
        section_path="Document",
        text=(
            "# Cellular Respiration\n\nGlycolysis breaks glucose into pyruvate.\n\n"
            "## Krebs Cycle\n\nGenerates NADH and FADH2."
        ),
        sha256="abc",
    )
    chunks = chunk_pages([md_page])
    headings = [c.section_path for c in chunks]
    assert "Cellular Respiration" in headings
    assert "Krebs Cycle" in headings

    pptx_bytes = _build_pptx_bytes(
        [
            "Slide One: Enzymes lower activation energy.",
            "Slide Two: Competitive inhibitors bind the active site.",
        ]
    )
    ext = extract_document_text(
        "lecture05.pptx",
        pptx_bytes,
        "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    )
    assert len(ext.pages) == 2
    assert ext.pages[0].section_path == "Slide 1"
    assert ext.pages[1].section_path == "Slide 2"


def test_multiturn_query_rewrite_and_sse_streaming_endpoint() -> None:
    rewritten = rewrite_followup_query(
        "Explain that second step in more detail",
        ["What are the stages of glycolysis and the Krebs cycle?"],
    )
    assert "glycolysis" in rewritten.lower()
    assert "second step" in rewritten.lower()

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
    headers = _auth_headers(uuid.uuid4())
    ws_id = client.get("/api/v1/me", headers=headers).json()["workspace"]["id"]

    pptx_bytes = _build_pptx_bytes(
        ["ATP synthase phosphorylates ADP into ATP using the proton gradient."]
    )
    init = client.post(
        f"/api/v1/workspaces/{ws_id}/uploads",
        headers=headers,
        json={
            "filename": "bio.pptx",
            "file_bytes": len(pptx_bytes),
            "mime_type": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
        },
    )
    assert init.status_code == 201
    assert client.put(init.json()["signed_upload_url"], content=pptx_bytes).status_code == 200
    comp = client.post(f"/api/v1/uploads/{init.json()['upload_id']}/complete", headers=headers)
    assert comp.status_code == 200
    assert comp.json()["status"] == "ready"

    conv_id = client.post(
        f"/api/v1/workspaces/{ws_id}/conversations",
        headers=headers,
        json={"title": "SSE Chat"},
    ).json()["id"]

    stream_res = client.post(
        f"/api/v1/conversations/{conv_id}/messages/stream",
        headers=headers,
        json={"content": "How does ATP synthase work?"},
    )
    assert stream_res.status_code == 200
    assert "text/event-stream" in stream_res.headers["content-type"]
    assert "event: delta" in stream_res.text
    assert "event: done" in stream_res.text

    # Delete conversation works cleanly
    assert client.delete(f"/api/v1/conversations/{conv_id}", headers=headers).status_code == 204
