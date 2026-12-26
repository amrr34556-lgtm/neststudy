"""Upload, document library, private signed URL, and ingestion job APIs (/api/v1)."""

from __future__ import annotations

import hashlib
import pathlib
import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Header, Query, Request, Response, status
from pydantic import BaseModel, ConfigDict, Field
from starlette.concurrency import run_in_threadpool

from app.auth.dependencies import (
    AuthenticatedContext,
    assert_workspace_access,
    get_authenticated_context,
    get_repository,
)
from app.core.config import Settings
from app.core.errors import AppError
from app.db.models import DocumentStatus, JobStatus
from app.db.repository import StudyNestRepository
from app.integrations.storage import StorageAdapter
from app.integrations.supabase_storage import SupabaseStorage
from app.rag.embeddings import EmbeddingProvider
from app.rag.parsers import ALLOWED_EXTENSIONS, ALLOWED_MIME_TYPES, DocumentParseError, detect_and_validate_mime
from app.services.ingestion import run_ingestion_job

documents_router = APIRouter(tags=["documents"])


def get_storage(request: Request) -> StorageAdapter:
    storage: StorageAdapter = request.state.services.storage
    return storage


def get_embedder(request: Request) -> EmbeddingProvider:
    embedder: EmbeddingProvider = request.app.state.embedder
    return embedder


class CreateUploadRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    filename: str = Field(min_length=1, max_length=255)
    file_bytes: int = Field(gt=0)
    mime_type: str = Field(min_length=3, max_length=120)
    subject_id: uuid.UUID | None = None


class UploadSessionOut(BaseModel):
    upload_id: uuid.UUID
    document_id: uuid.UUID | None
    storage_bucket: str
    storage_key: str
    signed_upload_url: str
    expires_at: datetime
    status: str


class CompleteUploadResponse(BaseModel):
    document_id: uuid.UUID
    revision_id: uuid.UUID
    job_id: uuid.UUID
    status: DocumentStatus
    duplicate_of_document_id: uuid.UUID | None = None


class DocumentOut(BaseModel):
    id: uuid.UUID
    workspace_id: uuid.UUID
    subject_id: uuid.UUID | None
    title: str
    source_kind: str
    status: DocumentStatus
    active_revision_id: uuid.UUID | None
    page_count: int | None
    file_bytes: int | None
    failed_reason_code: str | None
    created_at: datetime
    updated_at: datetime


class DocumentListResponse(BaseModel):
    items: list[DocumentOut]
    total: int
    limit: int
    offset: int


class UpdateDocumentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(default=None, min_length=1, max_length=255)
    subject_id: uuid.UUID | None = None
    update_subject: bool = False


class SourceUrlResponse(BaseModel):
    document_id: uuid.UUID
    signed_url: str
    expires_in_seconds: int


class JobOut(BaseModel):
    id: uuid.UUID
    document_id: uuid.UUID
    revision_id: uuid.UUID
    status: JobStatus
    stage: str
    progress_percent: int
    attempt_count: int
    error_code: str | None
    error_message_safe: str | None
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None


def _doc_to_out(repo: StudyNestRepository, workspace_id: uuid.UUID, doc_id: uuid.UUID) -> DocumentOut:
    doc = repo.get_document(workspace_id, doc_id)
    if doc is None:
        raise AppError(status_code=404, code="NOT_FOUND", message="Document not found.")
    rev = repo.get_latest_revision(workspace_id, doc.id)
    return DocumentOut(
        id=doc.id,
        workspace_id=doc.workspace_id,
        subject_id=doc.subject_id,
        title=doc.title,
        source_kind=doc.source_kind,
        status=doc.status,
        active_revision_id=doc.active_revision_id,
        page_count=rev.page_count if rev else None,
        file_bytes=rev.file_bytes if rev else None,
        failed_reason_code=rev.failed_reason_code if rev else None,
        created_at=doc.created_at,
        updated_at=doc.updated_at,
    )


