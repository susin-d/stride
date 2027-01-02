"""Unit tests for core.cache — local and stale-while-revalidate behavior."""

import asyncio

import pytest

from app.core import cache


@pytest.fixture(autouse=True)
def _local_only(monkeypatch):
    """Force the in-memory path and reset cache state around each test."""
    monkeypatch.setattr(cache, "_get_redis", lambda: None)
    cache._local_cache.clear()
    cache._loads.clear()
    cache._local_refresh_locks.clear()
    yield
    cache._local_cache.clear()
    cache._loads.clear()
    cache._local_refresh_locks.clear()


class TestCacheGetSet:
    def test_set_then_get_round_trip(self):
        cache.cache_set("k", {"a": 1}, ttl=60)
        assert cache.cache_get("k") == {"a": 1}

    def test_get_missing_returns_none(self):
        assert cache.cache_get("nope") is None

    def test_expired_entry_returns_none(self, monkeypatch):
        cache.cache_set("k", "v", ttl=1)
        real_monotonic = cache._time.monotonic
        monkeypatch.setattr(cache._time, "monotonic", lambda: real_monotonic() + 10)
        assert cache.cache_get("k") is None

    def test_expired_entry_is_evicted(self, monkeypatch):
        cache.cache_set("k", "v", ttl=1)
        real_monotonic = cache._time.monotonic
        monkeypatch.setattr(cache._time, "monotonic", lambda: real_monotonic() + 10)
        cache.cache_get("k")
        assert "k" not in cache._local_cache

    def test_unexpired_entry_still_readable(self):
        cache.cache_set("k", 42, ttl=100)
        assert cache.cache_get("k") == 42


class TestCacheDelete:
    def test_delete_removes_entry(self):
        cache.cache_set("k", "v", ttl=60)
        cache.cache_delete("k")
        assert cache.cache_get("k") is None

    def test_delete_missing_key_is_noop(self):
        cache.cache_delete("never-set")


class TestLruBound:
    def test_oldest_entry_evicted_at_capacity(self):
        for i in range(cache._MAX_LOCAL):
            cache.cache_set(f"k{i}", i, ttl=60)
        # capacity reached: inserting one more evicts the oldest key
        cache.cache_set("overflow", "x", ttl=60)
        keys = set(cache._local_cache.keys())
        assert "overflow" in keys
        assert "k0" not in keys
        assert len(keys) <= cache._MAX_LOCAL


class TestInvalidatePrefix:
    def test_only_matching_prefixes_removed(self):
        cache.cache_set("eve:mem:user-1", 1, ttl=60)
        cache.cache_set("eve:mem:user-2", 2, ttl=60)
        cache.cache_set("other:key", 3, ttl=60)

        cache.cache_invalidate_prefix("eve:mem:")

        assert cache.cache_get("eve:mem:user-1") is None
        assert cache.cache_get("eve:mem:user-2") is None
        assert cache.cache_get("other:key") == 3


@pytest.mark.asyncio
async def test_snapshot_cold_miss_loads_inline_instead_of_returning_empty():
    calls = []

    async def loader():
        calls.append(True)
        return {"value": 1}

    result = await cache.snapshot_read("snapshot", loader, {"value": 0})
    assert result == {"value": 1}
    assert calls == [True]
    # The loaded value is cached, so the next read is a hit with no extra load.
    assert await cache.snapshot_read("snapshot", loader, {"value": 0}) == {"value": 1}
    assert calls == [True]


@pytest.mark.asyncio
async def test_snapshot_cold_miss_supports_sync_loaders():
    def loader():
        return [{"id": "a"}]

    assert await cache.snapshot_read("sync", loader, []) == [{"id": "a"}]
    assert await cache.snapshot_read("sync", loader, []) == [{"id": "a"}]


@pytest.mark.asyncio
async def test_snapshot_cold_miss_raises_when_loader_fails():
    async def loader():
        raise RuntimeError("db down")

    with pytest.raises(cache.SnapshotLoaderError):
        await cache.snapshot_read("broken", loader, {"items": []})
    # A failed cold load must not leave a poisoned entry behind.
    assert cache.stale_cache_get("broken")[0] == "miss"


@pytest.mark.asyncio
async def test_snapshot_stale_returns_immediately_and_refreshes_once():
    calls = 0

    async def loader():
        nonlocal calls
        calls += 1
        return {"value": 2}

    cache.stale_cache_set("stale", {"value": 1}, fresh_ttl=0, stale_ttl=60)
    assert await cache.snapshot_read("stale", loader, {"value": 0}) == {"value": 1}
    assert await cache.snapshot_read("stale", loader, {"value": 0}) == {"value": 1}
    await asyncio.sleep(0)
    assert calls == 1


@pytest.mark.asyncio
async def test_background_refresh_failure_is_logged(caplog):
    async def loader():
        raise RuntimeError("upstream down")

    cache.stale_cache_set("stale", {"value": 1}, fresh_ttl=0, stale_ttl=60)
    assert await cache.snapshot_read("stale", loader, {"value": 0}) == {"value": 1}
    await asyncio.sleep(0)

    assert any("snapshot refresh failed" in record.message for record in caplog.records)


class _FakeRedis:
    def __init__(self):
        self.data = {}
        self.get_calls = 0

    def get(self, key):
        self.get_calls += 1
        return self.data.get(key)

    def setex(self, key, ttl, value):
        self.data[key] = value.encode() if isinstance(value, str) else value

    def delete(self, *keys):
        for k in keys:
            self.data.pop(k, None)

    def scan_iter(self, match=None, count=None):
        return [k.encode() if isinstance(k, str) else k for k in self.data]

    def unlink(self, *keys):
        for k in keys:
            self.data.pop(k.decode() if isinstance(k, bytes) else k, None)


def test_l1_mirror_serves_warm_reads_without_hitting_redis(monkeypatch):
    from app.core.cache import store

    fake = _FakeRedis()
    monkeypatch.setattr(store, "_get_redis", lambda: fake)
    monkeypatch.setattr(store, "settings", type("S", (), {"is_serverless": False})())

    cache.cache_set("hot:key", {"ok": True}, ttl=60)
    assert cache.cache_get("hot:key") == {"ok": True}
    assert cache.cache_get("hot:key") == {"ok": True}
    # Both warm reads were served from L1 RAM without calling Redis.get
    assert fake.get_calls == 0

    # Invalidation clears both Redis and L1
    cache.cache_delete("hot:key")
    assert cache.cache_get("hot:key") is None
    assert fake.get_calls == 1
