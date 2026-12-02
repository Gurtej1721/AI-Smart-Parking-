"""Lightweight sliding-window rate limiter for authentication and sensitive routes."""

import time
from collections import defaultdict, deque
from threading import Lock
from typing import Deque, Dict

from fastapi import HTTPException, Request, status

from app.core.config import get_settings


class SlidingWindowRateLimiter:
    """In-memory per-client sliding-window limiter."""

    def __init__(self, max_requests: int, window_seconds: int = 60) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: Dict[str, Deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def check(self, key: str) -> None:
        now = time.monotonic()
        cutoff = now - self.window_seconds
        with self._lock:
            bucket = self._hits[key]
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= self.max_requests:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Too many requests. Please slow down and try again shortly.",
                )
            bucket.append(now)

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


_auth_limiter: SlidingWindowRateLimiter | None = None


def get_auth_rate_limiter() -> SlidingWindowRateLimiter:
    global _auth_limiter
    if _auth_limiter is None:
        settings = get_settings()
        _auth_limiter = SlidingWindowRateLimiter(
            max_requests=settings.AUTH_RATE_LIMIT_PER_MINUTE,
            window_seconds=60,
        )
    return _auth_limiter


async def enforce_auth_rate_limit(request: Request) -> None:
    """FastAPI dependency enforcing rate limit per client IP on auth endpoints."""
    settings = get_settings()
    if settings.ENVIRONMENT == "test":
        return
    client_host = request.client.host if request.client else "unknown"
    get_auth_rate_limiter().check(f"auth:{client_host}")
