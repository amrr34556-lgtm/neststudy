"""Bind a fresh service graph and a transaction to each authenticated request."""

import hashlib
import json
import secrets
from collections.abc import Iterator
from contextlib import contextmanager
from uuid import UUID

import psycopg
from fastapi import Depends, Request
from starlette.datastructures import State

from app.api.v1.admin import AdminAuditStore, PlatformSettingsState
from app.api.v1.chat import ChatStore
from app.api.v1.planner import PlannerStore
from app.api.v1.study_tools import StudyToolsStore
from app.core.config import Settings
from app.core.errors import AppError
from app.db.postgres import PostgresRepository
from app.integrations.billing import SandboxBillingAdapter
from app.integrations.supabase_storage import SupabaseStorage
from app.services.quotas import QuotaService

PUBLIC = {"/info", "/plans", "/auth/password-reset-request", "/storage/upload", "/storage/download"}


def durable(settings: Settings) -> bool:
    live = settings.app_env in ("staging", "production")
    if live and (
        settings.persistence == "memory"
        or not settings.database_url
        or not settings.supabase_service_role_key
        or not settings.supabase_jwks_url
        or not (settings.supabase_url or "").startswith("https://")
    ):
        raise RuntimeError("Production requires PostgreSQL, Supabase Auth and private server storage.")
    enabled = settings.persistence == "postgres" or (
        settings.persistence == "auto" and settings.app_env != "test" and bool(settings.database_url)
    )
    if enabled and live and (settings.embedding_profile != "e002_gemini" or not settings.gemini_api_key):
        raise RuntimeError("The durable Gemini embedding adapter requires the e002_gemini profile.")
    if enabled and (
        not settings.database_url
        or not settings.supabase_url
        or not (settings.supabase_service_role_key or settings.supabase_publishable_key)
    ):
        raise RuntimeError("Incomplete Supabase connection configuration.")
    return enabled


def new_state(settings: Settings, secret: str) -> State:
    state = State()
    state.chat_store = ChatStore()
    state.study_store = StudyToolsStore()
    state.planner_store = PlannerStore()
    state.quota_service = QuotaService()
    state.admin_audit_store = AdminAuditStore()
    state.admin_audit_store.settings = PlatformSettingsState(
        ai_primary_provider=settings.ai_primary_provider,
        ai_fallback_provider=settings.ai_fallback_provider,
        ai_monthly_cost_cap_usd=settings.ai_monthly_cost_cap_usd,
    )
    state.billing_adapter = SandboxBillingAdapter(secret)
    return state


def check_limit(dsn: str, key: str, limit: int, seconds: int) -> None:
    fingerprint = hashlib.sha256(key.encode()).hexdigest()
    with psycopg.connect(dsn, connect_timeout=6, prepare_threshold=None) as conn:
        row = conn.execute(
            """insert into app_private.request_limits as l(fingerprint,expires_at,hits)
            values (%s,now()+%s*interval '1 second',1) on conflict(fingerprint) do update
            set hits=case when l.expires_at<=now() then 1 else l.hits+1 end,
                expires_at=case when l.expires_at<=now() then excluded.expires_at else l.expires_at end
            returning hits""",
            (fingerprint, seconds),
        ).fetchone()
        if secrets.randbelow(100) == 0:
            conn.execute("delete from app_private.request_limits where expires_at<now()")
    if row and row[0] > limit:
        raise AppError(status_code=429, code="RATE_LIMITED", message="Too many requests. Please retry later.")


@contextmanager
def transaction(
    settings: Settings,
    *,
    user: UUID | None = None,
    workspace: UUID | None = None,
    token: str | None = None,
    admin: bool = False,
    content: bool = False,
    vectors: bool = False,
    write: bool = True,
) -> Iterator[State]:
    assert settings.database_url
    state = new_state(settings, settings.billing_webhook_secret or secrets.token_urlsafe())
    # Webhooks do not access files and carry no user JWT.
    storage = SupabaseStorage(settings, token) if token or settings.supabase_service_role_key else None
    state.storage = storage
    with psycopg.connect(settings.database_url, connect_timeout=8, prepare_threshold=None) as conn:
        conn.execute("set local lock_timeout='10s'")
        repo = PostgresRepository(conn)
        state.repository = repo
        repo.load(state, user=user, workspace=workspace, admin=admin, content=content, vectors=vectors)
        yield state
        if write:
            repo.save(state)
            for bucket, key in storage.removals if storage else []:
                conn.execute(
                    """insert into app_private.object_removals(bucket,object_key)
                    values (%s,%s) on conflict do nothing""",
                    (bucket, key),
                )
    if storage and storage.removals:
        # A cleanup outage must not turn a committed deletion into an apparent failed write.
        try:
            drain_removals(settings, storage, storage.removals)
        except psycopg.Error:
            import logging

            logging.getLogger(__name__).warning("Private object cleanup deferred")


