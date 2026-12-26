"""Phase 8 Billing, Subscriptions, Verified Webhooks, and Quota Usage APIs (/api/v1)."""

from __future__ import annotations

import json
import uuid
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, ConfigDict

from app.auth.dependencies import (
    AuthenticatedContext,
    assert_workspace_access,
    get_authenticated_context,
    get_repository,
)
from app.core.errors import AppError
from app.db.repository import StudyNestRepository
from app.integrations.billing import SandboxBillingAdapter
from app.services.quotas import PLAN_LIMITS, QuotaService

billing_router = APIRouter(tags=["billing"])


def get_billing_adapter(request: Request) -> SandboxBillingAdapter:
    adapter: SandboxBillingAdapter = request.state.services.billing_adapter
    return adapter


def get_quota_service(request: Request) -> QuotaService:
    quotas: QuotaService = request.state.services.quota_service
    return quotas


class CheckoutRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    plan_code: Literal["plus", "pro"]
    interval: Literal["month", "year"] = "month"


class SubscriptionOut(BaseModel):
    workspace_id: uuid.UUID
    plan_code: str
    interval: str
    provider: str
    status: str
    current_period_start: datetime
    current_period_end: datetime
    cancel_at_period_end: bool


@billing_router.get("/plans")
async def list_plans() -> dict[str, object]:
    """Configurable server-side plan catalog (sandbox placeholder pricing)."""
    return {
        "sandbox_placeholder": True,
        "plans": [
            {
                "code": "free",
                "name": "Free",
                "monthly_amount_minor": 0,
                "yearly_amount_minor": 0,
                "currency": "USD",
                "limits": PLAN_LIMITS["free"],
            },
            {
                "code": "plus",
                "name": "Student Plus",
                "monthly_amount_minor": 900,
                "yearly_amount_minor": 8400,
                "currency": "USD",
                "limits": PLAN_LIMITS["plus"],
            },
            {
                "code": "pro",
                "name": "Study Pro",
                "monthly_amount_minor": 1900,
                "yearly_amount_minor": 18000,
                "currency": "USD",
                "limits": PLAN_LIMITS["pro"],
            },
        ],
    }


@billing_router.get(
    "/workspaces/{workspace_id}/billing/subscription",
    response_model=SubscriptionOut,
)
async def get_subscription(
    workspace_id: uuid.UUID,
    ctx: AuthenticatedContext = Depends(get_authenticated_context),
    repo: StudyNestRepository = Depends(get_repository),
    billing: SandboxBillingAdapter = Depends(get_billing_adapter),
) -> SubscriptionOut:
    assert_workspace_access(repo, workspace_id, ctx.claims.user_id)
    sub = billing.get_subscription(workspace_id)
    return SubscriptionOut(
        workspace_id=sub.workspace_id,
        plan_code=sub.plan_code,
        interval=sub.interval,
        provider=sub.provider,
        status=sub.status,
        current_period_start=sub.current_period_start,
        current_period_end=sub.current_period_end,
        cancel_at_period_end=sub.cancel_at_period_end,
    )


@billing_router.get("/workspaces/{workspace_id}/billing/usage")
async def get_usage(
    workspace_id: uuid.UUID,
    ctx: AuthenticatedContext = Depends(get_authenticated_context),
    repo: StudyNestRepository = Depends(get_repository),
    quotas: QuotaService = Depends(get_quota_service),
) -> dict[str, object]:
    assert_workspace_access(repo, workspace_id, ctx.claims.user_id)
    return {
        "workspace_id": str(workspace_id),
        "plan_code": quotas.get_plan_code(workspace_id),
        "buckets": quotas.get_usage_snapshot(workspace_id),
    }


@billing_router.get("/workspaces/{workspace_id}/billing/invoices")
async def list_invoices(
    workspace_id: uuid.UUID,
    ctx: AuthenticatedContext = Depends(get_authenticated_context),
    repo: StudyNestRepository = Depends(get_repository),
    billing: SandboxBillingAdapter = Depends(get_billing_adapter),
) -> list[dict[str, object]]:
    assert_workspace_access(repo, workspace_id, ctx.claims.user_id)
    return [
        {
            "id": inv.id,
            "currency": inv.currency,
            "amount_minor": inv.amount_minor,
            "status": inv.status,
            "issued_at": inv.issued_at.isoformat(),
        }
        for inv in billing.list_invoices(workspace_id)
    ]


