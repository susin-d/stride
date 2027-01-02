"""Stale-while-revalidate (SWR) snapshot cache with cold-miss blocking."""

from __future__ import annotations

import contextvars
import inspect
import json as _json
import logging
import time as _time
from typing import Any, Callable

from fastapi import HTTPException

from app.core.cache.flight import load_once, running_load, start_load
from app.core.cache.store import (
    CACHE_TTL_LONG,
    CACHE_TTL_SHORT,
    _MAX_LOCAL,
    _get_redis,
    _l1_mirrored,
    _local_cache,
    _local_get,
    _local_set,
    _to_jsonable,
    note_redis_error,
)
from app.core.config import settings

logger = logging.getLogger(__name__)

_local_refresh_locks: dict[str, float] = {}
_cache_status = contextvars.ContextVar("cache_status", default="-")
_refresh_status = contextvars.ContextVar("refresh_status", default="-")


def get_cache_status() -> str:
    return _cache_status.get()


def get_refresh_status() -> str:
    return _refresh_status.get()


def stale_cache_get(key: str) -> tuple[str, Any | None]:
    """Return ``fresh``, ``stale``, or ``miss`` for a SWR cache entry."""
    now = _time.time()
    redis_key = f"swr:{key}"
    raw = None
    if not settings.is_serverless and redis_key in _l1_mirrored:
        hit, val = _local_get(redis_key)
        if hit:
            raw = val
    if raw is None:
        r = _get_redis()
        if r is not None:
            try:
                raw = r.get(redis_key)
                if isinstance(raw, bytes):
                    raw = raw.decode()
                raw = _json.loads(raw) if raw else None
                if isinstance(raw, dict) and not settings.is_serverless:
                    remaining = max(1, int(raw.get("stale_until", 0) - now))
                    _local_set(redis_key, raw, min(remaining, CACHE_TTL_LONG), mirrored=True)
            except Exception as error:
                note_redis_error(error)
                raw = None
    if raw is None:
        hit, val = _local_get(redis_key)
        if hit:
            raw = val
    if not isinstance(raw, dict) or "value" not in raw:
        _cache_status.set("MISS")
        return "miss", None
    if raw.get("fresh_until", 0) > now:
        _cache_status.set("HIT")
        return "fresh", raw["value"]
    if raw.get("stale_until", 0) > now:
        _cache_status.set("STALE")
        return "stale", raw["value"]
    _cache_status.set("MISS")
    return "miss", None


def stale_cache_set(key: str, value: Any, fresh_ttl: int, stale_ttl: int) -> None:
    """Store a value for fresh reads and a longer stale fallback window."""
    now = _time.time()
    ttl = max(stale_ttl, fresh_ttl)
    payload = {
        "value": _to_jsonable(value),
        "fresh_until": now + fresh_ttl,
        "stale_until": now + stale_ttl,
    }
    redis_key = f"swr:{key}"
    r = _get_redis()
    wrote_redis = False
    if r is not None:
        try:
            r.setex(redis_key, ttl, _json.dumps(payload, default=str))
            wrote_redis = True
        except Exception as error:
            note_redis_error(error)
    if not wrote_redis or not settings.is_serverless:
        _local_set(redis_key, payload, ttl, mirrored=wrote_redis)


def _try_refresh_lock(key: str, ttl: int = 60) -> bool:
    lock_key = f"swr-lock:{key}"
    r = _get_redis()
    if r is not None:
        try:
            return bool(r.set(lock_key, "1", nx=True, ex=ttl))
        except Exception as error:
            note_redis_error(error)
    now = _time.monotonic()
    if _local_refresh_locks.get(lock_key, 0) > now:
        return False
    _local_refresh_locks[lock_key] = now + ttl
    return True


def _release_refresh_lock(key: str) -> None:
    lock_key = f"swr-lock:{key}"
    r = _get_redis()
    if r is not None:
        try:
            r.delete(lock_key)
        except Exception as error:
            note_redis_error(error)
    _local_refresh_locks.pop(lock_key, None)


class SnapshotLoaderError(RuntimeError):
    """A snapshot loader raised while rebuilding a cold cache entry."""


async def _await_loader(loader: Callable[[], Any]) -> Any:
    result = loader()
    if inspect.isawaitable(result):
        result = await result
    return result


def _load_args(
    key: str, loader: Callable[[], Any], fresh_ttl: int, stale_ttl: int
) -> tuple[str, Callable[[], Any], Callable[[Any], None]]:
    return (
        f"swr:{key}",
        lambda: _await_loader(loader),
        lambda result: stale_cache_set(key, result, fresh_ttl, stale_ttl),
    )


def _schedule_refresh(key: str, loader: Callable[[], Any], fresh_ttl: int, stale_ttl: int) -> None:
    name, load, store = _load_args(key, loader, fresh_ttl, stale_ttl)
    if running_load(name) or not _try_refresh_lock(key):
        return

    async def load_or_log() -> Any:
        try:
            return await load()
        except Exception as exc:
            logger.warning("snapshot refresh failed for %r: %s", key, exc, exc_info=True)
            return None

    _refresh_status.set("scheduled")
    start_load(name, load_or_log, store).add_done_callback(lambda _: _release_refresh_lock(key))


async def snapshot_read(
    key: str,
    loader: Callable[[], Any],
    empty: Any,
    *,
    fresh_ttl: int = CACHE_TTL_SHORT,
    stale_ttl: int = CACHE_TTL_LONG,
) -> Any:
    """Serve a cached snapshot, falling back to a blocking load on a cold miss."""
    status, value = stale_cache_get(key)
    if status == "fresh":
        return value
    if status == "stale":
        _schedule_refresh(key, loader, fresh_ttl, stale_ttl)
        return value

    try:
        return await load_once(*_load_args(key, loader, fresh_ttl, stale_ttl))
    except Exception as exc:
        raise SnapshotLoaderError(f"snapshot loader failed for {key!r}") from exc


async def snapshot_read_http(
    key: str,
    loader: Callable[[], Any],
    empty: Any,
    *,
    fresh_ttl: int = CACHE_TTL_SHORT,
    stale_ttl: int = CACHE_TTL_LONG,
) -> Any:
    """``snapshot_read`` for route handlers whose loader raises HTTP errors."""
    try:
        return await snapshot_read(
            key,
            loader,
            empty,
            fresh_ttl=fresh_ttl,
            stale_ttl=stale_ttl,
        )
    except SnapshotLoaderError as exc:
        if isinstance(exc.__cause__, HTTPException):
            raise exc.__cause__ from None
        raise