def drain_removals(settings: Settings, storage: SupabaseStorage, items: list[tuple[str, str]] | None = None) -> None:
    assert settings.database_url
    with psycopg.connect(settings.database_url, connect_timeout=8, prepare_threshold=None) as conn:
        if items is None:
            items = conn.execute("""select bucket,object_key from app_private.object_removals
                order by created_at limit 50 for update skip locked""").fetchall()
        for bucket, key in items:
            try:
                storage.remove_committed(bucket, key)
            except AppError:
                continue
            conn.execute("delete from app_private.object_removals where bucket=%s and object_key=%s", (bucket, key))


async def webhook_workspace(request: Request) -> UUID | None:
    if "provider" not in request.path_params or "/billing/webhooks/" not in request.url.path:
        return None
    if request.path_params["provider"] != "sandbox" or request.app.state.settings.billing_provider != "sandbox":
        raise AppError(status_code=404, code="NOT_FOUND", message="Billing provider unavailable.")
    body = bytearray()
    async for block in request.stream():
        if len(body) + len(block) > 65536:
            raise AppError(status_code=413, code="TOO_LARGE", message="Event too large.")
        body.extend(block)
    raw = bytes(body)
    if not request.app.state.billing_adapter.verify_webhook_signature(raw, request.headers.get("x-billing-signature")):
        raise AppError(status_code=401, code="INVALID_WEBHOOK_SIGNATURE", message="Invalid signature.")
    try:
        request.state.verified_event = raw
        return UUID(str(json.loads(raw)["workspace_id"]))
    except (ValueError, TypeError, KeyError) as exc:
        raise AppError(status_code=400, code="INVALID_WEBHOOK_PAYLOAD", message="Invalid event.") from exc


def bind_services(request: Request, event: UUID | None = Depends(webhook_workspace)) -> Iterator[None]:
    app = request.app.state
    request.state.services = app
    path = request.url.path.split("/api/v1", 1)[-1]
    if app.durable and path in ("/storage/upload", "/storage/download"):
        raise AppError(status_code=403, code="SESSION_REQUIRED", message="Session required.")
    if event is not None and app.durable and not app.settings.billing_webhook_secret:
        raise AppError(status_code=503, code="BILLING_DISABLED", message="Webhook processing is disabled.")
    if (
        app.durable
        and app.settings.app_env != "test"
        and (not app.settings.gemini_api_key or app.settings.embedding_profile != "e002_gemini")
        and request.method == "POST"
        and path.endswith(("/messages", "/stream", "/complete", "/retry", "/generate"))
    ):
        raise AppError(status_code=503, code="AI_UNAVAILABLE", message="Configure a compatible AI provider.")
    if not app.durable or path in PUBLIC:
        yield
        return
    user = None
    token = None
    try:
        if event is None:
            scheme, _, token = request.headers.get("Authorization", "").partition(" ")
            if scheme.lower() != "bearer" or not token:
                raise AppError(status_code=401, code="UNAUTHENTICATED", message="Sign in required.")
            claims = app.jwt_verifier.verify(token.strip())
            request.state.claims = claims
            user = claims.user_id
            if request.method == "POST" and any(s in path for s in ("/messages", "/generate", "/uploads", "/retry")):
                check_limit(app.settings.database_url, f"work:{user}", 60, 60)
        with transaction(
            app.settings,
            user=user,
            workspace=event,
            token=token,
            admin=path.startswith("/admin/"),
            content=path.endswith(("/text", "/generate", "/messages", "/stream")),
            vectors=request.method == "POST" and path.endswith(("/messages", "/stream")),
            write=request.method not in ("GET", "HEAD"),
        ) as state:
            request.state.services = state
            yield
    except psycopg.Error as exc:
        raise AppError(
            status_code=503, code="DATABASE_UNAVAILABLE", message="Database operation failed. Retry later."
        ) from exc
