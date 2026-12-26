"""Tenant-isolated repository implementation for StudyNest domain records."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

from app.core.errors import AppError
from app.db.models import (
    AccountStatus,
    AdminRole,
    ChunkEmbeddingRecord,
    DashboardSummary,
    DocumentChunkRecord,
    DocumentPageRecord,
    DocumentRecord,
    DocumentRevisionRecord,
    DocumentStatus,
    IngestionJobRecord,
    JobStatus,
    LearningLevel,
    PlatformAdminRecord,
    PreferencesRecord,
    ProfileRecord,
    ResponseStyle,
    SubjectRecord,
    ThemeMode,
    UploadSessionRecord,
    WorkspaceRecord,
)


def _utcnow() -> datetime:
    return datetime.now(UTC)


class StudyNestRepository:
    """Authoritative tenant-scoped repository with strict workspace isolation."""

    def __init__(self) -> None:
        self._profiles: dict[uuid.UUID, ProfileRecord] = {}
        self._workspaces: dict[uuid.UUID, WorkspaceRecord] = {}
        self._workspace_by_owner: dict[uuid.UUID, uuid.UUID] = {}
        self._members: set[tuple[uuid.UUID, uuid.UUID]] = set()
        self._preferences: dict[uuid.UUID, PreferencesRecord] = {}
        self._admins: dict[uuid.UUID, PlatformAdminRecord] = {}

        self._subjects: dict[uuid.UUID, SubjectRecord] = {}
        self._documents: dict[uuid.UUID, DocumentRecord] = {}
        self._revisions: dict[uuid.UUID, DocumentRevisionRecord] = {}
        self._pages: dict[uuid.UUID, list[DocumentPageRecord]] = {}
        self._chunks: dict[uuid.UUID, list[DocumentChunkRecord]] = {}
        self._embeddings: dict[tuple[uuid.UUID, str], ChunkEmbeddingRecord] = {}
        self._upload_sessions: dict[uuid.UUID, UploadSessionRecord] = {}
        self._upload_by_request_key: dict[tuple[uuid.UUID, uuid.UUID, str], uuid.UUID] = {}
        self._jobs: dict[uuid.UUID, IngestionJobRecord] = {}
        self._job_by_key: dict[str, uuid.UUID] = {}

    # ------------------------------------------------------------------
    # Phase 2: Identity, Personal Workspace, Preferences, Platform Admin
    # ------------------------------------------------------------------
    def ensure_user_bootstrap(
        self,
        user_id: uuid.UUID,
        *,
        display_name: str = "",
    ) -> tuple[ProfileRecord, WorkspaceRecord, PreferencesRecord]:
        """Idempotently provision profile, personal workspace, membership, and preferences."""
        now = _utcnow()
        profile = self._profiles.get(user_id)
        if profile is None:
            profile = ProfileRecord(
                user_id=user_id,
                display_name=display_name,
                locale="en",
                timezone="UTC",
                account_status="active",
                onboarded_at=None,
                created_at=now,
                updated_at=now,
            )
            self._profiles[user_id] = profile

        ws_id = self._workspace_by_owner.get(user_id)
        if ws_id is None:
            ws = WorkspaceRecord(
                id=uuid.uuid4(),
                owner_user_id=user_id,
                name="Personal Study Workspace",
                status="active",
                created_at=now,
                updated_at=now,
            )
            self._workspaces[ws.id] = ws
            self._workspace_by_owner[user_id] = ws.id
            self._members.add((ws.id, user_id))
        else:
            ws = self._workspaces[ws_id]

        prefs = self._preferences.get(user_id)
        if prefs is None:
            prefs = PreferencesRecord(
                user_id=user_id,
                preferred_language="en",
                theme="system",
                learning_level="university",
                response_style="balanced",
                daily_goal_minutes=30,
                notifications={},
                accessibility={},
                updated_at=now,
            )
            self._preferences[user_id] = prefs

        return profile, ws, prefs

    def get_profile(self, user_id: uuid.UUID) -> ProfileRecord | None:
        return self._profiles.get(user_id)

    def set_account_status_server_only(
        self, user_id: uuid.UUID, status: AccountStatus
    ) -> ProfileRecord:
        profile, _, _ = self.ensure_user_bootstrap(user_id)
        profile.account_status = status
        profile.updated_at = _utcnow()
        return profile

    def grant_platform_admin_server_only(
        self, user_id: uuid.UUID, role: AdminRole = "admin"
    ) -> PlatformAdminRecord:
        record = PlatformAdminRecord(user_id=user_id, role=role, active=True)
        self._admins[user_id] = record
        return record

    def get_platform_admin(self, user_id: uuid.UUID) -> PlatformAdminRecord | None:
        rec = self._admins.get(user_id)
        return rec if rec and rec.active else None

    def update_profile(
        self,
        user_id: uuid.UUID,
        *,
        display_name: str | None = None,
        locale: str | None = None,
        timezone: str | None = None,
    ) -> ProfileRecord:
        profile, _, _ = self.ensure_user_bootstrap(user_id)
        if display_name is not None:
            profile.display_name = display_name.strip()
        if locale is not None:
            profile.locale = locale.strip()
        if timezone is not None:
            profile.timezone = timezone.strip()
        profile.updated_at = _utcnow()
        return profile

    def update_preferences(
        self,
        user_id: uuid.UUID,
        *,
        preferred_language: str | None = None,
        theme: ThemeMode | None = None,
        learning_level: LearningLevel | None = None,
        response_style: ResponseStyle | None = None,
        daily_goal_minutes: int | None = None,
        notifications: dict[str, object] | None = None,
        accessibility: dict[str, object] | None = None,
    ) -> PreferencesRecord:
        _, _, prefs = self.ensure_user_bootstrap(user_id)
        if preferred_language is not None:
            prefs.preferred_language = preferred_language
        if theme is not None:
            prefs.theme = theme
        if learning_level is not None:
            prefs.learning_level = learning_level
        if response_style is not None:
            prefs.response_style = response_style
        if daily_goal_minutes is not None:
            prefs.daily_goal_minutes = daily_goal_minutes
        if notifications is not None:
            prefs.notifications = notifications
        if accessibility is not None:
            prefs.accessibility = accessibility
        prefs.updated_at = _utcnow()
        return prefs

    def complete_onboarding(
        self,
        user_id: uuid.UUID,
        *,
        display_name: str | None = None,
        timezone: str | None = None,
        preferred_language: str | None = None,
        learning_level: LearningLevel | None = None,
        response_style: ResponseStyle | None = None,
        daily_goal_minutes: int | None = None,
    ) -> tuple[ProfileRecord, WorkspaceRecord, PreferencesRecord]:
        profile, ws, prefs = self.ensure_user_bootstrap(user_id)
        self.update_profile(user_id, display_name=display_name, timezone=timezone)
        self.update_preferences(
            user_id,
            preferred_language=preferred_language,
            learning_level=learning_level,
            response_style=response_style,
            daily_goal_minutes=daily_goal_minutes,
        )
        if profile.onboarded_at is None:
            profile.onboarded_at = _utcnow()
            profile.updated_at = _utcnow()
        return profile, ws, prefs

    def is_active_member(self, workspace_id: uuid.UUID, user_id: uuid.UUID) -> bool:
        ws = self._workspaces.get(workspace_id)
        return ws is not None and ws.status == "active" and (workspace_id, user_id) in self._members

    def list_user_workspaces(self, user_id: uuid.UUID) -> list[WorkspaceRecord]:
        _, ws, _ = self.ensure_user_bootstrap(user_id)
        return [ws] if ws.status == "active" else []

    def get_workspace(
        self, workspace_id: uuid.UUID, user_id: uuid.UUID
    ) -> WorkspaceRecord | None:
        if not self.is_active_member(workspace_id, user_id):
            return None
        return self._workspaces.get(workspace_id)

    def update_workspace_name(
        self, workspace_id: uuid.UUID, user_id: uuid.UUID, name: str
    ) -> WorkspaceRecord:
        ws = self.get_workspace(workspace_id, user_id)
        if ws is None:
            raise AppError(status_code=404, code="NOT_FOUND", message="Workspace not found.")
        ws.name = name.strip()
        ws.updated_at = _utcnow()
        return ws

    # ------------------------------------------------------------------
    # Phase 3: Subjects & Dashboard
    # ------------------------------------------------------------------
    def create_subject(
        self,
        *,
        workspace_id: uuid.UUID,
        user_id: uuid.UUID,
        name: str,
        description: str | None = None,
        color_key: str = "indigo",
        icon_key: str = "book",
    ) -> SubjectRecord:
        normalized = name.strip().lower()
        for existing in self._subjects.values():
            if (
                existing.workspace_id == workspace_id
                and existing.archived_at is None
                and existing.name.strip().lower() == normalized
            ):
                raise AppError(
                    status_code=409,
                    code="SUBJECT_DUPLICATE",
                    message="An active subject with this name already exists.",
                )

        now = _utcnow()
        subject = SubjectRecord(
            id=uuid.uuid4(),
            workspace_id=workspace_id,
            created_by=user_id,
            name=name.strip(),
            description=description.strip() if description else None,
            color_key=color_key,
            icon_key=icon_key,
            archived_at=None,
            created_at=now,
            updated_at=now,
        )
        self._subjects[subject.id] = subject
        return subject

    def list_subjects(
        self,
        workspace_id: uuid.UUID,
        *,
        search: str | None = None,
        include_archived: bool = False,
        sort_by: str = "updated_desc",
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[SubjectRecord], int]:
        items = [s for s in self._subjects.values() if s.workspace_id == workspace_id]
        if not include_archived:
            items = [s for s in items if s.archived_at is None]
        if search and search.strip():
            q = search.strip().lower()
            items = [
                s
                for s in items
                if q in s.name.lower() or (s.description is not None and q in s.description.lower())
            ]

        if sort_by == "name_asc":
            items.sort(key=lambda s: (s.name.lower(), str(s.id)))
        elif sort_by == "created_desc":
            items.sort(key=lambda s: (s.created_at, str(s.id)), reverse=True)
        else:
            items.sort(key=lambda s: (s.updated_at, str(s.id)), reverse=True)

        total = len(items)
        return items[offset : offset + limit], total

    def get_subject(
        self, workspace_id: uuid.UUID, subject_id: uuid.UUID
    ) -> SubjectRecord | None:
        subject = self._subjects.get(subject_id)
        if subject is None or subject.workspace_id != workspace_id:
            return None
        return subject

    def update_subject(
        self,
        workspace_id: uuid.UUID,
        subject_id: uuid.UUID,
        *,
        name: str | None = None,
        description: str | None = None,
        color_key: str | None = None,
        icon_key: str | None = None,
        archived: bool | None = None,
    ) -> SubjectRecord:
        subject = self.get_subject(workspace_id, subject_id)
        if subject is None:
            raise AppError(status_code=404, code="NOT_FOUND", message="Subject not found.")

        if name is not None:
            normalized = name.strip().lower()
            for other in self._subjects.values():
                if (
                    other.id != subject_id
                    and other.workspace_id == workspace_id
                    and other.archived_at is None
                    and other.name.strip().lower() == normalized
                ):
                    raise AppError(
                        status_code=409,
                        code="SUBJECT_DUPLICATE",
                        message="Another active subject already uses this name.",
                    )
            subject.name = name.strip()

        if description is not None:
            subject.description = description.strip() or None
        if color_key is not None:
            subject.color_key = color_key
        if icon_key is not None:
            subject.icon_key = icon_key
        if archived is not None:
            subject.archived_at = _utcnow() if archived else None
        subject.updated_at = _utcnow()
        return subject

    def delete_subject(self, workspace_id: uuid.UUID, subject_id: uuid.UUID) -> None:
        subject = self.get_subject(workspace_id, subject_id)
        if subject is None:
            raise AppError(status_code=404, code="NOT_FOUND", message="Subject not found.")
        # Dependent-record policy: detach documents from deleted subject (set subject_id = None)
        for doc in self._documents.values():
            if doc.workspace_id == workspace_id and doc.subject_id == subject_id:
                doc.subject_id = None
                doc.updated_at = _utcnow()
        for session in self._upload_sessions.values():
            if session.workspace_id==workspace_id and session.subject_id==subject_id:
                session.subject_id=None
        del self._subjects[subject_id]

    def count_subject_documents(self, workspace_id: uuid.UUID, subject_id: uuid.UUID) -> int:
        return sum(
            1
            for d in self._documents.values()
            if d.workspace_id == workspace_id
            and d.subject_id == subject_id
            and d.deleted_at is None
        )

    def get_dashboard_summary(self, workspace_id: uuid.UUID) -> DashboardSummary:
        subjects = [
            s
            for s in self._subjects.values()
            if s.workspace_id == workspace_id and s.archived_at is None
        ]
        subjects.sort(key=lambda s: s.updated_at, reverse=True)

        docs = [
            d
            for d in self._documents.values()
            if d.workspace_id == workspace_id and d.deleted_at is None
        ]
        docs.sort(key=lambda d: d.updated_at, reverse=True)

        ready_count = sum(1 for d in docs if d.status == "ready")
        failed_count = sum(1 for d in docs if d.status == "failed")
        processing_count = sum(
            1
            for d in docs
            if d.status
            in {"uploading", "queued", "validating", "extracting", "chunking", "embedding", "verifying"}
        )

        return DashboardSummary(
            workspace_id=workspace_id,
            subject_count=len(subjects),
            active_document_count=len(docs),
            ready_document_count=ready_count,
            processing_document_count=processing_count,
            failed_document_count=failed_count,
            recent_subjects=subjects[:6],
            recent_documents=docs[:6],
        )

    # ------------------------------------------------------------------
    # Phase 4: Uploads, Documents, Revisions, Chunks, Embeddings, Jobs
    # ------------------------------------------------------------------
    def create_upload_session(
        self,
        *,
        workspace_id: uuid.UUID,
        user_id: uuid.UUID,
        subject_id: uuid.UUID | None,
        original_filename: str,
        expected_bytes: int,
        declared_mime: str,
        storage_bucket: str,
        request_key: str,
    ) -> UploadSessionRecord:
        if subject_id is not None and self.get_subject(workspace_id, subject_id) is None:
            raise AppError(status_code=404, code="NOT_FOUND", message="Subject not found.")

        dedupe = (workspace_id, user_id, request_key)
        existing_id = self._upload_by_request_key.get(dedupe)
        if existing_id is not None:
            existing = self._upload_sessions[existing_id]
            if (
                existing.original_filename != original_filename
                or existing.expected_bytes != expected_bytes
                or existing.subject_id != subject_id
                or existing.declared_mime != declared_mime
            ):
                raise AppError(
                    status_code=409,
                    code="IDEMPOTENCY_CONFLICT",
                    message="Idempotency key was already used with a different upload payload.",
                )
            return existing

        now = _utcnow()
        doc_id = uuid.uuid4()
        rev_id = uuid.uuid4()
        storage_key = f"private/{workspace_id}/documents/{doc_id}/{rev_id}/original"

        session = UploadSessionRecord(
            id=uuid.uuid4(),
            workspace_id=workspace_id,
            created_by=user_id,
            subject_id=subject_id,
            document_id=doc_id,
            original_filename=original_filename,
            expected_bytes=expected_bytes,
            declared_mime=declared_mime,
            storage_bucket=storage_bucket,
            storage_key=storage_key,
            request_key=request_key,
            expires_at=now + timedelta(minutes=15),
            status="pending",
            completed_at=None,
            created_at=now,
        )
        self._upload_sessions[session.id] = session
        self._upload_by_request_key[dedupe] = session.id
        return session

    def get_upload_session(
        self, upload_id: uuid.UUID, workspace_id: uuid.UUID
    ) -> UploadSessionRecord | None:
        sess = self._upload_sessions.get(upload_id)
        if sess is None or sess.workspace_id != workspace_id:
            return None
        return sess

    def find_duplicate_revision_by_hash(
        self, workspace_id: uuid.UUID, content_sha256: str
    ) -> DocumentRevisionRecord | None:
        for rev in self._revisions.values():
            if rev.workspace_id == workspace_id and rev.content_sha256 == content_sha256:
                doc = self._documents.get(rev.document_id)
                if doc is not None and doc.deleted_at is None:
                    return rev
        return None

    def complete_upload_and_create_job(
        self,
        *,
        session: UploadSessionRecord,
        actual_bytes: int,
        detected_mime: str,
        content_sha256: str,
    ) -> tuple[DocumentRecord, DocumentRevisionRecord, IngestionJobRecord]:
        now = _utcnow()
        if session.status == "completed" and session.document_id is not None:
            doc = self._documents[session.document_id]
            revs = [r for r in self._revisions.values() if r.document_id == doc.id]
            rev = sorted(revs, key=lambda r: r.revision_no)[-1]
            existing_job_id = self._job_by_key[f"ingest:{rev.id}:v1"]
            return doc, rev, self._jobs[existing_job_id]

        doc_id = session.document_id or uuid.uuid4()
        doc = DocumentRecord(
            id=doc_id,
            workspace_id=session.workspace_id,
            subject_id=session.subject_id,
            title=session.original_filename,
            source_kind=detected_mime,
            created_by=session.created_by,
            active_revision_id=None,
            status="queued",
            deleted_at=None,
            created_at=now,
            updated_at=now,
        )
        self._documents[doc.id] = doc

        rev = DocumentRevisionRecord(
            id=uuid.uuid4(),
            workspace_id=session.workspace_id,
            document_id=doc.id,
            revision_no=1,
            storage_bucket=session.storage_bucket,
            storage_key=session.storage_key,
            original_filename=session.original_filename,
            media_type=detected_mime,
            file_bytes=actual_bytes,
            content_sha256=content_sha256,
            page_count=None,
            extraction_format=None,
            extractor_version=None,
            status="queued",
            indexed_at=None,
            failed_reason_code=None,
            created_at=now,
        )
        self._revisions[rev.id] = rev

        job_key = f"ingest:{rev.id}:v1"
        job = IngestionJobRecord(
            id=uuid.uuid4(),
            workspace_id=session.workspace_id,
            document_id=doc.id,
            revision_id=rev.id,
            job_type="ingest",
            status="queued",
            stage="queued",
            progress_percent=0,
            attempt_count=0,
            max_attempts=3,
            error_code=None,
            error_message_safe=None,
            job_key=job_key,
            created_at=now,
        )
        self._jobs[job.id] = job
        self._job_by_key[job_key] = job.id

        session.status = "completed"
        session.completed_at = now
        return doc, rev, job

    def cancel_upload_session(self, upload_id: uuid.UUID, workspace_id: uuid.UUID) -> None:
        sess = self.get_upload_session(upload_id, workspace_id)
        if sess is None:
            raise AppError(status_code=404, code="NOT_FOUND", message="Upload session not found.")
        if sess.status == "completed":
            raise AppError(
                status_code=409,
                code="UPLOAD_ALREADY_COMPLETED",
                message="Completed upload sessions cannot be canceled.",
            )
        sess.status = "canceled"

    def list_documents(
        self,
        workspace_id: uuid.UUID,
        *,
        subject_id: uuid.UUID | None = None,
        status: DocumentStatus | None = None,
        search: str | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[DocumentRecord], int]:
        docs = [
            d
            for d in self._documents.values()
            if d.workspace_id == workspace_id and d.deleted_at is None
        ]
        if subject_id is not None:
            docs = [d for d in docs if d.subject_id == subject_id]
        if status is not None:
            docs = [d for d in docs if d.status == status]
        if search and search.strip():
            q = search.strip().lower()
            docs = [d for d in docs if q in d.title.lower()]
        docs.sort(key=lambda d: (d.created_at, str(d.id)), reverse=True)
        return docs[offset : offset + limit], len(docs)

    def get_document(
        self, workspace_id: uuid.UUID, document_id: uuid.UUID
    ) -> DocumentRecord | None:
        doc = self._documents.get(document_id)
        if doc is None or doc.workspace_id != workspace_id or doc.deleted_at is not None:
            return None
        return doc

    def get_document_by_id_unchecked(self, document_id: uuid.UUID) -> DocumentRecord | None:
        return self._documents.get(document_id)

    def update_document(
        self,
        workspace_id: uuid.UUID,
        document_id: uuid.UUID,
        *,
        title: str | None = None,
        subject_id: uuid.UUID | None = None,
        update_subject: bool = False,
    ) -> DocumentRecord:
        doc = self.get_document(workspace_id, document_id)
        if doc is None:
            raise AppError(status_code=404, code="NOT_FOUND", message="Document not found.")
        if title is not None:
            doc.title = title.strip()
        if update_subject:
            if subject_id is not None and self.get_subject(workspace_id, subject_id) is None:
                raise AppError(status_code=404, code="NOT_FOUND", message="Subject not found.")
            doc.subject_id = subject_id
        doc.updated_at = _utcnow()
        return doc

    def delete_document(self, workspace_id: uuid.UUID, document_id: uuid.UUID) -> list[str]:
        """Tombstone document immediately, revoke retrieval/chunks/embeddings, return storage keys."""
        doc = self.get_document(workspace_id, document_id)
        if doc is None:
            raise AppError(status_code=404, code="NOT_FOUND", message="Document not found.")

        now = _utcnow()
        doc.deleted_at = now
        doc.status = "deleted"
        doc.active_revision_id = None
        doc.updated_at = now

        storage_keys: list[str] = []
        for rev in self._revisions.values():
            if rev.document_id == doc.id and rev.workspace_id == workspace_id:
                rev.status = "deleted"
                storage_keys.append(rev.storage_key)
                chunks = self._chunks.pop(rev.id, [])
                for chunk in chunks:
                    for key in list(self._embeddings.keys()):
                        if key[0] == chunk.id:
                            del self._embeddings[key]
                self._pages.pop(rev.id, None)

        for job in self._jobs.values():
            if (
                job.document_id == doc.id
                and job.workspace_id == workspace_id
                and job.status in {"queued", "running", "retry_wait"}
            ):
                job.status = "canceled"
                job.stage = "canceled"
                job.finished_at = now

        return storage_keys

    def get_latest_revision(
        self, workspace_id: uuid.UUID, document_id: uuid.UUID
    ) -> DocumentRevisionRecord | None:
        revs = [
            r
            for r in self._revisions.values()
            if r.workspace_id == workspace_id and r.document_id == document_id
        ]
        if not revs:
            return None
        return sorted(revs, key=lambda r: r.revision_no)[-1]

    def get_revision(
        self, workspace_id: uuid.UUID, revision_id: uuid.UUID
    ) -> DocumentRevisionRecord | None:
        rev = self._revisions.get(revision_id)
        if rev is None or rev.workspace_id != workspace_id:
            return None
        return rev

    def get_job(
        self, workspace_id: uuid.UUID, job_id: uuid.UUID
    ) -> IngestionJobRecord | None:
        job = self._jobs.get(job_id)
        if job is None or job.workspace_id != workspace_id:
            return None
        return job

    def list_document_jobs(
        self, workspace_id: uuid.UUID, document_id: uuid.UUID
    ) -> list[IngestionJobRecord]:
        jobs = [
            j
            for j in self._jobs.values()
            if j.workspace_id == workspace_id and j.document_id == document_id
        ]
        jobs.sort(key=lambda j: j.created_at, reverse=True)
        return jobs

    def update_job_stage(
        self,
        job_id: uuid.UUID,
        *,
        status: JobStatus,
        stage: str,
        progress_percent: int,
        doc_status: DocumentStatus | None = None,
        error_code: str | None = None,
        error_message_safe: str | None = None,
    ) -> IngestionJobRecord:
        job = self._jobs[job_id]
        now = _utcnow()
        job.status = status
        job.stage = stage
        job.progress_percent = progress_percent
        if status == "running" and job.started_at is None:
            job.started_at = now
        if status in {"succeeded", "failed", "canceled"}:
            job.finished_at = now
        job.error_code = error_code
        job.error_message_safe = error_message_safe

        if doc_status is not None:
            rev = self._revisions[job.revision_id]
            doc = self._documents[job.document_id]
            if doc.deleted_at is None:
                rev.status = doc_status
                rev.failed_reason_code = error_code
                doc.status = doc_status
                doc.updated_at = now
        return job

    def store_extracted_and_publish(
        self,
        *,
        workspace_id: uuid.UUID,
        document_id: uuid.UUID,
        revision_id: uuid.UUID,
        pages: list[DocumentPageRecord],
        chunks: list[DocumentChunkRecord],
        embeddings: list[ChunkEmbeddingRecord],
        extraction_format: str,
        extractor_version: str,
    ) -> None:
        """Atomically persist pages, chunks, embeddings, and mark revision + document ready."""
        doc = self._documents.get(document_id)
        rev = self._revisions.get(revision_id)
        if doc is None or rev is None or doc.workspace_id != workspace_id or doc.deleted_at is not None:
            return

        if len(embeddings) != len(chunks):
            raise RuntimeError("Embedding count does not match chunk count; aborting publish.")

        self._pages[revision_id] = pages
        self._chunks[revision_id] = chunks
        for emb in embeddings:
            self._embeddings[(emb.chunk_id, emb.profile_id)] = emb

        now = _utcnow()
        rev.page_count = len(pages)
        rev.extraction_format = extraction_format
        rev.extractor_version = extractor_version
        rev.status = "ready"
        rev.indexed_at = now
        rev.failed_reason_code = None

        doc.active_revision_id = rev.id
        doc.status = "ready"
        doc.updated_at = now

    def get_ready_chunks(
        self, workspace_id: uuid.UUID, document_id: uuid.UUID
    ) -> list[DocumentChunkRecord]:
        doc = self.get_document(workspace_id, document_id)
        if doc is None or doc.status != "ready" or doc.active_revision_id is None:
            return []
        return list(self._chunks.get(doc.active_revision_id, []))

    def get_chunk_embeddings(
        self, revision_id: uuid.UUID, profile_id: str
    ) -> list[ChunkEmbeddingRecord]:
        chunks = self._chunks.get(revision_id, [])
        result: list[ChunkEmbeddingRecord] = []
        for c in chunks:
            emb = self._embeddings.get((c.id, profile_id))
            if emb is not None:
                result.append(emb)
        return result

    def create_retry_job(
        self, workspace_id: uuid.UUID, job_id: uuid.UUID
    ) -> IngestionJobRecord:
        existing = self.get_job(workspace_id, job_id)
        if existing is None:
            raise AppError(status_code=404, code="NOT_FOUND", message="Job not found.")
        if existing.status not in {"failed", "canceled"}:
            raise AppError(
                status_code=409,
                code="JOB_NOT_RETRYABLE",
                message="Only failed or canceled jobs can be retried.",
            )
        doc = self.get_document(workspace_id, existing.document_id)
        if doc is None:
            raise AppError(status_code=404, code="NOT_FOUND", message="Document not found.")

        existing.status = "queued"
        existing.stage = "queued"
        existing.progress_percent = 0
        existing.error_code = None
        existing.error_message_safe = None
        existing.finished_at = None
        existing.attempt_count += 1

        rev = self._revisions[existing.revision_id]
        rev.status = "queued"
        rev.failed_reason_code = None
        doc.status = "queued"
        doc.updated_at = _utcnow()
        return existing

    # ------------------------------------------------------------------
    # Public Admin Read Helpers (encapsulated; no private attribute access)
    # ------------------------------------------------------------------
    def list_all_profiles(self) -> list[ProfileRecord]:
        return list(self._profiles.values())

    def count_workspaces(self) -> int:
        return len(self._workspaces)

    def get_workspace_id_for_user(self, user_id: uuid.UUID) -> uuid.UUID | None:
        return self._workspace_by_owner.get(user_id)

    def list_all_active_documents(self) -> list[DocumentRecord]:
        return [d for d in self._documents.values() if d.deleted_at is None]

    def list_all_jobs(self) -> list[IngestionJobRecord]:
        return list(self._jobs.values())

    def get_job_by_id_admin(self, job_id: uuid.UUID) -> IngestionJobRecord | None:
        return self._jobs.get(job_id)
