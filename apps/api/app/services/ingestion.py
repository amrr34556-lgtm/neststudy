"""Durable idempotent document ingestion pipeline service."""

from __future__ import annotations

import hashlib
import uuid
from datetime import UTC, datetime

from app.db.models import (
    ChunkEmbeddingRecord,
    DocumentChunkRecord,
    DocumentPageRecord,
    IngestionJobRecord,
)
from app.db.repository import StudyNestRepository
from app.integrations.storage import StorageAdapter
from app.rag.chunker import chunk_pages
from app.rag.embeddings import (
    EMBEDDING_PROFILE_REGISTRY,
    EmbeddingProvider,
    validate_embedding_vectors,
)
from app.rag.parsers import DocumentParseError, extract_document_text


def run_ingestion_job(
    *,
    repo: StudyNestRepository,
    storage: StorageAdapter,
    embedder: EmbeddingProvider,
    workspace_id: uuid.UUID,
    job_id: uuid.UUID,
    profile_key: str = "e001",
) -> IngestionJobRecord:
    """Execute document ingestion stages and atomically publish ready revision."""
    job = repo.get_job(workspace_id, job_id)
    if job is None:
        raise ValueError("Ingestion job not found for workspace.")

    if job.status in {"succeeded", "canceled"}:
        return job

    doc = repo.get_document(workspace_id, job.document_id)
    rev = repo.get_revision(workspace_id, job.revision_id)
    if doc is None or rev is None:
        return repo.update_job_stage(
            job.id,
            status="canceled",
            stage="canceled",
            progress_percent=100,
        )

    profile = EMBEDDING_PROFILE_REGISTRY.get(profile_key)
    if profile is None:
        return repo.update_job_stage(
            job.id,
            status="failed",
            stage="validating",
            progress_percent=10,
            doc_status="failed",
            error_code="INVALID_EMBEDDING_PROFILE",
            error_message_safe="Configured embedding profile is invalid.",
        )

    try:
        # 1. Validating & loading blob
        repo.update_job_stage(
            job.id,
            status="running",
            stage="validating",
            progress_percent=15,
            doc_status="validating",
        )
        blob = storage.get_bytes(rev.storage_bucket, rev.storage_key)
        if blob and hashlib.sha256(blob).hexdigest() != rev.content_sha256:
            raise DocumentParseError("CONTENT_CHANGED", "Source changed during ingestion.")
        if blob is None:
            raise DocumentParseError("STORAGE_OBJECT_MISSING", "Uploaded source file was not found.")

        # 2. Extracting text
        repo.update_job_stage(
            job.id,
            status="running",
            stage="extracting",
            progress_percent=35,
            doc_status="extracting",
        )
        extraction = extract_document_text(rev.original_filename, blob, rev.media_type)

        # 3. Chunking
        repo.update_job_stage(
            job.id,
            status="running",
            stage="chunking",
            progress_percent=55,
            doc_status="chunking",
        )
        chunk_drafts = chunk_pages(extraction.pages)
        if not chunk_drafts:
            raise DocumentParseError("NO_CHUNKS_PRODUCED", "No indexable text chunks produced.")

        # 4. Embedding
        repo.update_job_stage(
            job.id,
            status="running",
            stage="embedding",
            progress_percent=75,
            doc_status="embedding",
        )
        vectors = embedder.embed_batch([c.text_content for c in chunk_drafts], profile)
        validate_embedding_vectors(
            vectors,
            expected_count=len(chunk_drafts),
            expected_dimensions=profile.dimensions,
        )

        # 5. Verifying & atomic publish
        repo.update_job_stage(
            job.id,
            status="running",
            stage="verifying",
            progress_percent=90,
            doc_status="verifying",
        )

        # Re-check document was not deleted mid-ingestion
        if repo.get_document(workspace_id, job.document_id) is None:
            return repo.update_job_stage(
                job.id,
                status="canceled",
                stage="canceled",
                progress_percent=100,
            )

        now = datetime.now(UTC)
        pages = [
            DocumentPageRecord(
                id=uuid.uuid4(),
                workspace_id=workspace_id,
                revision_id=rev.id,
                page_no=p.page_no,
                section_path=p.section_path,
                extracted_text=p.text,
                text_sha256=p.sha256,
            )
            for p in extraction.pages
        ]
        chunks = [
            DocumentChunkRecord(
                id=uuid.uuid4(),
                workspace_id=workspace_id,
                revision_id=rev.id,
                chunk_no=c.chunk_no,
                text_content=c.text_content,
                chunk_sha256=c.chunk_sha256,
                token_estimate=c.token_estimate,
                section_path=c.section_path,
                page_start=c.page_start,
                page_end=c.page_end,
                chunker_version=c.chunker_version,
            )
            for c in chunk_drafts
        ]
        embeddings = [
            ChunkEmbeddingRecord(
                workspace_id=workspace_id,
                chunk_id=chunk.id,
                profile_id=profile.profile_key,
                dimensions=profile.dimensions,
                vector=vec,
                input_sha256=chunk.chunk_sha256,
                embedded_at=now,
            )
            for chunk, vec in zip(chunks, vectors, strict=True)
        ]

        repo.store_extracted_and_publish(
            workspace_id=workspace_id,
            document_id=doc.id,
            revision_id=rev.id,
            pages=pages,
            chunks=chunks,
            embeddings=embeddings,
            extraction_format=extraction.extraction_format,
            extractor_version=extraction.extractor_version,
        )

        return repo.update_job_stage(
            job.id,
            status="succeeded",
            stage="ready",
            progress_percent=100,
        )
    except DocumentParseError as exc:
        return repo.update_job_stage(
            job.id,
            status="failed",
            stage="failed",
            progress_percent=100,
            doc_status="failed",
            error_code=exc.code,
            error_message_safe=exc.message,
        )
    except Exception:
        return repo.update_job_stage(
            job.id,
            status="failed",
            stage="failed",
            progress_percent=100,
            doc_status="failed",
            error_code="INGESTION_INTERNAL_ERROR",
            error_message_safe="Document processing failed unexpectedly. Please retry.",
        )
