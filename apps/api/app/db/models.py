"""Typed domain records shared across API services and repositories."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime
from typing import Literal

AccountStatus = Literal["active", "suspended", "deleting", "deleted"]
ThemeMode = Literal["light", "dark", "system"]
LearningLevel = Literal["high_school", "university", "graduate", "self_paced"]
ResponseStyle = Literal["concise", "balanced", "detailed", "socratic"]
AdminRole = Literal["support", "admin", "super_admin"]

DocumentStatus = Literal[
    "draft",
    "uploading",
    "queued",
    "validating",
    "extracting",
    "chunking",
    "embedding",
    "verifying",
    "ready",
    "failed",
    "deleting",
    "deleted",
]

JobStatus = Literal["queued", "running", "retry_wait", "succeeded", "failed", "canceled"]


@dataclass
class ProfileRecord:
    user_id: uuid.UUID
    display_name: str
    locale: str
    timezone: str
    account_status: AccountStatus
    onboarded_at: datetime | None
    created_at: datetime
    updated_at: datetime


@dataclass
class WorkspaceRecord:
    id: uuid.UUID
    owner_user_id: uuid.UUID
    name: str
    status: AccountStatus
    created_at: datetime
    updated_at: datetime


@dataclass
class PreferencesRecord:
    user_id: uuid.UUID
    preferred_language: str
    theme: ThemeMode
    learning_level: LearningLevel
    response_style: ResponseStyle
    daily_goal_minutes: int
    notifications: dict[str, object]
    accessibility: dict[str, object]
    updated_at: datetime


@dataclass
class SubjectRecord:
    id: uuid.UUID
    workspace_id: uuid.UUID
    created_by: uuid.UUID
    name: str
    description: str | None
    color_key: str
    icon_key: str
    archived_at: datetime | None
    created_at: datetime
    updated_at: datetime


@dataclass
class DocumentRecord:
    id: uuid.UUID
    workspace_id: uuid.UUID
    subject_id: uuid.UUID | None
    title: str
    source_kind: str
    created_by: uuid.UUID
    active_revision_id: uuid.UUID | None
    status: DocumentStatus
    deleted_at: datetime | None
    created_at: datetime
    updated_at: datetime


@dataclass
class DocumentRevisionRecord:
    id: uuid.UUID
    workspace_id: uuid.UUID
    document_id: uuid.UUID
    revision_no: int
    storage_bucket: str
    storage_key: str
    original_filename: str
    media_type: str
    file_bytes: int
    content_sha256: str
    page_count: int | None
    extraction_format: str | None
    extractor_version: str | None
    status: DocumentStatus
    indexed_at: datetime | None
    failed_reason_code: str | None
    created_at: datetime


@dataclass
class DocumentPageRecord:
    id: uuid.UUID
    workspace_id: uuid.UUID
    revision_id: uuid.UUID
    page_no: int
    section_path: str | None
    extracted_text: str
    text_sha256: str


@dataclass
class DocumentChunkRecord:
    id: uuid.UUID
    workspace_id: uuid.UUID
    revision_id: uuid.UUID
    chunk_no: int
    text_content: str
    chunk_sha256: str
    token_estimate: int
    section_path: str | None
    page_start: int | None
    page_end: int | None
    chunker_version: str


@dataclass
class ChunkEmbeddingRecord:
    workspace_id: uuid.UUID
    chunk_id: uuid.UUID
    profile_id: str
    dimensions: int
    vector: list[float]
    input_sha256: str
    embedded_at: datetime


@dataclass
class UploadSessionRecord:
    id: uuid.UUID
    workspace_id: uuid.UUID
    created_by: uuid.UUID
    subject_id: uuid.UUID | None
    document_id: uuid.UUID | None
    original_filename: str
    expected_bytes: int
    declared_mime: str
    storage_bucket: str
    storage_key: str
    request_key: str
    expires_at: datetime
    status: Literal["pending", "completed", "expired", "canceled"]
    completed_at: datetime | None
    created_at: datetime


@dataclass
class IngestionJobRecord:
    id: uuid.UUID
    workspace_id: uuid.UUID
    document_id: uuid.UUID
    revision_id: uuid.UUID
    job_type: str
    status: JobStatus
    stage: str
    progress_percent: int
    attempt_count: int
    max_attempts: int
    error_code: str | None
    error_message_safe: str | None
    job_key: str
    created_at: datetime
    started_at: datetime | None = None
    finished_at: datetime | None = None


@dataclass
class PlatformAdminRecord:
    user_id: uuid.UUID
    role: AdminRole
    active: bool


@dataclass
class DashboardSummary:
    workspace_id: uuid.UUID
    subject_count: int
    active_document_count: int
    ready_document_count: int
    processing_document_count: int
    failed_document_count: int
    recent_subjects: list[SubjectRecord] = field(default_factory=list)
    recent_documents: list[DocumentRecord] = field(default_factory=list)
