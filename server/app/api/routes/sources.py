"""Third-party Scheduler Source Connectors & Signed Inbound Webhook routes."""

import asyncio
import hmac
import json
from typing import Any

from fastapi import APIRouter, Depends, Header, Request, Response, status

from app.core.auth import get_current_user
from app.core.cache import CACHE_TTL_MEDIUM, cache_invalidate_prefix, cached
from app.core.errors import bad_request, not_found, unauthorized
from app.core.sync import broadcast_data_change
from app.core.threads import run_slow
from app.db import SqlClient
from app.core.dependencies import resolve_db_client
from app.models import SchedulerSource
from app.repositories import sources as sources_repo
from app.schemas.sources import SchedulerSourceCreate, SchedulerSourceResponse, SchedulerSourceUpdate
from app.services.connectors import sync_source
from app.services.intake import extract_candidates, ingest_candidates

router = APIRouter(prefix="/scheduler")


def _invalidate_sources(user_id: str) -> None:
    cache_invalidate_prefix(f"scheduler:sources:{user_id}")


@router.get("/sources", response_model=list[SchedulerSourceResponse])
@cached(ttl=CACHE_TTL_MEDIUM, prefix="scheduler:sources")
async def list_scheduler_sources(
    database: SqlClient = Depends(resolve_db_client),
    user: dict = Depends(get_current_user),
):
    return await asyncio.to_thread(sources_repo.list_sources, database, user["uid"])


@router.post("/sources", response_model=SchedulerSourceResponse, status_code=status.HTTP_201_CREATED)
async def create_scheduler_source(
    payload: SchedulerSourceCreate,
    database: SqlClient = Depends(resolve_db_client),
    user: dict = Depends(get_current_user),
):
    created = await asyncio.to_thread(sources_repo.create_source, database, user["uid"], payload)
    _invalidate_sources(user["uid"])
    return created


@router.patch("/sources/{source_id}", response_model=SchedulerSourceResponse)
async def update_scheduler_source(
    source_id: str,
    changes: SchedulerSourceUpdate,
    database: SqlClient = Depends(resolve_db_client),
    user: dict = Depends(get_current_user),
):
    updated = await asyncio.to_thread(sources_repo.update_source, database, user["uid"], source_id, changes)
    if updated is None:
        raise not_found("Scheduler source not found.")
    _invalidate_sources(user["uid"])
    return updated


@router.post("/sources/{source_id}/sync")
async def sync_scheduler_source(
    source_id: str,
    database: SqlClient = Depends(resolve_db_client),
    user: dict = Depends(get_current_user),
):
    src = await asyncio.to_thread(sources_repo.get_source_raw, database, user["uid"], source_id)
    if not src:
        raise not_found("Scheduler source not found.")
    try:
        items = await sync_source(database, user["uid"], src)
    except ValueError as exc:
        raise bad_request(str(exc)) from exc
    _invalidate_sources(user["uid"])
    if items:
        cache_invalidate_prefix(f"scheduler:intake:{user['uid']}")
        cache_invalidate_prefix(f"scheduler:overview:{user['uid']}")
        await broadcast_data_change(user["uid"], "intake", "source_sync", source_id)
    return {"extracted": len(items), "items": items}


@router.delete("/sources/{source_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_scheduler_source(
    source_id: str,
    database: SqlClient = Depends(resolve_db_client),
    user: dict = Depends(get_current_user),
):
    ok = await asyncio.to_thread(sources_repo.delete_source, database, user["uid"], source_id)
    if not ok:
        raise not_found("Scheduler source not found.")
    _invalidate_sources(user["uid"])
    return Response(status_code=status.HTTP_204_NO_CONTENT)


def _lookup_webhook_source(database: SqlClient, source_id: str) -> tuple[str, dict[str, Any]] | None:
    def _query():
        from app.db.session import sync_engine
        from sqlalchemy.orm import Session

        with Session(sync_engine) as session:
            src = session.get(SchedulerSource, source_id)
            if not src or src.deleted or not src.enabled:
                return None
            return src.user_id, {
                "id": src.id,
                "label": src.label,
                "auto_apply": bool(src.auto_apply),
                "webhook_token_hash": src.webhook_token_hash,
            }

    return _query()


@router.post("/webhooks/{source_id}", status_code=status.HTTP_202_ACCEPTED)
async def receive_scheduler_webhook(
    source_id: str,
    request: Request,
    x_stride_secret: str | None = Header(default=None),
    authorization: str | None = Header(default=None),
    database: SqlClient = Depends(resolve_db_client),
):
    """Public signed inbound webhook for Zapier, n8n, Slack/Discord bots, or custom scripts."""
    found = await asyncio.to_thread(_lookup_webhook_source, database, source_id)
    if not found:
        raise not_found("Webhook source not found or disabled.")
    user_id, src = found
    token = x_stride_secret or (authorization.removeprefix("Bearer ").strip() if authorization else "") or ""
    expected_hash = src.get("webhook_token_hash") or ""
    if not token or not expected_hash or not hmac.compare_digest(sources_repo.hash_webhook_token(token), expected_hash):
        raise unauthorized("Invalid webhook secret.")

    body = await request.body()
    raw_text = body.decode("utf-8", errors="replace").strip()
    if not raw_text:
        raise bad_request("Empty webhook payload.")
    try:
        parsed = json.loads(raw_text)
        text = str(parsed.get("text") or parsed.get("message") or parsed.get("content") or raw_text)
    except Exception:
        text = raw_text

    candidates = await run_slow(
        extract_candidates,
        database,
        user_id,
        source="webhook",
        source_label=src.get("label") or "Webhook",
        text=text,
        max_items=5,
    )
    created = await asyncio.to_thread(
        ingest_candidates,
        database,
        user_id,
        source="webhook",
        source_ref_id=None,
        source_label=src.get("label") or "Webhook",
        raw_excerpt=text[:500],
        candidates=candidates,
        force_auto_apply=bool(src.get("auto_apply")),
    )
    if created:
        await broadcast_data_change(user_id, "intake", "webhook", source_id)
    return {"accepted": True, "extracted": len(created)}
