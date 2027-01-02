"""Lightweight rate-limit middleware — Redis token bucket with in-memory fallback.

No external dep (no slowapi). Tuned for e2-micro single worker.
"""
import time as _time
from collections import defaultdict, deque

from fastapi import Request, Response
from starlette.types import ASGIApp, Receive, Scope, Send

from app.core.cache import _get_redis, note_redis_error
from app.core.config import settings

# (window in seconds, requests) per address. The longest prefix that fits a path decides,
# and each prefix is counted on its own.
LIMITS: dict[str, tuple[int, int]] = {
    "/api/v1/auth": (60, 10),  # signup, login, forgot password
    "/api/v1/auth/google": (60, 10),  # a sign-in takes two requests, and an office shares one address
    "/api/v1/eve": (60, 20),
    "/api/v1/watchlist/search": (60, 30),
    "/api/v1/cron": (60, 10),
    "/api/v1/email": (60, 10),
    "/api/v1/calls/twilio": (60, 30),
    "/api/v1/mcp": (60, 120),  # an agent makes many small calls in a row
    "/api/v1/mcp/tokens": (60, 10),
    "/api/v1/mcp/oauth": (60, 30),
    "/api/v1/mcp/oauth/register": (60, 10),
    # The editor saves after every pause in typing and reloads all open files when one changes
    "/api/v1/workspace-files": (60, 100),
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


# Pre-sorted longest-first so _group_for_path returns on the first hit with zero allocations.
_SORTED_LIMIT_PREFIXES: tuple[tuple[str, str], ...] = tuple(
    (prefix, f"{prefix}/") for prefix in sorted(LIMITS, key=len, reverse=True)
)


def _group_for_path(path: str) -> str | None:
    """The prefix in LIMITS that applies to the path."""
    for prefix, prefix_slash in _SORTED_LIMIT_PREFIXES:
        if path == prefix or path.startswith(prefix_slash):
            return prefix
    return None


def _is_allowed(key: str, window: int, limit: int) -> bool:
    now = _time.monotonic()
    rkey = f"rl:{key}"
    # Single atomic Redis pipeline round-trip (SET NX EX + INCR).
    try:
        r = _get_redis()
        if r is not None:
            pipe = r.pipeline()
            pipe.set(rkey, 0, ex=window, nx=True)
            pipe.incr(rkey)
            cnt = pipe.execute()[1]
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
            or settings.app_env != "production"
        ):
            await self.app(scope, receive, send)
            return
        # Check path prefix directly from ASGI scope before allocating Request.
        if group := _group_for_path(scope["path"]):
            window, limit = LIMITS[group]
            client = scope.get("client")
            ip = client[0] if client else "unknown"
            key = f"{group}:{ip}:{window}"
            if not _is_allowed(key, window, limit):
                await _too_many_requests(Request(scope), window)(scope, receive, send)
                return
        await self.app(scope, receive, send)
