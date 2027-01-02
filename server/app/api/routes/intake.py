"""Unified AI Intake & Triage Queue HTTP routes."""

import asyncio
import base64

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile, status

from app.core.auth import get_current_user
from app.core.cache import cache_invalidate_prefix, cached
from app.core.errors import bad_request, not_found
from app.core.sync import broadcast_data_change
from app.core.threads import run_slow
from app.db import SqlClient
from app.core.dependencies import resolve_db_client
from app.repositories import intake as intake_repo
from app.repositories import timetable as timetable_repo
from app.schemas.intake import IntakeApproveRequest, IntakeItemResponse, QuickDropTextRequest
from app.services.intake import (
    approve_intake_item,
    dismiss_intake_item,
    extract_candidates,
    extract_pdf_text,
    ingest_candidates,
    parse_ics_events,
)
from app.services.intake.sources_scan import scan_gmail_for_intake, scan_google_chat_for_intake

router = APIRouter(prefix="/scheduler/intake")

MAX_DROP_BYTES = 10 * 1024 * 1024  # 10 MB


def _invalidate(user_id: str) -> None:
    cache_invalidate_prefix(f"todos:{user_id}")
    cache_invalidate_prefix(f"scheduler:intake:{user_id}")
    cache_invalidate_prefix(f"scheduler:overview:{user_id}")
    cache_invalidate_prefix(f"scheduler:blocks:{user_id}")
    cache_invalidate_prefix(f"workspace:overview:{user_id}")


async def _read_calendar(database: SqlClient, user_id: str, text: str) -> list[dict]:
    preferences = await asyncio.to_thread(timetable_repo.get_preferences, database, user_id)
    return parse_ics_events(text, zone=preferences.zone)


@router.get("", response_model=list[IntakeItemResponse])
@cached(ttl=15, prefix="scheduler:intake")
async def list_intake(
    status_filter: str | None = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=100),
    database: SqlClient = Depends(resolve_db_client),
    user: dict = Depends(get_current_user),
):
    return await asyncio.to_thread(intake_repo.list_intake_items, database, user["uid"], status_filter, limit)


@router.post("/quick-drop", response_model=list[IntakeItemResponse], status_code=status.HTTP_201_CREATED)
async def quick_drop_text(
    payload: QuickDropTextRequest,
    database: SqlClient = Depends(resolve_db_client),
    user: dict = Depends(get_current_user),
):
    text = payload.text.strip()
    if "BEGIN:VEVENT" in text:
        candidates = await _read_calendar(database, user["uid"], text)
    else:
        candidates = await run_slow(
            extract_candidates,
            database,
            user["uid"],
            source="quick_drop",
            source_label=payload.source_label,
            text=text,
            max_items=10,
        )
    created = await asyncio.to_thread(
        ingest_candidates,
        database,
        user["uid"],
        source="quick_drop",
        source_ref_id=None,
        source_label=payload.source_label,
        raw_excerpt=text[:500],
        candidates=candidates,
        force_auto_apply=payload.auto_apply,
    )
    _invalidate(user["uid"])
    await broadcast_data_change(user["uid"], "intake", "create", None)
    return created


@router.post("/quick-drop-file", response_model=list[IntakeItemResponse], status_code=status.HTTP_201_CREATED)
async def quick_drop_file(
    file: UploadFile = File(...),
    auto_apply: bool | None = Form(default=None),
    database: SqlClient = Depends(resolve_db_client),
    user: dict = Depends(get_current_user),
):
    raw = await file.read()
    if not raw or len(raw) > MAX_DROP_BYTES:
        raise bad_request("File must be non-empty and under 10 MB.")
    filename = (file.filename or "upload").strip()
    lower = filename.lower()
    mime = (file.content_type or "").lower()

    candidates: list[dict] = []
    excerpt = filename
    if lower.endswith(".ics") or "calendar" in mime:
        text = raw.decode("utf-8", errors="replace")
        excerpt = text[:500]
        candidates = await _read_calendar(database, user["uid"], text)
    elif lower.endswith(".pdf") or mime == "application/pdf":
        text = await asyncio.to_thread(extract_pdf_text, raw)
        excerpt = text[:500] or filename
        candidates = await run_slow(
            extract_candidates,
            database,
            user["uid"],
            source="quick_drop",
            source_label=f"PDF: {filename}",
            text=text,
            max_items=12,
        )
    elif mime.startswith("image/") or lower.endswith((".png", ".jpg", ".jpeg", ".webp")):
        b64 = base64.b64encode(raw).decode("ascii")
        img_mime = mime if mime.startswith("image/") else "image/png"
        candidates = await run_slow(
            extract_candidates,
            database,
            user["uid"],
            source="quick_drop",
            source_label=f"Image: {filename}",
            text=f"Extract timetable slots, classes, deadlines, and tasks from {filename}.",
            attachments=[{"mime_type": img_mime, "data_base64": b64}],
            max_items=12,
        )
    else:
        text = raw.decode("utf-8", errors="replace")
        excerpt = text[:500]
        candidates = await run_slow(
            extract_candidates,
            database,
            user["uid"],
            source="quick_drop",
            source_label=filename,
            text=text,
            max_items=10,
        )

    created = await asyncio.to_thread(
        ingest_candidates,
        database,
        user["uid"],
        source="quick_drop",
        source_ref_id=None,
        source_label=filename[:120],
        raw_excerpt=excerpt,
        candidates=candidates,
        force_auto_apply=auto_apply,
    )
    _invalidate(user["uid"])
    await broadcast_data_change(user["uid"], "intake", "create", None)
    return created


@router.post("/{item_id}/approve", response_model=IntakeItemResponse)
async def approve_item(
    item_id: str,
    payload: IntakeApproveRequest | None = None,
    database: SqlClient = Depends(resolve_db_client),
    user: dict = Depends(get_current_user),
):
    approved = await asyncio.to_thread(approve_intake_item, database, user["uid"], item_id, payload)
    if not approved:
        raise not_found("Intake item not found.")
    _invalidate(user["uid"])
    await broadcast_data_change(user["uid"], "timetable", "approve", item_id)
    return approved


@router.post("/{item_id}/dismiss", response_model=IntakeItemResponse)
async def dismiss_item(
    item_id: str,
    database: SqlClient = Depends(resolve_db_client),
    user: dict = Depends(get_current_user),
):
    dismissed = await asyncio.to_thread(dismiss_intake_item, database, user["uid"], item_id)
    if not dismissed:
        raise not_found("Intake item not found.")
    _invalidate(user["uid"])
    await broadcast_data_change(user["uid"], "intake", "dismiss", item_id)
    return dismissed


@router.post("/sync-all")
async def sync_all_sources(
    database: SqlClient = Depends(resolve_db_client),
    user: dict = Depends(get_current_user),
):
    gmail_items, chat_items = await asyncio.gather(
        scan_gmail_for_intake(database, user["uid"]),
        scan_google_chat_for_intake(database, user["uid"]),
    )
    total = len(gmail_items) + len(chat_items)
    if total:
        _invalidate(user["uid"])
        await broadcast_data_change(user["uid"], "intake", "sync", None)
    return {"gmail": len(gmail_items), "google_chat": len(chat_items), "total": total}
