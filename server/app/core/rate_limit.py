"""Lightweight rate-limit middleware — Redis token bucket with in-memory fallback.

No external dep (no slowapi). Tuned for e2-micro single worker.
"""
import time as _time
from collections import defaultdict, deque

from fastapi import Request, Response
from starlette.types import ASGIApp, Receive, Scope, Send

from app.core.cache import _get_redis, note_redis_error
from app.core.config import settings

# Route-group limits: (window_s, max_requests)
LIMITS: dict[str, tuple[int, int]] = {
    "/api/v1/auth": (60, 10),       # 10/min per IP for signup/login/forgot
    "/api/v1/auth/google": (60, 5),  # tighter for OAuth
    "/api/v1/eve": (60, 20),         # 20/min for eve chat/stream/voice
    "/api/v1/cron": (60, 10),
    "/api/v1/calls/twilio": (60, 30),
    "/api/v1/workspace": (60, 100),
    "/api/v1/workspace-files": (60, 30),
}

# In-memory fallback buckets: key -> deque[timestamps]
_mem_buckets: dict[str, deque] = defaultdict(deque)
# Every visitor's address gets a bucket, so without a limit they would fill the memory
_MAX_BUCKETS = 10_000


def _drop_idle_buckets(now: float) -> None:
    longest = max(window for window, _ in LIMITS.values())
    for key in [key for key, times in _mem_buckets.items() if not times or times[-1] <= now - longest]:
        del _mem_buckets[key]
    while len(_mem_buckets) >= _MAX_BUCKETS:
        del _mem_buckets[next(iter(_mem_buckets))]


def _group_for_path(path: str) -> tuple[int, int] | None:
    for prefix, lim in LIMITS.items():
        if path.startswith(prefix):
            return lim
    return None


def _is_allowed(key: str, window: int, limit: int) -> bool:
    now = _time.monotonic()
    # Try Redis (atomic via INCR + EXPIRE trick using cache helpers)
    rkey = f"rl:{key}"
    # Use Redis if available (via cache module's redis)
    try:
        r = _get_redis()
        if r is not None:
            # Use sorted set or simple counter with expiry
            pipe = r.pipeline()
            pipe.incr(rkey)
            pipe.ttl(rkey)
            cnt, ttl = pipe.execute()
            if ttl == -1:
                r.expire(rkey, window)
            return int(cnt) <= limit
    except Exception as error:
        note_redis_error(error)
    # In-memory fallback (single worker, good enough)
    if key not in _mem_buckets and len(_mem_buckets) >= _MAX_BUCKETS:
        _drop_idle_buckets(now)
    dq = _mem_buckets[key]
    # purge old
    while dq and dq[0] <= now - window:
        dq.popleft()
    if len(dq) >= limit:
        return False
    dq.append(now)
    return True


def _too_many_requests(request: Request, window: int) -> Response:
    # 429 must include CORS headers — otherwise browser blocks the response
    # (Nginx limit_req 429 never reaches FastAPI; this handles the FastAPI path).
    # CORSMiddleware is outer, but explicit headers guarantee correctness even
    # if middleware order changes and for non-simple CORS requests.
    from app.core.cors import is_allowed_origin  # local import to avoid cycle

    origin = request.headers.get("origin")
    headers = {"Retry-After": str(window)}
    if is_allowed_origin(origin):
        headers["Access-Control-Allow-Origin"] = origin
        headers["Access-Control-Allow-Credentials"] = "true"
        headers["Vary"] = "Origin"
    return Response(
        content='{"detail":"Rate limit exceeded. Try again shortly."}',
        status_code=429,
        media_type="application/json",
        headers=headers,
    )


class RateLimitMiddleware:
    """Pure ASGI: BaseHTTPMiddleware would run every request in an extra task and copy each streamed chunk."""

    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        # Skip rate-limiting in non-production/test so pytest doesn't hit 10/min cap
        if (
            scope["type"] != "http"
            or scope["method"] == "OPTIONS"
            or getattr(settings, "app_env", "development") != "production"
        ):
            await self.app(scope, receive, send)
            return
        request = Request(scope)
        path = request.url.path
        # Rate-limit even in serverless — Vercel has no nginx limit_req
        if lim := _group_for_path(path):
            window, limit = lim
            ip = request.client.host if request.client else "unknown"
            key = f"{path.split('/')[3] if len(path.split('/'))>3 else path}:{ip}:{window}"
            if not _is_allowed(key, window, limit):
                await _too_many_requests(request, window)(scope, receive, send)
                return
        await self.app(scope, receive, send)
