"""The cache keeps working, without waiting for timeouts, while Redis is down."""

from dataclasses import replace

import pytest
import redis

from app.core.cache import cache_get, cache_set, store


class FakeRedis:
    def __init__(self, down: bool):
        self.down = down

    def ping(self):
        if self.down:
            raise redis.ConnectionError("down")

    def get(self, key):
        raise redis.TimeoutError("slow")

    setex = get


@pytest.fixture()
def connections(monkeypatch):
    """Clients handed out so far; add to ``answers`` what the next ones do."""
    made, answers = [], []

    def from_url(*args, **kwargs):
        made.append(FakeRedis(answers.pop(0)))
        return made[-1]

    monkeypatch.setattr(store, "settings", replace(store.settings, redis_url="redis://test"))
    monkeypatch.setattr(store._redis, "from_url", from_url)
    monkeypatch.setattr(store, "_redis_client", None)
    monkeypatch.setattr(store, "_redis_retry_at", 0.0)
    return made, answers


def test_unreachable_redis_is_not_tried_for_every_call(connections):
    made, answers = connections
    answers.append(True)
    cache_set("key", 1)
    assert [cache_get("key") for _ in range(5)] == [1] * 5
    assert len(made) == 1


def test_redis_is_tried_again_after_the_pause(connections, monkeypatch):
    made, answers = connections
    answers += [True, False]
    assert store._get_redis() is None
    monkeypatch.setattr(store, "_redis_retry_at", 0.0)
    assert store._get_redis() is made[1]


def test_redis_that_goes_down_later_is_dropped(connections):
    made, answers = connections
    answers.append(False)
    cache_set("key", 1)
    assert cache_get("key") == 1
    assert len(made) == 1 and store._redis_client is None