@billing_router.post("/workspaces/{workspace_id}/billing/checkout")
async def create_checkout(
    workspace_id: uuid.UUID,
    body: CheckoutRequest,
    ctx: AuthenticatedContext = Depends(get_authenticated_context),
    repo: StudyNestRepository = Depends(get_repository),
    billing: SandboxBillingAdapter = Depends(get_billing_adapter),
) -> dict[str, str]:
    assert_workspace_access(repo, workspace_id, ctx.claims.user_id)
    # Checkout creation NEVER grants paid entitlements directly; only verified webhooks do.
    return billing.create_checkout_session(workspace_id, body.plan_code, body.interval)


@billing_router.post("/workspaces/{workspace_id}/billing/portal")
async def create_portal(
    workspace_id: uuid.UUID,
    ctx: AuthenticatedContext = Depends(get_authenticated_context),
    repo: StudyNestRepository = Depends(get_repository),
    billing: SandboxBillingAdapter = Depends(get_billing_adapter),
) -> dict[str, str]:
    assert_workspace_access(repo, workspace_id, ctx.claims.user_id)
    return billing.create_portal_session(workspace_id)


@billing_router.post("/billing/webhooks/{provider}")
async def ingest_billing_webhook(
    provider: str,
    request: Request,
    billing: SandboxBillingAdapter = Depends(get_billing_adapter),
    quotas: QuotaService = Depends(get_quota_service),
) -> dict[str, object]:
    """Raw-body HMAC-verified webhook handler with replay/dedupe & out-of-order protection."""
    raw_body = request.state.verified_event

    try:
        payload = json.loads(raw_body.decode("utf-8"))
        if (
            not isinstance(payload.get("event_id"), str)
            or not 1 <= len(payload["event_id"]) <= 200
            or payload.get("event_type")
            not in (
                "subscription.activated",
                "subscription.renewed",
                "subscription.updated",
                "subscription.canceled",
                "subscription.payment_failed",
            )
            or payload.get("plan_code", "free") not in PLAN_LIMITS
            or payload.get("interval", "month") not in ("month", "year")
            or type(payload.get("cancel_at_period_end", False)) is not bool
            or type(payload.get("event_timestamp")) is not int
            or type(payload.get("amount_minor", 0)) is not int
            or payload.get("amount_minor", 0) < 0
        ):
            raise ValueError
        event_id = str(payload["event_id"])
        event_type = str(payload["event_type"])
        workspace_id = uuid.UUID(str(payload["workspace_id"]))
        plan_code = str(payload.get("plan_code", "free"))
        interval = str(payload.get("interval", "month"))
        event_ts = int(payload["event_timestamp"])
        amount_minor = int(payload.get("amount_minor", 0))
        cancel_at_period_end = bool(payload.get("cancel_at_period_end", False))
    except (KeyError, ValueError, TypeError) as exc:
        raise AppError(
            status_code=400,
            code="INVALID_WEBHOOK_PAYLOAD",
            message="Malformed billing webhook payload.",
        ) from exc

    if not billing.record_event_if_new(provider, event_id):
        return {"received": True, "deduplicated": True}

    sub, applied = billing.apply_verified_event(
        workspace_id=workspace_id,
        event_type=event_type,
        plan_code=plan_code,
        interval=interval,
        event_timestamp=event_ts,
        amount_minor=amount_minor,
        cancel_at_period_end=cancel_at_period_end,
    )
    if applied:
        effective_plan = sub.plan_code if sub.status in {"active", "trialing"} else "free"
        quotas.set_plan_code(workspace_id, effective_plan)

    return {
        "received": True,
        "deduplicated": False,
        "applied": applied,
        "effective_plan": quotas.get_plan_code(workspace_id),
        "subscription_status": sub.status,
    }