@documents_router.post(
    "/workspaces/{workspace_id}/uploads",
    response_model=UploadSessionOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_upload_session(
    workspace_id: uuid.UUID,
    body: CreateUploadRequest,
    request: Request,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    ctx: AuthenticatedContext = Depends(get_authenticated_context),
    repo: StudyNestRepository = Depends(get_repository),
    storage: StorageAdapter = Depends(get_storage),
) -> UploadSessionOut:
    assert_workspace_access(repo, workspace_id, ctx.claims.user_id)
    settings: Settings = request.app.state.settings

    ext = pathlib.Path(body.filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS or body.mime_type not in ALLOWED_MIME_TYPES:
        raise AppError(
            status_code=422,
            code="UNSUPPORTED_FORMAT",
            message="Unsupported file type. Allowed formats: PDF (text), DOCX, PPTX, TXT, Markdown.",
        )

    if body.file_bytes > settings.storage_max_file_bytes:
        raise AppError(
            status_code=413,
            code="FILE_TOO_LARGE",
            message=f"File exceeds maximum allowed size of {settings.storage_max_file_bytes} bytes.",
        )

    req_key = idempotency_key.strip() if idempotency_key and idempotency_key.strip() else str(uuid.uuid4())
    session = repo.create_upload_session(
        workspace_id=workspace_id,
        user_id=ctx.claims.user_id,
        subject_id=body.subject_id,
        original_filename=body.filename,
        expected_bytes=body.file_bytes,
        declared_mime=body.mime_type,
        storage_bucket=settings.storage_bucket,
        request_key=req_key,
    )
    signed_url = (
        f"/api/v1/uploads/{session.id}/content"
        if isinstance(storage, SupabaseStorage)
        else storage.create_signed_upload_url(session.storage_bucket, session.storage_key)
    )

    return UploadSessionOut(
        upload_id=session.id,
        document_id=session.document_id,
        storage_bucket=session.storage_bucket,
        storage_key=session.storage_key,
        signed_upload_url=signed_url,
        expires_at=session.expires_at,
        status=session.status,
    )


async def read_limited(request: Request, limit: int) -> bytes:
    buffer = bytearray()
    async for chunk in request.stream():
        if len(buffer) + len(chunk) > limit:
            raise AppError(status_code=413, code="FILE_TOO_LARGE", message="Upload exceeds its limit.")
        buffer.extend(chunk)
    return bytes(buffer)


@documents_router.put("/uploads/{upload_id}/content")
async def upload_content(
    upload_id: uuid.UUID,
    request: Request,
    ctx: AuthenticatedContext = Depends(get_authenticated_context),
    repo: StudyNestRepository = Depends(get_repository),
    storage: StorageAdapter = Depends(get_storage),
) -> dict[str, object]:
    session = repo.get_upload_session(upload_id, ctx.personal_workspace.id)
    if session is None or session.created_by != ctx.claims.user_id:
        raise AppError(status_code=404, code="NOT_FOUND", message="Upload unavailable.")
    if session.status != "pending" or session.expires_at <= datetime.now(UTC):
        raise AppError(status_code=409, code="UPLOAD_CLOSED", message="Upload session closed.")
    data = await read_limited(request, min(session.expected_bytes, request.app.state.settings.storage_max_file_bytes))
    if len(data) != session.expected_bytes:
        raise AppError(status_code=422, code="SIZE_MISMATCH", message="File size changed.")
    try:
        mime = detect_and_validate_mime(session.original_filename, data, session.declared_mime)
    except DocumentParseError as exc:
        raise AppError(status_code=422, code=exc.code, message=exc.message) from exc
    meta = await run_in_threadpool(storage.put_bytes, session.storage_bucket, session.storage_key, data, mime=mime)
    return {"ok": True, "size_bytes": meta.size_bytes}


@documents_router.put("/storage/upload", status_code=status.HTTP_200_OK)
async def upload_signed_object(
    request: Request,
    bucket: str = Query(...),
    key: str = Query(...),
    exp: int = Query(...),
    sig: str = Query(...),
    storage: StorageAdapter = Depends(get_storage),
) -> dict[str, object]:
    """Signed short-lived direct upload handler for local/dev storage adapter."""
    if not storage.verify_signed_token(bucket, key, exp, sig, method="PUT"):
        raise AppError(status_code=403, code="INVALID_SIGNED_URL", message="Upload grant is invalid or expired.")
    raw = await read_limited(request, request.app.state.settings.storage_max_file_bytes)
    settings: Settings = request.app.state.settings
    if len(raw) > settings.storage_max_file_bytes:
        raise AppError(status_code=413, code="FILE_TOO_LARGE", message="Uploaded file exceeds limit.")
    meta = storage.put_bytes(bucket, key, raw)
    return {"ok": True, "size_bytes": meta.size_bytes}


@documents_router.get("/storage/download")
async def download_signed_object(
    bucket: str = Query(...),
    key: str = Query(...),
    exp: int = Query(...),
    sig: str = Query(...),
    storage: StorageAdapter = Depends(get_storage),
) -> Response:
    """Signed short-lived private download handler for local/dev storage adapter."""
    if not storage.verify_signed_token(bucket, key, exp, sig, method="GET"):
        raise AppError(status_code=403, code="INVALID_SIGNED_URL", message="Download link is invalid or expired.")
    raw = storage.get_bytes(bucket, key)
    if raw is None:
        raise AppError(status_code=404, code="NOT_FOUND", message="Object not found.")
    return Response(content=raw, media_type="application/octet-stream")


@documents_router.post("/uploads/{upload_id}/complete", response_model=CompleteUploadResponse)
def complete_upload(
    upload_id: uuid.UUID,
    request: Request,
    ctx: AuthenticatedContext = Depends(get_authenticated_context),
    repo: StudyNestRepository = Depends(get_repository),
    storage: StorageAdapter = Depends(get_storage),
    embedder: EmbeddingProvider = Depends(get_embedder),
) -> CompleteUploadResponse:
    workspace_id = ctx.personal_workspace.id
    session = repo.get_upload_session(upload_id, workspace_id)
    if session is None:
        raise AppError(status_code=404, code="NOT_FOUND", message="Upload session not found.")
    if (
        session.status == "completed"
        and session.document_id
        and not repo.get_document(workspace_id, session.document_id)
    ):
        raise AppError(status_code=409, code="UPLOAD_CLOSED", message="This upload has been removed.")
    if session.status == "canceled":
        raise AppError(status_code=409, code="UPLOAD_CANCELED", message="Upload session was canceled.")

    if session.status != "completed" and session.expires_at <= datetime.now(UTC):
        raise AppError(status_code=409, code="UPLOAD_EXPIRED", message="Upload expired.")
    blob = storage.get_bytes(session.storage_bucket, session.storage_key)
    if blob is None:
        raise AppError(
            status_code=400,
            code="UPLOAD_OBJECT_MISSING",
            message="File bytes must be uploaded before completing the upload session.",
        )

    settings: Settings = request.app.state.settings
    if len(blob) > settings.storage_max_file_bytes:
        storage.delete_object(session.storage_bucket, session.storage_key)
        raise AppError(status_code=413, code="FILE_TOO_LARGE", message="Uploaded file exceeds size limit.")

    try:
        detected_mime = detect_and_validate_mime(session.original_filename, blob, session.declared_mime)
    except DocumentParseError as exc:
        storage.delete_object(session.storage_bucket, session.storage_key)
        raise AppError(status_code=422, code=exc.code, message=exc.message) from exc

    if len(blob) != session.expected_bytes:
        raise AppError(status_code=422, code="SIZE_MISMATCH", message="File size changed.")
    sha256 = hashlib.sha256(blob).hexdigest()
    duplicate_rev = repo.find_duplicate_revision_by_hash(workspace_id, sha256)

    doc, rev, job = repo.complete_upload_and_create_job(
        session=session,
        actual_bytes=len(blob),
        detected_mime=detected_mime,
        content_sha256=sha256,
    )

    # Keep synchronous completion until the client supports queued status polling.
    run_ingestion_job(
        repo=repo,
        storage=storage,
        embedder=embedder,
        workspace_id=workspace_id,
        job_id=job.id,
        profile_key=settings.embedding_profile,
    )

    updated_doc = repo.get_document(workspace_id, doc.id)
    dup_doc_id = duplicate_rev.document_id if duplicate_rev and duplicate_rev.document_id != doc.id else None
    return CompleteUploadResponse(
        document_id=doc.id,
        revision_id=rev.id,
        job_id=job.id,
        status=updated_doc.status if updated_doc else doc.status,
        duplicate_of_document_id=dup_doc_id,
    )


@documents_router.delete("/uploads/{upload_id}", status_code=status.HTTP_204_NO_CONTENT)
async def cancel_upload(
    upload_id: uuid.UUID,
    ctx: AuthenticatedContext = Depends(get_authenticated_context),
    repo: StudyNestRepository = Depends(get_repository),
    storage: StorageAdapter = Depends(get_storage),
) -> None:
    workspace_id = ctx.personal_workspace.id
    session = repo.get_upload_session(upload_id, workspace_id)
    if session is None:
        raise AppError(status_code=404, code="NOT_FOUND", message="Upload session not found.")
    repo.cancel_upload_session(upload_id, workspace_id)
    storage.delete_object(session.storage_bucket, session.storage_key)


@documents_router.get("/workspaces/{workspace_id}/documents", response_model=DocumentListResponse)
async def list_documents(
    workspace_id: uuid.UUID,
    subject_id: uuid.UUID | None = Query(default=None),
    doc_status: DocumentStatus | None = Query(default=None, alias="status"),
    search: str | None = Query(default=None, max_length=120),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    ctx: AuthenticatedContext = Depends(get_authenticated_context),
    repo: StudyNestRepository = Depends(get_repository),
) -> DocumentListResponse:
    assert_workspace_access(repo, workspace_id, ctx.claims.user_id)
    docs, total = repo.list_documents(
        workspace_id,
        subject_id=subject_id,
        status=doc_status,
        search=search,
        limit=limit,
        offset=offset,
    )
    return DocumentListResponse(
        items=[_doc_to_out(repo, workspace_id, d.id) for d in docs],
        total=total,
        limit=limit,
        offset=offset,
    )


@documents_router.get("/documents/{document_id}", response_model=DocumentOut)
async def get_document(
    document_id: uuid.UUID,
    ctx: AuthenticatedContext = Depends(get_authenticated_context),
    repo: StudyNestRepository = Depends(get_repository),
) -> DocumentOut:
    return _doc_to_out(repo, ctx.personal_workspace.id, document_id)


@documents_router.patch("/documents/{document_id}", response_model=DocumentOut)
async def update_document(
    document_id: uuid.UUID,
    body: UpdateDocumentRequest,
    ctx: AuthenticatedContext = Depends(get_authenticated_context),
    repo: StudyNestRepository = Depends(get_repository),
) -> DocumentOut:
    workspace_id = ctx.personal_workspace.id
    repo.update_document(
        workspace_id,
        document_id,
        title=body.title,
        subject_id=body.subject_id,
        update_subject=body.update_subject,
    )
    return _doc_to_out(repo, workspace_id, document_id)


@documents_router.delete("/documents/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_document(
    document_id: uuid.UUID,
    request: Request,
    ctx: AuthenticatedContext = Depends(get_authenticated_context),
    repo: StudyNestRepository = Depends(get_repository),
    storage: StorageAdapter = Depends(get_storage),
) -> None:
    workspace_id = ctx.personal_workspace.id
    keys = repo.delete_document(workspace_id, document_id)
    settings: Settings = request.app.state.settings
    for key in keys:
        storage.delete_object(settings.storage_bucket, key)


@documents_router.get("/documents/{document_id}/source-url", response_model=SourceUrlResponse)
def get_document_source_url(
    document_id: uuid.UUID,
    ctx: AuthenticatedContext = Depends(get_authenticated_context),
    repo: StudyNestRepository = Depends(get_repository),
    storage: StorageAdapter = Depends(get_storage),
) -> SourceUrlResponse:
    workspace_id = ctx.personal_workspace.id
    doc = repo.get_document(workspace_id, document_id)
    if doc is None:
        raise AppError(status_code=404, code="NOT_FOUND", message="Document not found.")
    rev = repo.get_latest_revision(workspace_id, doc.id)
    if rev is None:
        raise AppError(status_code=404, code="NOT_FOUND", message="Document source not found.")
    url = storage.create_signed_download_url(rev.storage_bucket, rev.storage_key, expires_in_seconds=300)
    return SourceUrlResponse(document_id=doc.id, signed_url=url, expires_in_seconds=300)


@documents_router.get("/documents/{document_id}/text")
async def get_document_extracted_text(
    document_id: uuid.UUID,
    ctx: AuthenticatedContext = Depends(get_authenticated_context),
    repo: StudyNestRepository = Depends(get_repository),
) -> dict[str, object]:
    """Return authorized extracted chunks for inline Document Workspace reading."""
    workspace_id = ctx.personal_workspace.id
    doc = repo.get_document(workspace_id, document_id)
    if doc is None:
        raise AppError(status_code=404, code="NOT_FOUND", message="Document not found.")
    chunks = repo.get_ready_chunks(workspace_id, doc.id)
    return {
        "document_id": str(doc.id),
        "title": doc.title,
        "status": doc.status,
        "chunks": [
            {
                "chunk_no": c.chunk_no,
                "page_start": c.page_start,
                "section_path": c.section_path,
                "text_content": c.text_content,
            }
            for c in chunks
        ],
    }


@documents_router.get("/documents/{document_id}/jobs", response_model=list[JobOut])
async def list_document_jobs(
    document_id: uuid.UUID,
    ctx: AuthenticatedContext = Depends(get_authenticated_context),
    repo: StudyNestRepository = Depends(get_repository),
) -> list[JobOut]:
    workspace_id = ctx.personal_workspace.id
    if repo.get_document(workspace_id, document_id) is None:
        raise AppError(status_code=404, code="NOT_FOUND", message="Document not found.")
    jobs = repo.list_document_jobs(workspace_id, document_id)
    return [
        JobOut(
            id=j.id,
            document_id=j.document_id,
            revision_id=j.revision_id,
            status=j.status,
            stage=j.stage,
            progress_percent=j.progress_percent,
            attempt_count=j.attempt_count,
            error_code=j.error_code,
            error_message_safe=j.error_message_safe,
            created_at=j.created_at,
            started_at=j.started_at,
            finished_at=j.finished_at,
        )
        for j in jobs
    ]


@documents_router.get("/jobs/{job_id}", response_model=JobOut)
async def get_job_status(
    job_id: uuid.UUID,
    ctx: AuthenticatedContext = Depends(get_authenticated_context),
    repo: StudyNestRepository = Depends(get_repository),
) -> JobOut:
    job = repo.get_job(ctx.personal_workspace.id, job_id)
    if job is None:
        raise AppError(status_code=404, code="NOT_FOUND", message="Job not found.")
    return JobOut(
        id=job.id,
        document_id=job.document_id,
        revision_id=job.revision_id,
        status=job.status,
        stage=job.stage,
        progress_percent=job.progress_percent,
        attempt_count=job.attempt_count,
        error_code=job.error_code,
        error_message_safe=job.error_message_safe,
        created_at=job.created_at,
        started_at=job.started_at,
        finished_at=job.finished_at,
    )


@documents_router.post("/jobs/{job_id}/retry", response_model=JobOut)
def retry_job(
    job_id: uuid.UUID,
    request: Request,
    ctx: AuthenticatedContext = Depends(get_authenticated_context),
    repo: StudyNestRepository = Depends(get_repository),
    storage: StorageAdapter = Depends(get_storage),
    embedder: EmbeddingProvider = Depends(get_embedder),
) -> JobOut:
    workspace_id = ctx.personal_workspace.id
    job = repo.create_retry_job(workspace_id, job_id)
    settings: Settings = request.app.state.settings
    updated = run_ingestion_job(
        repo=repo,
        storage=storage,
        embedder=embedder,
        workspace_id=workspace_id,
        job_id=job.id,
        profile_key=settings.embedding_profile,
    )
    return JobOut(
        id=updated.id,
        document_id=updated.document_id,
        revision_id=updated.revision_id,
        status=updated.status,
        stage=updated.stage,
        progress_percent=updated.progress_percent,
        attempt_count=updated.attempt_count,
        error_code=updated.error_code,
        error_message_safe=updated.error_message_safe,
        created_at=updated.created_at,
        started_at=updated.started_at,
        finished_at=updated.finished_at,
    )
