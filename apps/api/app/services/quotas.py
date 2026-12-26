"""Atomic quota reservation, commit, release, and plan entitlement service (Phase 8)."""

from __future__ import annotations

import threading
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from app.core.errors import AppError

PLAN_LIMITS: dict[str, dict[str, int]] = {
    "free": {
        "subjects": 2,
        "documents": 5,
        "ai_questions_monthly": 25,
        "storage_bytes": 50 * 1024 * 1024,
    },
    "plus": {
        "subjects": 15,
        "documents": 100,
        "ai_questions_monthly": 500,
        "storage_bytes": 1024 * 1024 * 1024,
    },
    "pro": {
        "subjects": 50,
        "documents": 500,
        "ai_questions_monthly": 2000,
        "storage_bytes": 5 * 1024 * 1024 * 1024,
    },
}


@dataclass
class QuotaBucket:
    workspace_id: uuid.UUID
    metric: str
    period_start: datetime
    period_end: datetime
    limit_value: int
    consumed: int = 0
    reserved: int = 0


@dataclass
class QuotaReservation:
    operation_id: str
    workspace_id: uuid.UUID
    metric: str
    amount: int
    status: str = "reserved"  # reserved | committed | released


class QuotaService:
    """Thread-safe atomic quota reserve/commit/release engine with idempotency."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._workspace_plans: dict[uuid.UUID, str] = {}
        self._buckets: dict[tuple[uuid.UUID, str], QuotaBucket] = {}
        self._reservations: dict[tuple[uuid.UUID, str], QuotaReservation] = {}

    def get_plan_code(self, workspace_id: uuid.UUID) -> str:
        return self._workspace_plans.get(workspace_id, "free")

    def set_plan_code(self, workspace_id: uuid.UUID, plan_code: str) -> None:
        with self._lock:
            self._workspace_plans[workspace_id] = plan_code
            limits = PLAN_LIMITS.get(plan_code, PLAN_LIMITS["free"])
            for metric, limit_val in limits.items():
                key = (workspace_id, metric)
                if key in self._buckets:
                    self._buckets[key].limit_value = limit_val

    def get_or_create_bucket(self, workspace_id: uuid.UUID, metric: str) -> QuotaBucket:
        key = (workspace_id, metric)
        bucket = self._buckets.get(key)
        now = datetime.now(UTC)
        if bucket is None or (metric.endswith("_monthly") and bucket.period_end <= now):
            plan_code = self.get_plan_code(workspace_id)
            limit_val = PLAN_LIMITS.get(plan_code, PLAN_LIMITS["free"]).get(metric, 25)
            month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
            month_end = (month_start + timedelta(days=32)).replace(day=1)
            bucket = QuotaBucket(
                workspace_id=workspace_id,
                metric=metric,
                period_start=month_start,
                period_end=month_end,
                limit_value=limit_val,
            )
            self._buckets[key] = bucket
        return bucket

    def reserve(
        self,
        *,
        workspace_id: uuid.UUID,
        metric: str,
        amount: int,
        operation_id: str,
    ) -> QuotaReservation:
        with self._lock:
            res_key = (workspace_id, operation_id)
            existing = self._reservations.get(res_key)
            if existing is not None and existing.status != "released":
                return existing

            bucket = self.get_or_create_bucket(workspace_id, metric)
            if bucket.consumed + bucket.reserved + amount > bucket.limit_value:
                raise AppError(
                    status_code=429,
                    code="QUOTA_EXCEEDED",
                    message=(
                        f"Plan limit reached for {metric} "
                        f"({bucket.consumed}/{bucket.limit_value}). Upgrade or wait for reset."
                    ),
                )

            bucket.reserved += amount
            reservation = QuotaReservation(
                operation_id=operation_id,
                workspace_id=workspace_id,
                metric=metric,
                amount=amount,
                status="reserved",
            )
            self._reservations[res_key] = reservation
            return reservation

    def commit(self, workspace_id: uuid.UUID, operation_id: str, actual_amount: int | None = None) -> None:
        with self._lock:
            res = self._reservations.get((workspace_id, operation_id))
            if res is None or res.status != "reserved":
                return
            bucket = self.get_or_create_bucket(workspace_id, res.metric)
            used = res.amount if actual_amount is None else min(actual_amount, res.amount)
            bucket.reserved = max(0, bucket.reserved - res.amount)
            bucket.consumed += used
            res.status = "committed"

    def release(self, workspace_id: uuid.UUID, operation_id: str) -> None:
        with self._lock:
            res = self._reservations.get((workspace_id, operation_id))
            if res is None or res.status != "reserved":
                return
            bucket = self.get_or_create_bucket(workspace_id, res.metric)
            bucket.reserved = max(0, bucket.reserved - res.amount)
            res.status = "released"

    def get_usage_snapshot(self, workspace_id: uuid.UUID) -> list[dict[str, object]]:
        with self._lock:
            plan_code = self.get_plan_code(workspace_id)
            limits = PLAN_LIMITS.get(plan_code, PLAN_LIMITS["free"])
            result: list[dict[str, object]] = []
            for metric in limits:
                b = self.get_or_create_bucket(workspace_id, metric)
                result.append(
                    {
                        "metric": b.metric,
                        "consumed": b.consumed,
                        "reserved": b.reserved,
                        "limit": b.limit_value,
                        "period_start": b.period_start.isoformat(),
                        "period_end": b.period_end.isoformat(),
                    }
                )
            return result
