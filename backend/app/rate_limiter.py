import os
import time
import asyncio
import logging
from typing import Dict, Tuple, List, Optional
from collections import defaultdict
from fastapi import Request, Response, HTTPException, status
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse
from jose import jwt

logger = logging.getLogger("nexus.rate_limiter")

# Default Rate Limits (requests per minute) configurable via env vars
RATE_LIMIT_AUTH = int(os.getenv("RATE_LIMIT_AUTH", "15"))
RATE_LIMIT_AI = int(os.getenv("RATE_LIMIT_AI", "30"))
RATE_LIMIT_UPLOADS = int(os.getenv("RATE_LIMIT_UPLOADS", "20"))
RATE_LIMIT_MAINTENANCE = int(os.getenv("RATE_LIMIT_MAINTENANCE", "5"))
RATE_LIMIT_DEFAULT = int(os.getenv("RATE_LIMIT_DEFAULT", "120"))
RATE_LIMIT_WINDOW_SECONDS = int(os.getenv("RATE_LIMIT_WINDOW_SECONDS", "60"))
RATE_LIMITING_ENABLED = os.getenv("RATE_LIMITING_ENABLED", "true").lower() in ["true", "1", "yes"]


class SlidingWindowRateLimiter:
    """
    Thread-safe in-memory sliding window rate limiter.
    Tracks timestamps of requests per client key and endpoint tier.
    """

    def __init__(self):
        # key -> list of timestamp floats
        self._records: Dict[str, List[float]] = defaultdict(list)
        self._lock = asyncio.Lock()
        self._last_cleanup = time.time()

    def _cleanup_stale(self, now: float, window: float):
        """Periodically cleans up old records to prevent unbounded memory growth."""
        if now - self._last_cleanup > 300:  # every 5 minutes
            cutoff = now - window
            keys_to_delete = []
            for k, timestamps in list(self._records.items()):
                valid = [t for t in timestamps if t > cutoff]
                if valid:
                    self._records[k] = valid
                else:
                    keys_to_delete.append(k)
            for k in keys_to_delete:
                self._records.pop(k, None)
            self._last_cleanup = now

    async def check_rate_limit(
        self,
        client_key: str,
        tier: str,
        max_requests: int,
        window_seconds: int = 60
    ) -> Tuple[bool, int, int]:
        """
        Evaluates whether a request exceeds rate limit.
        Returns: (allowed: bool, remaining_requests: int, retry_after_seconds: int)
        """
        if not RATE_LIMITING_ENABLED or max_requests <= 0:
            return True, max_requests, 0

        now = time.time()
        key = f"{tier}:{client_key}"
        cutoff = now - window_seconds

        async with self._lock:
            self._cleanup_stale(now, window_seconds)
            timestamps = self._records[key]
            # Keep only timestamps within window
            valid_timestamps = [t for t in timestamps if t > cutoff]
            self._records[key] = valid_timestamps

            if len(valid_timestamps) >= max_requests:
                oldest_in_window = valid_timestamps[0]
                retry_after = max(1, int(window_seconds - (now - oldest_in_window)))
                return False, 0, retry_after

            valid_timestamps.append(now)
            remaining = max(0, max_requests - len(valid_timestamps))
            return True, remaining, 0

    def reset(self):
        """Resets the rate limiter records (useful for test isolation)."""
        self._records.clear()


limiter = SlidingWindowRateLimiter()


def get_client_identifier(request: Request) -> str:
    """
    Distinguishes authenticated user from anonymous client IP.
    Priority 1: Bearer JWT user_id or subject from Authorization header.
    Priority 2: X-Forwarded-For or X-Real-IP client IP.
    Priority 3: direct request.client.host.
    """
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        token = auth_header.split(" ", 1)[1].strip()
        try:
            from app.services.auth_service import get_secret_key, ALGORITHM
            payload = jwt.decode(token, get_secret_key(), algorithms=[ALGORITHM], options={"verify_exp": False})
            user_id = payload.get("user_id") or payload.get("sub")
            if user_id:
                return f"user:{user_id}"
        except Exception:
            pass

    # Fallback to IP address
    forwarded_for = request.headers.get("X-Forwarded-For")
    if forwarded_for:
        client_ip = forwarded_for.split(",")[0].strip()
        return f"ip:{client_ip}"

    real_ip = request.headers.get("X-Real-IP")
    if real_ip:
        return f"ip:{real_ip.strip()}"

    client_host = request.client.host if request.client else "127.0.0.1"
    return f"ip:{client_host}"


def resolve_endpoint_tier(path: str) -> Tuple[str, int]:
    """
    Maps an API endpoint path to its rate-limit tier and request limit.
    """
    normalized = path.rstrip("/").lower()

    # Maintenance & background trigger endpoints
    if "/api/tasks/run-daily-maintenance" in normalized or "/recalculate-score" in normalized:
        return "maintenance", RATE_LIMIT_MAINTENANCE

    # Auth & security endpoints
    if "/api/auth/login" in normalized or "/api/auth/register" in normalized:
        return "auth", RATE_LIMIT_AUTH

    # Expensive AI / Transcription / Call Analysis endpoints
    if (
        "/api/ai" in normalized or
        "/api/calls/upload" in normalized or
        "/analyze" in normalized or
        "/api/email/sync" in normalized or
        "/api/follow-up/recommend" in normalized
    ):
        return "ai", RATE_LIMIT_AI

    # File uploads
    if "/api/uploads" in normalized or "/files" in normalized:
        return "uploads", RATE_LIMIT_UPLOADS

    # Default general API endpoints
    return "default", RATE_LIMIT_DEFAULT


class RateLimitMiddleware(BaseHTTPMiddleware):
    """
    Global ASGI middleware that enforces server-side rate limits on abuse-prone endpoints.
    """

    async def dispatch(self, request: Request, call_next):
        # Exclude static assets, docs, and health checks
        path = request.url.path
        if (
            path in ["/", "/health", "/docs", "/redoc", "/openapi.json"] or
            path.startswith("/uploads")
        ):
            return await call_next(request)

        client_key = get_client_identifier(request)
        tier, max_requests = resolve_endpoint_tier(path)

        allowed, remaining, retry_after = await limiter.check_rate_limit(
            client_key=client_key,
            tier=tier,
            max_requests=max_requests,
            window_seconds=RATE_LIMIT_WINDOW_SECONDS
        )

        if not allowed:
            logger.warning(
                "[RATE_LIMIT_EXCEEDED] Client '%s' exceeded limit for tier '%s' (%d req/%ds) on path '%s'. Retry after %ds.",
                client_key, tier, max_requests, RATE_LIMIT_WINDOW_SECONDS, path, retry_after
            )
            return JSONResponse(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                headers={
                    "Retry-After": str(retry_after),
                    "X-RateLimit-Limit": str(max_requests),
                    "X-RateLimit-Remaining": "0",
                    "X-RateLimit-Reset": str(retry_after)
                },
                content={
                    "detail": f"Rate limit exceeded for tier '{tier}'. Too many requests. Please retry in {retry_after} seconds.",
                    "tier": tier,
                    "retry_after": retry_after
                }
            )

        response = await call_next(request)
        response.headers["X-RateLimit-Limit"] = str(max_requests)
        response.headers["X-RateLimit-Remaining"] = str(remaining)
        return response
