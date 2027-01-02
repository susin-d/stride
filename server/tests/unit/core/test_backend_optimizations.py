"""Regression tests for backend speed & endpoint optimizations."""

from __future__ import annotations

import asyncio
import inspect
from datetime import datetime, timedelta, timezone

import httpx
import pytest
from sqlalchemy.orm import Session

from app.core import auth as core_auth
from app.core import http as core_http
from app.core.cache import cache_get, cache_set
from app.db.session import sync_engine
from app.main import app
from app.models import TimetableBlock
from app.repositories import timetable as timetable_repo
from app.repositories import usage as usage_repo
from app.services import google_gmail
from app.services import updates as updates_service
from tests.support.db import get_sql_client, seed_user


def _walk_routes(routes):
    for route in routes:
        if hasattr(route, "original_router"):
            yield from _walk_routes(route.original_router.routes)
        elif hasattr(route, "methods") and hasattr(route, "endpoint"):
            yield route


def test_zero_synchronous_fastapi_dependencies():
    """Every FastAPI dependency across all routes must be async to avoid per-request threadpool hops."""
    sync_deps: set[str] = set()

    def collect(dependant):
        for dep in dependant.dependencies:
            if dep.call and not inspect.iscoroutinefunction(dep.call):
                sync_deps.add(f"{dep.call.__module__}.{getattr(dep.call, '__name__', dep.call)}")
            collect(dep)

    for route in _walk_routes(app.routes):
        if hasattr(route, "dependant"):
            collect(route.dependant)

    assert sync_deps == set()


@pytest.mark.asyncio
async def test_pooled_async_transport_survives_client_close():
    """Closing a create_async_client() context must preserve the shared keep-alive transport."""
    async with core_http.create_async_client(timeout=5.0) as first:
        first_inner = first._transport._inner
    async with core_http.create_async_client(timeout=5.0) as second:
        second_inner = second._transport._inner
    assert first_inner is second_inner


def test_forget_session_check_only_evicts_target_jti():
    cache_set("session_revoked:jti-a", False, ttl=60)
    cache_set("session_revoked:jti-b", False, ttl=60)

    core_auth.forget_session_check("jti-a")

    assert cache_get("session_revoked:jti-a") is None
    assert cache_get("session_revoked:jti-b") is False


def test_timetable_list_blocks_filters_in_sql_and_keeps_recurring(db):
    seed_user("user-1")
    database = get_sql_client()
    now = datetime(2027, 1, 10, 10, 0, tzinfo=timezone.utc)

    with database.transaction() as session:
        session.add_all([
            TimetableBlock(
                id="b-past",
                user_id="user-1",
                title="Past",
                start_at=now - timedelta(days=30),
                end_at=now - timedelta(days=30) + timedelta(hours=1),
            ),
            TimetableBlock(
                id="b-in",
                user_id="user-1",
                title="In Window",
                start_at=now + timedelta(hours=2),
                end_at=now + timedelta(hours=3),
            ),
            TimetableBlock(
                id="b-rec",
                user_id="user-1",
                title="Weekly Recurring",
                start_at=now - timedelta(days=60),
                end_at=now - timedelta(days=60) + timedelta(hours=1),
                recurrence_rule="FREQ=WEEKLY",
            ),
            TimetableBlock(
                id="b-future",
                user_id="user-1",
                title="Far Future",
                start_at=now + timedelta(days=40),
                end_at=now + timedelta(days=40) + timedelta(hours=1),
            ),
        ])

    blocks = timetable_repo.list_blocks(database, "user-1", start_at=now, end_at=now + timedelta(days=7))
    assert {b["id"] for b in blocks} == {"b-in", "b-rec"}


def test_usage_summary_aggregates_accurately_in_two_queries(db):
    seed_user("user-1")
    with Session(sync_engine) as session:
        usage_repo.create_usage(session, "user-1", "openai", "gpt-4o", "chat", 100, 50, 150)
        usage_repo.create_usage(session, "user-1", "openai", "gpt-4o-mini", "chat", 200, 100, 300)
        usage_repo.create_usage(session, "user-1", "anthropic", "claude-3", "chat", 400, 100, 500)

        summary = usage_repo.get_summary(session, "user-1")

    assert summary["total_prompt_tokens"] == 700
    assert summary["total_completion_tokens"] == 250
    assert summary["total_tokens"] == 950
    assert summary["total_requests"] == 3
    assert summary["longest_session_tokens"] == 500
    assert {row["provider"]: (row["tokens"], row["requests"]) for row in summary["by_provider"]} == {
        "openai": (450, 2),
        "anthropic": (500, 1),
    }
    assert [row["model"] for row in summary["by_model"]] == ["claude-3", "gpt-4o-mini", "gpt-4o"]
    assert summary["peak_tokens"] == 950
    assert summary["model_list"] == ["claude-3", "gpt-4o", "gpt-4o-mini"]


@pytest.mark.asyncio
async def test_gmail_fetch_messages_preserves_order_concurrently(monkeypatch):
    def handle(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/messages"):
            return httpx.Response(200, json={"messages": [{"id": f"m{i}"} for i in range(15)], "resultSizeEstimate": 15})
        mid = request.url.path.rsplit("/", 1)[-1]
        return httpx.Response(
            200,
            json={
                "id": mid,
                "threadId": f"t-{mid}",
                "snippet": f"snip-{mid}",
                "labelIds": ["INBOX"],
                "payload": {"headers": [{"name": "Subject", "value": f"Subj {mid}"}]},
            },
        )

    monkeypatch.setattr(
        google_gmail,
        "create_async_client",
        lambda **kwargs: httpx.AsyncClient(transport=httpx.MockTransport(handle), **kwargs),
    )

    result = await google_gmail.fetch_gmail_messages("tok", max_results=15)
    assert [m["id"] for m in result["messages"]] == [f"m{i}" for i in range(15)]


def test_updates_manifest_cache_reloads_on_change(tmp_path):
    manifest = tmp_path / "latest.json"
    manifest.write_text('{"version": "1.0.0"}', encoding="utf-8")
    assert updates_service._read_json(manifest) == {"version": "1.0.0"}
    # Repeated read hits cache
    assert updates_service._read_json(manifest) == {"version": "1.0.0"}
    # Modified file size/mtime reloads immediately
    manifest.write_text('{"version": "1.0.1", "notes": "faster"}', encoding="utf-8")
    assert updates_service._read_json(manifest) == {"version": "1.0.1", "notes": "faster"}
