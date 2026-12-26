"""Celery background ingestion task (reference-only payload; reloads state from repository)."""

from __future__ import annotations

import uuid

from app.core.config import get_settings
from app.db.runtime import drain_removals, durable, transaction
from app.integrations.supabase_storage import SupabaseStorage
from app.rag.embeddings import DeterministicEmbeddingProvider, EmbeddingProvider, GeminiEmbeddingProvider
from app.services.ingestion import run_ingestion_job
from app.tasks.celery_app import celery_app


@celery_app.task(
    name="app.tasks.ingestion.process_document_job",
    bind=True,
    max_retries=3,
    default_retry_delay=15,
)
def process_document_job(
    self: object,
    *,
    workspace_id: str,
    job_id: str,
    profile_key: str | None = None,
) -> dict[str, object]:
    """Execute durable document ingestion asynchronously in a Celery worker."""
    settings = get_settings()
    embedder: EmbeddingProvider = (
        GeminiEmbeddingProvider(settings.gemini_api_key)
        if settings.gemini_api_key and settings.app_env != "test"
        else DeterministicEmbeddingProvider()
    )
    if not durable(settings) or not settings.supabase_service_role_key:
        raise RuntimeError("Worker requires durable storage and a server credential.")
    if settings.app_env != "test" and (not settings.gemini_api_key or settings.embedding_profile != "e002_gemini"):
        raise RuntimeError("Worker requires a configured embedding adapter.")
    if profile_key and profile_key != settings.embedding_profile:
        raise ValueError("Job profile does not match the worker embedding adapter.")
    workspace = uuid.UUID(workspace_id)
    with transaction(settings, workspace=workspace) as state:
        updated = run_ingestion_job(
            repo=state.repository,
            storage=state.storage,
            embedder=embedder,
            workspace_id=workspace,
            job_id=uuid.UUID(job_id),
            profile_key=profile_key or settings.embedding_profile,
        )
    return {"ok": updated.status == "succeeded", "status": updated.status, "stage": updated.stage}


@celery_app.task(name="app.tasks.ingestion.remove_objects")
def remove_objects() -> None:
    settings = get_settings()
    if durable(settings) and settings.supabase_service_role_key:
        drain_removals(settings, SupabaseStorage(settings))
