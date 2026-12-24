"""Hybrid Triage Queue: conflict checking, deduplication, auto-apply routing, and 1-click approve."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any

from app.db import SqlClient
from app.repositories import intake as intake_repo
from app.repositories import timetable as timetable_repo
from app.repositories import todos as todos_repo
from app.repositories.eve_schedules import EveScheduleRepository
from app.schemas.eve_schedule import EveScheduleCreate
from app.schemas.intake import IntakeApproveRequest, IntakeItemCreate
from app.schemas.scheduler import AutoPlanRequest, TimetableBlockCreate
from app.schemas.todo import TodoCreate
from app.services.scheduler import expand_recurring_blocks, parse_dt, plan_schedule
from app.services.workspace_cache import forget_cached_records


def check_conflicts(
    database: SqlClient,
    user_id: str,
    start_at: datetime | None,
    end_at: datetime | None,
) -> list[str]:
    if not start_at or not end_at or end_at <= start_at:
        return []
    zone = timetable_repo.get_preferences(database, user_id).zone
    blocks = expand_recurring_blocks(
        timetable_repo.list_blocks(database, user_id, start_at, end_at),
        start_at,
        end_at,
        zone,
    )
    conflicts: list[str] = []
    for blk in blocks:
        s, e = parse_dt(blk.get("start_at")), parse_dt(blk.get("end_at"))
        if s and e and s < end_at and e > start_at:
            conflicts.append(str(blk.get("title") or "Existing block"))
    return conflicts


def _commit_item(
    database: SqlClient,
    user_id: str,
    item: dict[str, Any],
    *,
    auto_slot: bool = True,
) -> str | None:
    kind = str(item.get("proposed_kind") or "todo")
    title = str(item.get("title") or "").strip()[:300]
    if not title:
        return None

    if kind == "timetable_block" and item.get("start_at"):
        s_dt = parse_dt(item.get("start_at"))
        e_dt = parse_dt(item.get("end_at")) or (
            s_dt + timedelta(minutes=int(item.get("duration_minutes") or 60)) if s_dt else None
        )
        if s_dt and e_dt and e_dt > s_dt:
            created = timetable_repo.create_block(
                database,
                user_id,
                TimetableBlockCreate(
                    title=title[:255],
                    description=str(item.get("notes") or "")[:4000],
                    block_type="event",
                    all_day=bool((item.get("payload") or {}).get("all_day")),
                    start_at=s_dt,
                    end_at=e_dt,
                    source=str(item.get("source") or "intake"),
                    source_ref_id=item.get("source_ref_id"),
                ),
            )
            forget_cached_records(user_id)
            return created["id"]

    if kind == "eve_schedule" and item.get("start_at"):
        created = EveScheduleRepository(database, user_id).create(
            EveScheduleCreate(
                title=title[:120],
                prompt=str(item.get("notes") or title)[:2000],
                schedule_type="one_time",
                action_type="chat_prompt",
                execute_at=str(item.get("start_at")),
            )
        )
        forget_cached_records(user_id, "eve_schedules")
        return created["id"]

    # Default: create Todo (and optionally auto-slot it into timetable)
    parsed_due: date | None = None
    if item.get("due_date"):
        try:
            parsed_due = date.fromisoformat(str(item["due_date"])[:10])
        except ValueError:
            parsed_due = None
    created_todo = todos_repo.create_todo(
        database,
        user_id,
        TodoCreate(
            title=title,
            due_date=parsed_due,
            priority=str(item.get("priority") or "medium"),
            duration_minutes=int(item.get("duration_minutes") or 30),
            source=str(item.get("source") or "intake"),
            source_ref_id=item.get("source_ref_id"),
        ),
    )
    if auto_slot:
        plan_schedule(
            database,
            user_id,
            AutoPlanRequest(
                start_date=parsed_due.isoformat() if parsed_due else None,
                days=7,
                dry_run=False,
                todo_ids=[created_todo.id],
            ),
        )
    forget_cached_records(user_id, "todos")
    return created_todo.id


def stage_candidate(
    database: SqlClient,
    user_id: str,
    candidate: dict[str, Any],
    *,
    source: str,
    source_ref_id: str | None,
    source_label: str,
    raw_excerpt: str,
    auto_apply: bool,
) -> dict[str, Any] | None:
    """Put one item in the Triage Queue, and apply it right away with ``auto_apply``."""
    title = str(candidate.get("title") or "").strip()[:300]
    if not title:
        return None
    s_dt = parse_dt(candidate.get("start_at"))
    e_dt = parse_dt(candidate.get("end_at"))
    if s_dt and not e_dt:
        e_dt = s_dt + timedelta(minutes=int(candidate.get("duration_minutes") or 30))

    item_payload = IntakeItemCreate(
        source=source,
        source_ref_id=source_ref_id,
        source_label=source_label[:255],
        raw_excerpt=raw_excerpt[:1000],
        proposed_kind=str(candidate.get("proposed_kind") or ("timetable_block" if s_dt else "todo")),
        title=title,
        notes=str(candidate.get("notes") or "")[:4000],
        due_date=str(candidate["due_date"])[:10] if candidate.get("due_date") else None,
        start_at=s_dt,
        end_at=e_dt,
        duration_minutes=max(5, min(480, int(candidate.get("duration_minutes") or 30))),
        priority=str(candidate.get("priority") or "medium"),
        confidence=max(0.0, min(1.0, float(candidate.get("confidence") or 0.8))),
        conflict_summary=check_conflicts(database, user_id, s_dt, e_dt),
        status="auto_applied" if auto_apply else "pending",
        payload=candidate,
    )
    saved = intake_repo.create_intake_item(database, user_id, item_payload)
    if not auto_apply:
        return saved
    target_id = _commit_item(database, user_id, saved, auto_slot=True)
    if not target_id:
        return saved
    return intake_repo.update_intake_item(database, user_id, saved["id"], {"target_record_id": target_id}) or saved


def ingest_candidates(
    database: SqlClient,
    user_id: str,
    *,
    source: str,
    source_ref_id: str | None,
    source_label: str,
    raw_excerpt: str,
    candidates: list[dict[str, Any]],
    force_auto_apply: bool | None = None,
) -> list[dict[str, Any]]:
    """Deduplicate, check conflicts, and either auto-apply or stage in Triage Queue."""
    if not candidates:
        return []
    if source_ref_id and intake_repo.find_by_source_ref(database, user_id, source, source_ref_id):
        return []

    prefs = timetable_repo.get_preferences(database, user_id)
    auto_apply = (
        force_auto_apply
        if force_auto_apply is not None
        else bool(prefs.auto_apply_sources.get(source, False))
    )

    created_rows: list[dict[str, Any]] = []
    for idx, candidate in enumerate(candidates):
        saved = stage_candidate(
            database,
            user_id,
            candidate,
            source=source,
            source_ref_id=f"{source_ref_id}:{idx}" if source_ref_id and len(candidates) > 1 else source_ref_id,
            source_label=source_label,
            raw_excerpt=raw_excerpt,
            auto_apply=auto_apply,
        )
        if saved:
            created_rows.append(saved)
    return created_rows


def approve_intake_item(
    database: SqlClient,
    user_id: str,
    item_id: str,
    overrides: IntakeApproveRequest | None = None,
) -> dict[str, Any] | None:
    existing = intake_repo.get_intake_item(database, user_id, item_id)
    if not existing:
        return None
    merged = dict(existing)
    if overrides:
        for k, v in overrides.model_dump(exclude_unset=True).items():
            if k != "auto_slot" and v is not None:
                merged[k] = v
    auto_slot = overrides.auto_slot if overrides else True
    target_id = _commit_item(database, user_id, merged, auto_slot=auto_slot)
    return intake_repo.update_intake_item(
        database,
        user_id,
        item_id,
        {
            "status": "approved",
            "target_record_id": target_id,
            "title": merged.get("title"),
            "proposed_kind": merged.get("proposed_kind"),
            "start_at": merged.get("start_at"),
            "end_at": merged.get("end_at"),
            "duration_minutes": merged.get("duration_minutes"),
            "priority": merged.get("priority"),
        },
    )


def dismiss_intake_item(database: SqlClient, user_id: str, item_id: str) -> dict[str, Any] | None:
    return intake_repo.update_intake_item(database, user_id, item_id, {"status": "dismissed"})
