"""Slow work must not hold up short work, and a busy database must answer quickly."""

import asyncio
import contextvars
import time

from fastapi.testclient import TestClient
from sqlalchemy.exc import TimeoutError as PoolTimeoutError

from app.core import rate_limit
from app.core.threads import run_slow, use_io_pool


async def test_slow_work_leaves_the_default_pool_free():
    use_io_pool()
    slow = [asyncio.create_task(run_slow(time.sleep, 0.3)) for _ in range(40)]
    await asyncio.sleep(0.02)
    started = time.perf_counter()
    assert await asyncio.to_thread(lambda: "read") == "read"
    assert time.perf_counter() - started < 0.2
    for task in slow:
        task.cancel()


async def test_slow_work_sees_the_request_context():
    variable = contextvars.ContextVar("variable", default=None)
    variable.set("request")
    assert await run_slow(variable.get) == "request"


def test_no_free_database_connection_is_a_503():
    from app.main import create_app

    app = create_app()

    @app.get("/busy")
    def busy():
        raise PoolTimeoutError("QueuePool limit reached")

    answer = TestClient(app, raise_server_exceptions=False).get("/busy")
    assert (answer.status_code, answer.headers["retry-after"]) == (503, "2")


def test_rate_limit_memory_is_bounded(monkeypatch):
    monkeypatch.setattr(rate_limit, "_MAX_BUCKETS", 50)
    monkeypatch.setattr(rate_limit, "_get_redis", lambda: None)
    rate_limit._mem_buckets.clear()
    for number in range(200):
        assert rate_limit._is_allowed(f"ip-{number}", 60, 5)
    assert len(rate_limit._mem_buckets) <= 50
    rate_limit._mem_buckets.clear()
