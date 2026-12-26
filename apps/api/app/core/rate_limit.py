"""Sliding-window rate limiter for auth and sensitive endpoints."""

from __future__ import annotations

import time
from collections import defaultdict, deque

from app.core.errors import AppError


class RateLimiter:
    """In-memory sliding-window limiter (deterministic for tests & single-node dev)."""

    def __init__(self) -> None:
        self._buckets: dict[str, deque[float]] = defaultdict(deque)

    def check(self, key: str, *, limit: int, window_seconds: int) -> None:
        now = time.monotonic()
        cutoff = now - window_seconds
        bucket = self._buckets[key]
        while bucket and bucket[0] <= cutoff:
            bucket.popleft()
        if len(bucket) >= limit:
            raise AppError(
                status_code=429,
                code="RATE_LIMITED",
                message="Too many requests. Please wait before trying again.",
            )
        bucket.append(now)

    def reset(self) -> None:
        self._buckets.clear()
