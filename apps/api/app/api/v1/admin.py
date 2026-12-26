"""Phase 9 Role-Restricted Admin Console APIs and Append-Only Audit Log (/api/v1/admin)."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Literal

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, ConfigDict, Field

from app.auth.dependencies import (
    AuthenticatedContext,
    get_repository,
    require_platform_admin,
)
from app.core.config import Settings
from app.core.errors import AppError
from app.db.models import AccountStatus
from app.db.repository import StudyNestRepository
from app.integrations.billing import SandboxBillingAdapter
from app.integrations.storage import StorageAdapter
from app.rag.embeddings import EmbeddingProvider
from app.services.ingestion import run_ingestion_job
from app.services.quotas import QuotaService

admin_router = APIRouter(prefix="/admin", tags=["admin"])


@dataclass(frozen=True)
class AuditLogEntry:
    id: uuid.UUID
    actor_user_id: uuid.UUID
    actor_role: str
    action: str
    resource_type: str
    resource_id: str | None
    reason: str | None
    result: str
    request_id: str
    metadata_safe: dict[str, object]
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))


@dataclass
class PlatformSettingsState:
    ai_primary_provider: Literal["openai", "gemini", "mock"] = "openai"
    ai_fallback_provider: Literal["openai", "gemini", "none"] = "gemini"
    ai_monthly_cost_cap_usd: float = 50.0
    allow_new_signups: bool = True
    config_version: int = 1


class AdminAuditStore:
    """Append-only administrative audit log and validated platform settings."""

    def __init__(self) -> None:
        self._entries: list[AuditLogEntry] = []
        self.settings = PlatformSettingsState()

    def record(
        self,
        *,
        actor_user_id: uuid.UUID,
        actor_role: str,
        action: str,
        resource_type: str,
        resource_id: str | None,
        reason: str | None,
        result: str,
        request_id: str,
        metadata_safe: dict[str, object] | None = None,
    ) -> AuditLogEntry:
        entry = AuditLogEntry(
            id=uuid.uuid4(),
            actor_user_id=actor_user_id,
            actor_role=actor_role,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            reason=reason,
            result=result,
            request_id=request_id,
            metadata_safe=metadata_safe or {},
        )
        self._entries.append(entry)
        return entry

    def list_entries(self, limit: int = 50) -> list[AuditLogEntry]:
        return list(reversed(self._entries[-limit:]))


def get_audit_store(request: Request) -> AdminAuditStore:
    store: AdminAuditStore = request.state.services.admin_audit_store
    return store


class UpdateUserStatusRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    account_status: Literal["active", "suspended"]
    reason: str = Field(min_length=5, max_length=300)


class UpdatePlatformSettingsRequest(BaseModel):
    """Strictly allowlisted non-secret configuration; never accepts API keys."""

    model_config = ConfigDict(extra="forbid")
    ai_primary_provider: Literal["openai", "gemini", "mock"] | None = None
    ai_fallback_provider: Literal["openai", "gemini", "none"] | None = None
    ai_monthly_cost_cap_usd: float | None = Field(default=None, ge=0.0, le=100_000.0)
    allow_new_signups: bool | None = None
    reason: str = Field(min_length=5, max_length=300)


def _req_id(request: Request) -> str:
    return str(getattr(request.state, "request_id", "unknown"))


@admin_router.get("/overview")
async def admin_overview(
    request: Request,
    _ctx: AuthenticatedContext = Depends(require_platform_admin),
    repo: StudyNestRepository = Depends(get_repository),
    audit: AdminAuditStore = Depends(get_audit_store),
) -> dict[str, object]:
    """Aggregated operational counts derived strictly from real stored state."""
    billing: SandboxBillingAdapter = request.state.services.billing_adapter
    profiles = repo.list_all_profiles()
    docs = repo.list_all_active_documents()
    jobs = repo.list_all_jobs()
    subs = billing.list_all_subscriptions()

    return {
        "window": "all_time_live_state",
        "users_total": len(profiles),
        "users_suspended": sum(1 for p in profiles if p.account_status == "suspended"),
        "workspaces_total": repo.count_workspaces(),
        "documents_total": len(docs),
        "documents_ready": sum(1 for d in docs if d.status == "ready"),
        "documents_failed": sum(1 for d in docs if d.status == "failed"),
        "jobs_failed": sum(1 for j in jobs if j.status == "failed"),
        "paid_subscriptions_active": sum(1 for s in subs if s.status == "active" and s.plan_code != "free"),
        "audit_events_count": len(audit._entries),
    }


@admin_router.get("/users")
async def admin_list_users(
    request: Request,
    search: str | None = Query(default=None, max_length=120),
    status_filter: AccountStatus | None = Query(default=None, alias="status"),
    _ctx: AuthenticatedContext = Depends(require_platform_admin),
    repo: StudyNestRepository = Depends(get_repository),
) -> list[dict[str, object]]:
    """Metadata-only user listing (no private study materials)."""
    quotas: QuotaService = request.state.services.quota_service
    items: list[dict[str, object]] = []
    for p in repo.list_all_profiles():
        if status_filter and p.account_status != status_filter:
            continue
        if search and search.strip():
            q = search.strip().lower()
            if q not in p.display_name.lower() and q not in str(p.user_id):
                continue
        ws_id = repo.get_workspace_id_for_user(p.user_id)
        items.append(
            {
                "user_id": str(p.user_id),
                "display_name": p.display_name or "(unnamed)",
                "account_status": p.account_status,
                "timezone": p.timezone,
                "plan_code": quotas.get_plan_code(ws_id) if ws_id else "free",
                "created_at": p.created_at.isoformat(),
            }
        )
    return items


@admin_router.post("/users/{user_id}/status")
async def admin_update_user_status(
    user_id: uuid.UUID,
    body: UpdateUserStatusRequest,
    request: Request,
    ctx: AuthenticatedContext = Depends(require_platform_admin),
    repo: StudyNestRepository = Depends(get_repository),
    audit: AdminAuditStore = Depends(get_audit_store),
) -> dict[str, object]:
    if user_id == ctx.claims.user_id and body.account_status == "suspended":
        raise AppError(
            status_code=400,
            code="SELF_SUSPEND_FORBIDDEN",
            message="Administrators cannot suspend their own active account.",
        )
    existing = repo.get_profile(user_id)
    if existing is None:
        raise AppError(status_code=404, code="NOT_FOUND", message="User not found.")

    if repo.get_platform_admin(user_id) and ctx.admin_role != "super_admin":
        raise AppError(status_code=403, code="ADMIN_REQUIRED", message="Super administrator required.")
    prev_status = existing.account_status
    updated = repo.set_account_status_server_only(user_id, body.account_status)
    entry = audit.record(
        actor_user_id=ctx.claims.user_id,
        actor_role=ctx.admin_role or "admin",
        action="user.status_updated",
        resource_type="profile",
        resource_id=str(user_id),
        reason=body.reason.strip(),
        result="ok",
        request_id=_req_id(request),
        metadata_safe={"previous_status": prev_status, "new_status": updated.account_status},
    )
    return {
        "user_id": str(updated.user_id),
        "account_status": updated.account_status,
        "audit_id": str(entry.id),
    }


@admin_router.get("/documents")
async def admin_list_documents_metadata(
    _ctx: AuthenticatedContext = Depends(require_platform_admin),
    repo: StudyNestRepository = Depends(get_repository),
) -> list[dict[str, object]]:
    """Metadata-only document and job health view (NEVER exposes extracted text or signed URLs)."""
    result: list[dict[str, object]] = []
    for doc in repo.list_all_active_documents():
        rev = repo.get_latest_revision(doc.workspace_id, doc.id)
        jobs = repo.list_document_jobs(doc.workspace_id, doc.id)
        latest_job = jobs[0] if jobs else None
        result.append(
            {
                "document_id": str(doc.id),
                "workspace_id": str(doc.workspace_id),
                "source_kind": doc.source_kind,
                "status": doc.status,
                "file_bytes": rev.file_bytes if rev else None,
                "page_count": rev.page_count if rev else None,
                "failed_reason_code": rev.failed_reason_code if rev else None,
                "latest_job_id": str(latest_job.id) if latest_job else None,
                "latest_job_status": latest_job.status if latest_job else None,
                "updated_at": doc.updated_at.isoformat(),
            }
        )
    return result


@admin_router.post("/jobs/{job_id}/retry")
def admin_retry_job(
    job_id: uuid.UUID,
    request: Request,
    reason: str = Query(default="Operator retry of failed ingestion job", min_length=5, max_length=200),
    ctx: AuthenticatedContext = Depends(require_platform_admin),
    repo: StudyNestRepository = Depends(get_repository),
    audit: AdminAuditStore = Depends(get_audit_store),
) -> dict[str, object]:
    job = repo.get_job_by_id_admin(job_id)
    if job is None:
        raise AppError(status_code=404, code="NOT_FOUND", message="Job not found.")
    retried = repo.create_retry_job(job.workspace_id, job_id)
    settings: Settings = request.app.state.settings
    if request.app.state.durable and not settings.supabase_service_role_key:
        raise AppError(status_code=503, code="STORAGE_CONFIG", message="Admin retry requires server storage.")
    storage: StorageAdapter = request.state.services.storage
    embedder: EmbeddingProvider = request.app.state.embedder
    updated = run_ingestion_job(
        repo=repo,
        storage=storage,
        embedder=embedder,
        workspace_id=job.workspace_id,
        job_id=retried.id,
        profile_key=settings.embedding_profile,
    )
    entry = audit.record(
        actor_user_id=ctx.claims.user_id,
        actor_role=ctx.admin_role or "admin",
        action="job.retried",
        resource_type="ingestion_job",
        resource_id=str(updated.id),
        reason=reason,
        result=updated.status,
        request_id=_req_id(request),
        metadata_safe={"attempt_count": updated.attempt_count},
    )
    return {"job_id": str(updated.id), "status": updated.status, "audit_id": str(entry.id)}


@admin_router.get("/subscriptions")
async def admin_list_subscriptions(
    request: Request,
    _ctx: AuthenticatedContext = Depends(require_platform_admin),
) -> list[dict[str, object]]:
    billing: SandboxBillingAdapter = request.state.services.billing_adapter
    return [
        {
            "workspace_id": str(s.workspace_id),
            "plan_code": s.plan_code,
            "interval": s.interval,
            "provider": s.provider,
            "status": s.status,
            "cancel_at_period_end": s.cancel_at_period_end,
            "current_period_end": s.current_period_end.isoformat(),
        }
        for s in billing.list_all_subscriptions()
    ]


@admin_router.post("/billing/{workspace_id}/reconcile")
async def admin_reconcile_billing(
    workspace_id: uuid.UUID,
    request: Request,
    ctx: AuthenticatedContext = Depends(require_platform_admin),
    audit: AdminAuditStore = Depends(get_audit_store),
) -> dict[str, object]:
    billing: SandboxBillingAdapter = request.state.services.billing_adapter
    quotas: QuotaService = request.state.services.quota_service
    if request.app.state.durable and workspace_id not in request.state.services.repository._workspaces:
        raise AppError(status_code=404, code="NOT_FOUND", message="Workspace unavailable.")
    sub = billing.get_subscription(workspace_id)
    effective = sub.plan_code if sub.status in {"active", "trialing"} else "free"
    quotas.set_plan_code(workspace_id, effective)
    entry = audit.record(
        actor_user_id=ctx.claims.user_id,
        actor_role=ctx.admin_role or "admin",
        action="billing.reconciled",
        resource_type="workspace_entitlement",
        resource_id=str(workspace_id),
        reason="Admin subscription entitlement reconciliation",
        result="ok",
        request_id=_req_id(request),
        metadata_safe={"effective_plan": effective, "subscription_status": sub.status},
    )
    return {"workspace_id": str(workspace_id), "effective_plan": effective, "audit_id": str(entry.id)}


@admin_router.get("/settings")
async def admin_get_settings(
    request: Request,
    _ctx: AuthenticatedContext = Depends(require_platform_admin),
    audit: AdminAuditStore = Depends(get_audit_store),
) -> dict[str, object]:
    app_settings: Settings = request.app.state.settings
    s = audit.settings
    return {
        "ai_primary_provider": s.ai_primary_provider,
        "ai_fallback_provider": s.ai_fallback_provider,
        "ai_monthly_cost_cap_usd": s.ai_monthly_cost_cap_usd,
        "allow_new_signups": s.allow_new_signups,
        "config_version": s.config_version,
        "openai_key_configured": bool(app_settings.openai_api_key),
        "gemini_key_configured": bool(app_settings.gemini_api_key),
        "billing_provider": app_settings.billing_provider,
        "cost_estimate_disclaimer": "Provider cost figures are estimates until verified against vendor invoices.",
    }


@admin_router.patch("/settings")
async def admin_update_settings(
    body: UpdatePlatformSettingsRequest,
    request: Request,
    ctx: AuthenticatedContext = Depends(require_platform_admin),
    audit: AdminAuditStore = Depends(get_audit_store),
) -> dict[str, object]:
    s = audit.settings
    before = {
        "ai_primary_provider": s.ai_primary_provider,
        "ai_fallback_provider": s.ai_fallback_provider,
        "ai_monthly_cost_cap_usd": s.ai_monthly_cost_cap_usd,
        "allow_new_signups": s.allow_new_signups,
    }
    if body.ai_primary_provider is not None:
        s.ai_primary_provider = body.ai_primary_provider
    if body.ai_fallback_provider is not None:
        s.ai_fallback_provider = body.ai_fallback_provider
    if body.ai_monthly_cost_cap_usd is not None:
        s.ai_monthly_cost_cap_usd = body.ai_monthly_cost_cap_usd
    if body.allow_new_signups is not None:
        s.allow_new_signups = body.allow_new_signups
    s.config_version += 1

    after = {
        "ai_primary_provider": s.ai_primary_provider,
        "ai_fallback_provider": s.ai_fallback_provider,
        "ai_monthly_cost_cap_usd": s.ai_monthly_cost_cap_usd,
        "allow_new_signups": s.allow_new_signups,
    }
    entry = audit.record(
        actor_user_id=ctx.claims.user_id,
        actor_role=ctx.admin_role or "admin",
        action="platform.settings_updated",
        resource_type="platform_settings",
        resource_id=f"v{s.config_version}",
        reason=body.reason.strip(),
        result="ok",
        request_id=_req_id(request),
        metadata_safe={"before": before, "after": after},
    )
    return {"config_version": s.config_version, "settings": after, "audit_id": str(entry.id)}


@admin_router.get("/audit")
async def admin_list_audit_logs(
    limit: int = Query(default=50, ge=1, le=200),
    _ctx: AuthenticatedContext = Depends(require_platform_admin),
    audit: AdminAuditStore = Depends(get_audit_store),
) -> list[dict[str, object]]:
    return [
        {
            "id": str(e.id),
            "actor_user_id": str(e.actor_user_id),
            "actor_role": e.actor_role,
            "action": e.action,
            "resource_type": e.resource_type,
            "resource_id": e.resource_id,
            "reason": e.reason,
            "result": e.result,
            "request_id": e.request_id,
            "metadata_safe": e.metadata_safe,
            "created_at": e.created_at.isoformat(),
        }
        for e in audit.list_entries(limit=limit)
    ]
