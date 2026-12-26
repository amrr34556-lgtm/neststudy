"""Request-local unit of work over the normalized StudyNest schema.

The personal workspace is the concurrency boundary. The caller owns the SQL
transaction. All table and column identifiers below come from domain types.
"""

from dataclasses import asdict, fields
from typing import Any
from uuid import UUID

from psycopg import Connection, sql
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from pydantic import TypeAdapter
from starlette.datastructures import State

from app.api.v1.admin import AuditLogEntry, PlatformSettingsState
from app.core.errors import AppError
from app.db.domains import restore, snapshot
from app.db.models import (
    ChunkEmbeddingRecord,
    DocumentChunkRecord,
    DocumentRecord,
    DocumentRevisionRecord,
    IngestionJobRecord,
    PlatformAdminRecord,
    PreferencesRecord,
    ProfileRecord,
    SubjectRecord,
    UploadSessionRecord,
    WorkspaceRecord,
)
from app.db.repository import StudyNestRepository

DB = Connection[tuple[Any, ...]]
VECTORS = {"e001": ("chunk_embeddings_e001", UUID(int=1)), "e002_gemini": ("chunk_embeddings_e002_gemini", UUID(int=2))}


def persist_rows(conn: DB, table: str, rows: list[dict[str, Any]], pk: str = "id") -> None:
    if not rows:
        return
    names = [sql.Identifier(k) for k in rows[0]]
    updates = [sql.SQL("{0}=excluded.{0}").format(sql.Identifier(k)) for k in rows[0] if k != pk]
    query = sql.SQL("insert into public.{} ({}) values ({}) on conflict ({}) do update set {}").format(
        sql.Identifier(table),
        sql.SQL(",").join(names),
        sql.SQL(",").join(sql.Placeholder() for _ in names),
        sql.Identifier(pk),
        sql.SQL(",").join(updates),
    )
    with conn.cursor() as cur:
        cur.executemany(query, [[Jsonb(v) if isinstance(v, dict) else v for v in row.values()] for row in rows])


