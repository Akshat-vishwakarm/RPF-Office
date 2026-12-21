"""Thread-safe in-memory sliding-window rate limiter for sensitive endpoints."""

import threading
import time
from collections import defaultdict, deque
from typing import Deque, Dict

from fastapi import HTTPException, Request, status


class SlidingWindowRateLimiter:
    """Per-key sliding-window rate limiter."""

    def __init__(self, max_attempts: int, window_seconds: int) -> None:
        self.max_attempts = max_attempts
        self.window_seconds = window_seconds
        self._hits: Dict[str, Deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def check_and_record(self, key: str) -> None:
        """Raise 429 Too Many Requests if key exceeded attempts within window."""
        now = time.monotonic()
        cutoff = now - self.window_seconds
        with self._lock:
            dq = self._hits[key]
            while dq and dq[0] <= cutoff:
                dq.popleft()
            if len(dq) >= self.max_attempts:
                retry_after = max(1, int(dq[0] + self.window_seconds - now))
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Too many requests. Please wait before retrying.",
                    headers={"Retry-After": str(retry_after)},
                )
            dq.append(now)

    def clear(self, key: str | None = None) -> None:
        """Reset rate-limit state (useful on successful login or test isolation)."""
        with self._lock:
            if key is None:
                self._hits.clear()
            else:
                self._hits.pop(key, None)


def client_ip_from_request(request: Request) -> str:
    """Extract client IP address safely."""
    if request.client and request.client.host:
        return request.client.host
    return "unknown"
