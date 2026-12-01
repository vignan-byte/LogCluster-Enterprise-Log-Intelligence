"""In-memory sliding-window rate limiter for auth, upload, ingest, and heavy ML routes."""
import os
import threading
import time
from collections import deque, defaultdict
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse
from app.core.config import settings

_LOCK = threading.Lock()
_BUCKETS: dict[str, deque[float]] = defaultdict(deque)


def reset_rate_limits() -> None:
    with _LOCK:
        _BUCKETS.clear()


def _rule_for_path(path: str, method: str) -> tuple[str, int, int] | None:
    if method != "POST":
        return None
    if path.startswith("/api/v1/auth/login") or path.startswith("/api/v1/auth/register"):
        return ("auth", int(os.getenv("RATE_LIMIT_AUTH_PER_MIN", "25")), 60)
    if path.startswith("/api/v1/datasets/upload"):
        return ("upload", int(os.getenv("RATE_LIMIT_UPLOAD_PER_MIN", "40")), 60)
    if path.startswith("/api/v1/ingest/"):
        return ("ingest", int(os.getenv("RATE_LIMIT_INGEST_PER_MIN", "120")), 60)
    if path.startswith("/api/v1/clustering/") or path.startswith("/api/v1/anomalies/") or path.startswith("/api/v1/visualizations/"):
        return ("ml_compute", int(os.getenv("RATE_LIMIT_ML_PER_MIN", "90")), 60)
    return None


class RateLimitMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        if not settings.RATE_LIMIT_ENABLED or os.getenv("LOGCLUSTER_DISABLE_RATE_LIMIT") == "1":
            return await call_next(request)

        rule = _rule_for_path(request.url.path, request.method)
        if not rule:
            return await call_next(request)

        bucket_name, max_req, window_sec = rule
        client_ip = (request.headers.get("x-forwarded-for") or "").split(",")[0].strip() or (
            request.client.host if request.client else "unknown"
        )
        key = f"{bucket_name}:{client_ip}"
        now = time.monotonic()

        with _LOCK:
            dq = _BUCKETS[key]
            cutoff = now - window_sec
            while dq and dq[0] <= cutoff:
                dq.popleft()
            if len(dq) >= max_req:
                retry_after = max(1, int(window_sec - (now - dq[0])))
                return JSONResponse(
                    status_code=429,
                    content={
                        "detail": f"Rate limit exceeded for {bucket_name}. Retry in {retry_after}s.",
                        "error": {
                            "code": "TOO_MANY_REQUESTS",
                            "message": f"Rate limit exceeded for {bucket_name}. Retry in {retry_after}s.",
                        },
                    },
                    headers={"Retry-After": str(retry_after)},
                )
            dq.append(now)

        return await call_next(request)
