"""Rate limiting in production, including the answer a browser can read."""

from dataclasses import replace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core import rate_limit


@pytest.fixture()
def limited(monkeypatch):
    monkeypatch.setattr(rate_limit, "settings", replace(rate_limit.settings, app_env="production"))
    monkeypatch.setattr(rate_limit, "LIMITS", {"/api/v1/auth": (60, 2), "/api/v1/auth/google": (60, 1)})
    rate_limit._mem_buckets.clear()
    app = FastAPI()
    app.add_middleware(rate_limit.RateLimitMiddleware)

    @app.get("/api/v1/{group}/ping")
    async def ping(group: str):
        return group

    @app.get("/api/v1/auth/google/ping")
    async def google_ping():
        return "google"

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


@pytest.mark.parametrize("path, group", [
    ("/api/v1/auth/login", "/api/v1/auth"),
    ("/api/v1/auth/google/login", "/api/v1/auth/google"),
    ("/api/v1/auth/google", "/api/v1/auth/google"),
    ("/api/v1/auth/googles", "/api/v1/auth"),
    ("/api/v1/workspace-files/tree", "/api/v1/workspace-files"),
    ("/api/v1/calls/twilio/status", "/api/v1/calls/twilio"),
    ("/api/v1/calls/recent", None),
    ("/api/v1/everything", None),
])
@pytest.mark.parametrize("backwards", [False, True])
def test_the_longest_prefix_decides_in_any_order(monkeypatch, path, group, backwards):
    items = list(rate_limit.LIMITS.items())
    monkeypatch.setattr(rate_limit, "LIMITS", dict(reversed(items) if backwards else items))
    assert rate_limit._group_for_path(path) == group


def test_groups_are_counted_separately(limited):
    assert [limited.get("/api/v1/auth/google/ping").status_code for _ in range(2)] == [200, 429]
    assert [limited.get("/api/v1/auth/ping").status_code for _ in range(3)] == [200, 200, 429]


def test_the_editor_and_google_sign_in_fit_their_limits():
    saves_while_typing = 60  # the editor waits 750 ms after a change
    assert rate_limit.LIMITS["/api/v1/workspace-files"][1] > saves_while_typing
    assert rate_limit.LIMITS["/api/v1/auth/google"][1] >= 2 * 5
