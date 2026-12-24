"""Many readers of one missing cache entry cause one load, and never see data from before a change."""

import asyncio

import pytest

from app.core import cache
from app.core.cache import store


@pytest.fixture(autouse=True)
def _in_memory(monkeypatch):
    monkeypatch.setattr(store, "_get_redis", lambda: None)
    cache.cache_clear()


def _slow_loader(results):
    calls = []

    async def load():
        result = results[len(calls)]
        calls.append(None)
        await asyncio.sleep(0.01)
        return result

    return load, calls


async def test_concurrent_snapshot_reads_share_one_load():
    load, calls = _slow_loader([{"n": 1}])
    answers = await asyncio.gather(*(cache.snapshot_read("k", load, None) for _ in range(20)))
    assert answers == [{"n": 1}] * 20 and len(calls) == 1


async def test_concurrent_calls_of_a_cached_function_share_one_load():
    load, calls = _slow_loader([[1]])

    @cache.cached(prefix="things")
    async def things(user):
        return await load()

    answers = await asyncio.gather(*(things(user={"uid": "u"}) for _ in range(20)))
    assert answers == [[1]] * 20 and len(calls) == 1


async def test_a_load_from_before_a_change_is_not_reused_or_stored():
    load, _ = _slow_loader(["before", "after"])
    early = asyncio.create_task(cache.snapshot_read("todos:u", load, None))
    await asyncio.sleep(0.001)
    cache.cache_invalidate_prefix("todos:u")
    assert await cache.snapshot_read("todos:u", load, None) == "after"
    assert await early == "before"
    assert cache.stale_cache_get("todos:u") == ("fresh", "after")


async def test_a_cancelled_reader_does_not_cancel_the_others():
    load, _ = _slow_loader([5])
    first, second = (asyncio.create_task(cache.snapshot_read("k", load, None)) for _ in range(2))
    await asyncio.sleep(0.001)
    first.cancel()
    assert await second == 5


async def test_failures_are_not_remembered():
    async def fail():
        raise RuntimeError("down")

    with pytest.raises(cache.SnapshotLoaderError):
        await cache.snapshot_read("k", fail, None)
    load, _ = _slow_loader([1])
    assert await cache.snapshot_read("k", load, None) == 1


def test_invalidation_removes_only_matching_redis_keys(monkeypatch):
    class Redis:
        keys = [b"todos:u:1", b"swr:todos:u", b"other:todos:u", b"todos:v"]
        gone: list = []

        def scan_iter(self, match, count):
            assert count >= 100
            return [key for key in self.keys if match.strip("*").encode() in key]

        def unlink(self, *keys):
            self.gone.extend(keys)

    monkeypatch.setattr(store, "_get_redis", Redis)
    cache.cache_invalidate_prefix("todos:u")
    assert Redis.gone == [b"todos:u:1", b"swr:todos:u"]
