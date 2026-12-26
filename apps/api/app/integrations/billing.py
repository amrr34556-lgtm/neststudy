"""Provider-agnostic billing adapter with verified HMAC webhook signature checking (Phase 8)."""

from __future__ import annotations

import hashlib
import hmac
import time
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta


@dataclass
class SubscriptionRecord:
    workspace_id: uuid.UUID
    plan_code: str
    interval: str  # month | year
    provider: str
    provider_subscription_id: str | None
    status: str  # free | active | past_due | canceled | expired
    current_period_start: datetime
    current_period_end: datetime
    cancel_at_period_end: bool
    last_event_timestamp: int = 0


@dataclass
class InvoiceRecord:
    id: str
    workspace_id: uuid.UUID
    currency: str
    amount_minor: int
    status: str
    issued_at: datetime
    hosted_receipt_ref: str | None = None


class SandboxBillingAdapter:
    """Sandbox billing adapter enforcing HMAC webhook verification and out-of-order reconciliation."""

    def __init__(self, webhook_secret: str = "sandbox-webhook-signing-secret") -> None:
        self._webhook_secret = webhook_secret.encode("utf-8")
        self._subscriptions: dict[uuid.UUID, SubscriptionRecord] = {}
        self._processed_events: set[tuple[str, str]] = set()
        self._invoices: dict[uuid.UUID, list[InvoiceRecord]] = {}

    def sign_webhook_payload(self, raw_body: bytes, timestamp: int | None = None) -> str:
        ts = timestamp or int(time.time())
        signed = f"{ts}.".encode() + raw_body
        sig = hmac.new(self._webhook_secret, signed, hashlib.sha256).hexdigest()
        return f"t={ts},v1={sig}"

    def verify_webhook_signature(
        self, raw_body: bytes, signature_header: str | None, *, tolerance_seconds: int = 300
    ) -> bool:
        if not signature_header:
            return False
        parts = dict(item.split("=", 1) for item in signature_header.split(",") if "=" in item)
        ts_str = parts.get("t")
        sig = parts.get("v1")
        if not ts_str or not sig:
            return False
        try:
            ts = int(ts_str)
        except ValueError:
            return False
        if abs(int(time.time()) - ts) > tolerance_seconds:
            return False
        expected = hmac.new(
            self._webhook_secret, f"{ts}.".encode() + raw_body, hashlib.sha256
        ).hexdigest()
        return sig.isascii() and hmac.compare_digest(expected, sig)

    def get_subscription(self, workspace_id: uuid.UUID) -> SubscriptionRecord:
        sub = self._subscriptions.get(workspace_id)
        if sub is None:
            now = datetime.now(UTC)
            sub = SubscriptionRecord(
                workspace_id=workspace_id,
                plan_code="free",
                interval="month",
                provider="sandbox",
                provider_subscription_id=None,
                status="free",
                current_period_start=now,
                current_period_end=now + timedelta(days=30),
                cancel_at_period_end=False,
            )
            self._subscriptions[workspace_id] = sub
        return sub

    def create_checkout_session(
        self, workspace_id: uuid.UUID, plan_code: str, interval: str
    ) -> dict[str, str]:
        session_id = f"cs_sandbox_{uuid.uuid4().hex[:12]}"
        return {
            "session_id": session_id,
            "checkout_url": f"/app/billing?checkout=pending&session={session_id}&plan={plan_code}&interval={interval}",
            "provider": "sandbox",
            "status": "pending_webhook_verification",
        }

    def create_portal_session(self, workspace_id: uuid.UUID) -> dict[str, str]:
        return {
            "portal_url": f"/app/billing?portal=sandbox&workspace={workspace_id}",
            "provider": "sandbox",
        }

    def record_event_if_new(self, provider: str, event_id: str) -> bool:
        key = (provider, event_id)
        if key in self._processed_events:
            return False
        self._processed_events.add(key)
        return True

    def apply_verified_event(
        self,
        *,
        workspace_id: uuid.UUID,
        event_type: str,
        plan_code: str,
        interval: str,
        event_timestamp: int,
        amount_minor: int = 0,
        cancel_at_period_end: bool = False,
    ) -> tuple[SubscriptionRecord, bool]:
        """Reconcile subscription state; ignores stale out-of-order events."""
        sub = self.get_subscription(workspace_id)
        if event_timestamp < sub.last_event_timestamp:
            return sub, False  # Ignore stale out-of-order event

        now = datetime.now(UTC)
        sub.last_event_timestamp = event_timestamp
        if event_type in {"subscription.activated", "subscription.renewed", "subscription.updated"}:
            sub.plan_code = plan_code
            sub.interval = interval
            sub.status = "active"
            sub.cancel_at_period_end = cancel_at_period_end
            sub.provider_subscription_id = sub.provider_subscription_id or f"sub_sbx_{uuid.uuid4().hex[:10]}"
            sub.current_period_start = now
            sub.current_period_end = now + timedelta(days=365 if interval == "year" else 30)
            if amount_minor > 0:
                self._invoices.setdefault(workspace_id, []).append(
                    InvoiceRecord(
                        id=f"inv_sbx_{uuid.uuid4().hex[:10]}",
                        workspace_id=workspace_id,
                        currency="USD",
                        amount_minor=amount_minor,
                        status="paid",
                        issued_at=now,
                    )
                )
        elif event_type == "subscription.payment_failed":
            sub.status = "past_due"
        elif event_type == "subscription.canceled":
            if cancel_at_period_end:
                sub.cancel_at_period_end = True
            else:
                sub.status = "canceled"
                sub.plan_code = "free"
                sub.cancel_at_period_end = False

        return sub, True

    def list_invoices(self, workspace_id: uuid.UUID) -> list[InvoiceRecord]:
        return list(self._invoices.get(workspace_id, []))

    def list_all_subscriptions(self) -> list[SubscriptionRecord]:
        return list(self._subscriptions.values())
