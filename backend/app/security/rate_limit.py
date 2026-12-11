"""Small in-memory sliding-window rate limiter (per client IP and route group).

Good enough for a single-process deployment. For multi-instance production put a
shared limiter (e.g. Redis or the reverse proxy) in front.
"""
from __future__ import annotations

import time
from collections import defaultdict, deque

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

from app.core.config import get_settings


class RateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(self, app):
        super().__init__(app)
        self.hits: dict[str, deque[float]] = defaultdict(deque)

    async def dispatch(self, request: Request, call_next):
        s = get_settings()
        if s.environment == "test" or request.url.path in ("/health", "/api/health"):
            return await call_next(request)
        ip = request.client.host if request.client else "unknown"
        is_auth = request.url.path.startswith("/api/auth/")
        limit = s.auth_rate_limit_per_minute if is_auth else s.rate_limit_per_minute
        key = f"{ip}:{'auth' if is_auth else 'api'}"
        now = time.monotonic()
        q = self.hits[key]
        while q and now - q[0] > 60:
            q.popleft()
        if len(q) >= limit:
            return JSONResponse(
                status_code=429,
                content={"detail": {"code": "rate_limited", "message": "Too many requests. Please wait a minute and try again.", "retryable": True}},
            )
        q.append(now)
        return await call_next(request)