class PostgresRepository(StudyNestRepository):
    def __init__(self, conn: DB) -> None:
        super().__init__()
        self.conn = conn
        self.tables: list[tuple[str, str, dict[UUID, Any], dict[UUID, dict[str, Any]]]] = []
        self.domain_data: dict[tuple[UUID, str], dict[str, Any]] = {}
        self.new_revisions: set[UUID] = set()
        self.deleted_revisions: set[UUID] = set()
        self.audit_count = 0
        self.wid: UUID | None = None
        self.admin = False

    def load(
        self,
        state: State,
        *,
        user: UUID | None = None,
        workspace: UUID | None = None,
        admin: bool = False,
        content: bool = False,
        vectors: bool = False,
    ) -> None:
        if user is None and workspace is None:
            raise ValueError("Missing tenant")
        self.admin = admin
        conn = self.conn
        # Serialize administration with tenant transactions, without blocking unrelated students.
        if admin:
            conn.execute("select pg_advisory_xact_lock(173194,1)")
        else:
            conn.execute("select pg_advisory_xact_lock_shared(173194,1)")
        if workspace is not None:
            owner = conn.execute("select owner_user_id from public.workspaces where id=%s", (workspace,)).fetchone()
            if not owner:
                raise AppError(status_code=404, code="NOT_FOUND", message="Workspace unavailable.")
            user = owner[0]
        assert user is not None
        conn.execute("select pg_advisory_xact_lock(hashtextextended(%s,0))", (str(user),))
        grant = conn.execute("select role from public.platform_admins where user_id=%s and active", (user,)).fetchone()
        if grant:
            self._admins[user] = PlatformAdminRecord(user, grant[0], True)
        elif admin:
            raise AppError(status_code=403, code="ADMIN_REQUIRED", message="Administrator access required.")
        if admin:
            for uid, role in conn.execute("select user_id,role from public.platform_admins where active"):
                self._admins[uid] = PlatformAdminRecord(uid, role, True)
        if workspace is None:
            # An auth user must already exist. Never provision credentials from application input.
            if not conn.execute("select 1 from auth.users where id=%s", (user,)).fetchone():
                raise AppError(status_code=401, code="UNAUTHENTICATED", message="Account unavailable.")
            with conn.pipeline():
                conn.execute("insert into public.profiles(user_id) values (%s) on conflict do nothing", (user,))
                conn.execute("insert into public.user_preferences(user_id) values (%s) on conflict do nothing", (user,))
                conn.execute(
                    """with created as (
                    insert into public.workspaces(owner_user_id) values (%s)
                    on conflict(owner_user_id) do nothing returning id,owner_user_id
                    ) insert into public.workspace_members(workspace_id,user_id,role)
                    select id,owner_user_id,'owner' from created""",
                    (user,),
                )
        active = conn.execute(
            """select w.id from public.workspaces w join public.profiles p
            on p.user_id=w.owner_user_id join public.workspace_members m
            on m.workspace_id=w.id and m.user_id=p.user_id where p.user_id=%s
            and p.account_status='active' and m.status='active' and w.status='active'
            and w.deleted_at is null""",
            (user,),
        ).fetchone()
        if not active:
            raise AppError(status_code=403, code="ACCOUNT_SUSPENDED", message="Account or workspace inactive.")
        self.wid = wid = active[0]
        if workspace is not None and wid != workspace:
            raise AppError(status_code=404, code="NOT_FOUND", message="Workspace unavailable.")
        self._members.add((wid, user))
        definitions: list[tuple[str, type[Any], dict[UUID, Any], str, str]] = [
            ("profiles", ProfileRecord, self._profiles, "user_id", "user_id"),
            ("workspaces", WorkspaceRecord, self._workspaces, "id", "owner_user_id"),
            ("user_preferences", PreferencesRecord, self._preferences, "user_id", "user_id"),
            ("subjects", SubjectRecord, self._subjects, "id", "workspace_id"),
            ("documents", DocumentRecord, self._documents, "id", "workspace_id"),
            ("document_revisions", DocumentRevisionRecord, self._revisions, "id", "workspace_id"),
            ("upload_sessions", UploadSessionRecord, self._upload_sessions, "id", "workspace_id"),
            ("ingestion_jobs", IngestionJobRecord, self._jobs, "id", "workspace_id"),
        ]
        with conn.cursor(row_factory=dict_row) as cur:
            pending = []
            # Queue metadata reads together to avoid a network round trip per table.
            with conn.pipeline():
                for table, model, records, pk, scope in definitions:
                    if admin and table in ("subjects", "upload_sessions", "user_preferences"):
                        continue
                    cols = sql.SQL(",").join(
                        sql.Identifier(f.name)
                        for f in fields(model)
                        if not (model is IngestionJobRecord and f.name == "document_id")
                    )
                    query = sql.SQL("select {} from public.{}").format(cols, sql.Identifier(table))
                    reader = conn.cursor(row_factory=dict_row)
                    if admin:
                        reader.execute(query)
                    else:
                        reader.execute(
                            query + sql.SQL(" where {}=%s").format(sql.Identifier(scope)),
                            (wid if scope == "workspace_id" else user,),
                        )
                    pending.append((reader, table, model, records, pk))
            for reader, table, model, records, pk in pending:
                with reader:
                    for row in reader:
                        if model is IngestionJobRecord:
                            row["document_id"] = self._revisions[row["revision_id"]].document_id
                        if model is UploadSessionRecord and not row["original_filename"]:
                            row["original_filename"] = "legacy-upload"
                        records[row[pk]] = model(**row)
                self.tables.append((table, pk, records, {k: asdict(v) for k, v in records.items()}))
            if content and not admin:
                cur.execute(
                    """select id,workspace_id,revision_id,chunk_no,text_content,chunk_sha256,
                    token_estimate,section_path,page_start,page_end,chunker_version
                    from public.document_chunks where workspace_id=%s order by revision_id,chunk_no""",
                    (wid,),
                )
                for row in cur:
                    chunk = DocumentChunkRecord(**row)
                    self._chunks.setdefault(chunk.revision_id, []).append(chunk)
            if vectors and not admin:
                for profile, (relation, _) in VECTORS.items():
                    cur.execute(
                        sql.SQL("""select chunk_id,embedding::text as data,input_sha256,embedded_at
                        from public.{} where workspace_id=%s""").format(sql.Identifier(relation)),
                        (wid,),
                    )
                    for row in cur:
                        vector = TypeAdapter(list[float]).validate_json(row["data"])
                        self._embeddings[row["chunk_id"], profile] = ChunkEmbeddingRecord(
                            wid, row["chunk_id"], profile, len(vector), vector, row["input_sha256"], row["embedded_at"]
                        )
        self._workspace_by_owner = {w.owner_user_id: w.id for w in self._workspaces.values()}
        self._job_by_key = {j.job_key: j.id for j in self._jobs.values()}
        self._upload_by_request_key = {
            (u.workspace_id, u.created_by, u.request_key): u.id for u in self._upload_sessions.values()
        }
        if admin:
            rows = conn.execute(
                "select workspace_id,domain,payload from app_private.workspace_state where domain='billing'"
            )
        else:
            rows = conn.execute(
                "select workspace_id,domain,payload from app_private.workspace_state where workspace_id=%s", (wid,)
            )
        for tenant, domain, data in rows:
            restore(state, tenant, domain, data)
            self.domain_data[tenant, domain] = data
        if admin:
            audit = state.admin_audit_store
            stored = conn.execute("select payload from app_private.platform_settings where singleton").fetchone()
            if stored:
                audit.settings = TypeAdapter(PlatformSettingsState).validate_python(stored[0])
            entries = conn.execute("""select metadata_safe->'entry' from public.audit_logs
                where actor_kind='platform_admin' and metadata_safe ? 'entry' order by created_at,id""")
            audit._entries = [TypeAdapter(AuditLogEntry).validate_python(row[0]) for row in entries]
            self.audit_count = len(audit._entries)

    def store_extracted_and_publish(self, **kwargs: Any) -> None:
        super().store_extracted_and_publish(**kwargs)
        self.new_revisions.add(kwargs["revision_id"])

    def delete_document(self, workspace_id: UUID, document_id: UUID) -> list[str]:
        keys = super().delete_document(workspace_id, document_id)
        self.deleted_revisions.update(
            r.id for r in self._revisions.values() if r.workspace_id == workspace_id and r.document_id == document_id
        )
        return keys

    def _publish(self, revision: UUID) -> None:
        pages = self._pages[revision]
        chunks = self._chunks[revision]
        persist_rows(self.conn, "document_pages", [asdict(p) for p in pages])
        persist_rows(self.conn, "document_chunks", [asdict(c) for c in chunks])
        chunk_ids = {c.id for c in chunks}
        for (cid, profile), emb in self._embeddings.items():
            if cid not in chunk_ids:
                continue
            table, pid = VECTORS[profile]
            self.conn.execute(
                sql.SQL("""insert into public.{}
                (workspace_id,chunk_id,profile_id,embedding,input_sha256,embedded_at)
                values (%s,%s,%s,%s::extensions.vector,%s,%s)""").format(sql.Identifier(table)),
                (emb.workspace_id, cid, pid, str(emb.vector), emb.input_sha256, emb.embedded_at),
            )

    def save(self, state: State) -> None:
        assert self.wid is not None
        conn = self.conn
        with conn.pipeline():
            active = []
            for table, pk, records, original in self.tables:
                if table == "subjects":
                    for removed in original.keys() - records.keys():
                        conn.execute("delete from public.subjects where id=%s and workspace_id=%s", (removed, self.wid))
                changed = []
                for key, value in records.items():
                    row = asdict(value)
                    if original.get(key) == row:
                        continue
                    if table == "ingestion_jobs":
                        row.pop("document_id")
                    if table == "documents" and row["active_revision_id"] in self.new_revisions:
                        active.append((row["active_revision_id"], key))
                        row["active_revision_id"] = None
                    if table == "upload_sessions" and row["subject_id"] not in self._subjects:
                        row["subject_id"] = None
                    changed.append(row)
                persist_rows(conn, table, changed, pk)
            for revision in self.deleted_revisions:
                conn.execute("delete from public.document_pages where revision_id=%s", (revision,))
                conn.execute("delete from public.document_chunks where revision_id=%s", (revision,))
            for revision in self.new_revisions:
                self._publish(revision)
            for rev, doc in active:
                conn.execute("update public.documents set active_revision_id=%s where id=%s", (rev, doc))
            tenants = list(state.billing_adapter._subscriptions) if self.admin else [self.wid]
            for tenant in tenants:
                for name, aggregate in snapshot(state, tenant, billing_only=self.admin):
                    data = aggregate.model_dump(mode="json")
                    prior = self.domain_data.get((tenant, name))
                    if self.admin and prior:
                        data["events"] = prior["events"]
                    if data != prior:
                        conn.execute(
                            """insert into app_private.workspace_state(workspace_id,domain,payload)
                            values (%s,%s,%s) on conflict(workspace_id,domain) do update
                            set payload=excluded.payload,updated_at=now()""",
                            (tenant, name, Jsonb(data)),
                        )
            if self.admin:
                audit = state.admin_audit_store
                for entry in audit._entries[self.audit_count :]:
                    payload = TypeAdapter(AuditLogEntry).dump_python(entry, mode="json")
                    conn.execute(
                        """insert into public.audit_logs
                        (id,actor_user_id,actor_kind,action,resource_type,result,correlation_id,metadata_safe,created_at)
                        values(%s,%s,'platform_admin',%s,%s,%s,%s,%s,%s)""",
                        (
                            entry.id,
                            entry.actor_user_id,
                            entry.action,
                            entry.resource_type,
                            entry.result,
                            entry.request_id,
                            Jsonb({"entry": payload}),
                            entry.created_at,
                        ),
                    )
                if len(audit._entries) > self.audit_count:
                    conn.execute(
                        """insert into app_private.platform_settings(payload) values(%s)
                        on conflict(singleton) do update set payload=excluded.payload""",
                        (Jsonb(asdict(audit.settings)),),
                    )
