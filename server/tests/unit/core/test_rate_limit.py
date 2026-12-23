"""Rate limiting in production, including the answer a browser can read."""

from dataclasses import replace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core import rate_limit


@pytest.fixture()
def limited(monkeypatch):
    monkeypatch.setattr(rate_limit, "settings", replace(rate_limit.settings, app_env="production"))
    monkeypatch.setattr(rate_limit, "LIMITS", {"/api/v1/auth": (60, 2)})
    rate_limit._mem_buckets.clear()
    app = FastAPI()
    app.add_middleware(rate_limit.RateLimitMiddleware)

    @app.get("/api/v1/{group}/ping")
    async def ping(group: str):
        return group

    yield TestClient(app)
    rate_limit._mem_buckets.clear()


def test_requests_over_the_limit_are_refused(limited):
    headers = {"Origin": "http://localhost:5173"}
    answers = [limited.get("/api/v1/auth/ping", headers=headers) for _ in range(3)]
    assert [answer.status_code for answer in answers] == [200, 200, 429]
    assert answers[2].headers["retry-after"] == "60"
    assert answers[2].headers["access-control-allow-origin"] == "http://localhost:5173"


def test_other_routes_and_preflights_are_not_limited(limited):
    assert {limited.get("/api/v1/todos/ping").status_code for _ in range(5)} == {200}
    assert {limited.options("/api/v1/auth/ping").status_code for _ in range(5)} == {405}
