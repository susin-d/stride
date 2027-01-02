"""Redis-backed cache with local in-memory LRU fallback."""

from __future__ import annotations

import json as _json
import logging
import threading
import time as _time
from typing import Any

try:
    import redis as _redis  # type: ignore
except Exception:  # pragma: no cover
    _redis = None

from app.core.cache.flight import forget_loads
from app.core.config import settings

logger = logging.getLogger(__name__)

_local_cache: dict[str, tuple[float, Any]] = {}
# Keys whose current local value was confirmed written to or read from Redis.
_l1_mirrored: set[str] = set()
_MAX_LOCAL = 1000
# Redis looks at this many keys per round trip; its default of 10 needs thousands of them in a full cache.
_SCAN_BATCH = 1000
_redis_client = None
_REDIS_RETRY_S = 30
_redis_retry_at = 0.0
_counter_lock = threading.Lock()

CACHE_TTL_SHORT = 30
CACHE_TTL_MEDIUM = 60
CACHE_TTL_LONG = 300


def _get_redis():
    """The shared client, or None while Redis is not configured or was just found to be down."""
    global _redis_client
    if _redis_client is not None:
        return _redis_client
    if not getattr(settings, "redis_url", None) or _redis is None or _time.monotonic() < _redis_retry_at:
        return None
    try:
        client = _redis.from_url(
            settings.redis_url,
            socket_connect_timeout=2,
            socket_timeout=2,
            decode_responses=False,
        )
        client.ping()
    except Exception as error:
        note_redis_error(error)
        return None
    _redis_client = client
    return client


def note_redis_error(error: Exception) -> None:
    """Use the in-memory cache for a while when Redis is unreachable.

    Calls run on the event loop, so waiting for a timeout on each of them would stall every request.
    """
    global _redis_client, _redis_retry_at
    if _redis is not None and isinstance(error, (_redis.ConnectionError, _redis.TimeoutError)):
        _redis_client = None
        _redis_retry_at = _time.monotonic() + _REDIS_RETRY_S
        logger.warning("Redis is unreachable, using the in-memory cache for %ss: %s", _REDIS_RETRY_S, error)


def _to_jsonable(value: Any) -> Any:
    """Recursively convert Pydantic models and other non-JSON types to plain dicts."""
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, list):
        return [_to_jsonable(v) for v in value]
    if isinstance(value, dict):
        return {k: _to_jsonable(v) for k, v in value.items()}
    if hasattr(value, "model_dump"):
        try:
            return _to_jsonable(value.model_dump(mode="json"))  # type: ignore[attr-defined]
        except Exception:
            pass
    if hasattr(value, "dict"):
        try:
            return _to_jsonable(value.dict())  # type: ignore[attr-defined]
        except Exception:
            pass
    return value


def _local_get(key: str) -> tuple[bool, Any]:
    entry = _local_cache.get(key)
    if not entry:
        return False, None
    expires, val = entry
    if expires < _time.monotonic():
        _local_cache.pop(key, None)
        _l1_mirrored.discard(key)
        return False, None
    return True, val


def _local_set(key: str, value: Any, ttl: int, *, mirrored: bool = False) -> None:
    if len(_local_cache) >= _MAX_LOCAL and key not in _local_cache:
        evicted = next(iter(_local_cache))
        _local_cache.pop(evicted, None)
        _l1_mirrored.discard(evicted)
    _local_cache[key] = (_time.monotonic() + ttl, value)
    if mirrored:
        _l1_mirrored.add(key)
    else:
        _l1_mirrored.discard(key)


def cache_get(key: str) -> Any | None:
    # Single-worker deployments mirror confirmed Redis entries in RAM so warm reads
    # never block the asyncio event loop on a network round-trip or JSON decode.
    if not settings.is_serverless and key in _l1_mirrored:
        hit, val = _local_get(key)
        if hit:
            return val
    r = _get_redis()
    if r is not None:
        try:
            raw = r.get(key)
            if raw is None:
                return None
            if isinstance(raw, bytes):
                raw = raw.decode()
            parsed = _json.loads(raw)
            if not settings.is_serverless:
                _local_set(key, parsed, CACHE_TTL_SHORT, mirrored=True)
            return parsed
        except Exception as error:
            note_redis_error(error)
    hit, val = _local_get(key)
    return val if hit else None


def cache_set(key: str, value: Any, ttl: int = 60) -> None:
    storable = _to_jsonable(value)
    r = _get_redis()
    wrote_redis = False
    if r is not None:
        try:
            r.setex(key, ttl, _json.dumps(storable, default=str))
            wrote_redis = True
        except Exception as error:
            note_redis_error(error)
    if not wrote_redis or not settings.is_serverless:
        _local_set(key, storable, ttl, mirrored=wrote_redis)


def cache_increment(key: str, ttl: int) -> int:
    """Count up and return the new count; it starts over ``ttl`` seconds after the first one.

    Unlike reading and writing the value, two callers at the same moment never get the same count.
    """
    r = _get_redis()
    if r is not None:
        try:
            pipe = r.pipeline()
            pipe.set(key, 0, ex=ttl, nx=True)
            pipe.incr(key)
            return int(pipe.execute()[1])
        except Exception as error:
            note_redis_error(error)
    with _counter_lock:
        now = _time.monotonic()
        expires, count = _local_cache.get(key, (now, 0))
        if expires <= now:
            expires, count = now + ttl, 0
        _local_cache[key] = (expires, count + 1)
        return count + 1


def cache_delete(key: str) -> None:
    r = _get_redis()
    if r is not None:
        try:
            r.delete(key)
        except Exception as error:
            note_redis_error(error)
    _local_cache.pop(key, None)
    _l1_mirrored.discard(key)


def cache_invalidate_prefix(prefix: str) -> None:
    if not prefix:
        return
    prefixes = (prefix, f"swr:{prefix}")
    forget_loads(*prefixes)
    r = _get_redis()
    if r is not None:
        try:
            # Prefix-anchored SCAN matches avoid full-keyspace leading-wildcard pattern checks.
            encoded_prefixes = tuple(p.encode() for p in prefixes)
            stale: list[Any] = []
            seen: set[Any] = set()
            for p in prefixes:
                for key in r.scan_iter(match=f"{p}*", count=_SCAN_BATCH):
                    if key not in seen and (
                        key.startswith(encoded_prefixes)
                        if isinstance(key, bytes)
                        else str(key).startswith(prefixes)
                    ):
                        seen.add(key)
                        stale.append(key)
            if stale:
                r.unlink(*stale)
        except Exception as error:
            note_redis_error(error)
    for k in list(_local_cache.keys()):
        if k.startswith(prefixes):
            _local_cache.pop(k, None)
            _l1_mirrored.discard(k)


def cache_clear() -> None:
    """Clear all local entries; Redis keys are left untouched (tests use local only)."""
    _local_cache.clear()
    _l1_mirrored.clear()
