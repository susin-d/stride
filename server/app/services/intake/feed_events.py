"""Calendar feeds: every sync brings all events again, so each one is matched with what it created before."""

from __future__ import annotations

import hashlib
from typing import Any

from app.db import SqlClient
from app.repositories import intake as intake_repo
from app.repositories import timetable as timetable_repo
from app.schemas.scheduler import TimetableBlockUpdate
from app.services.intake.triage import check_conflicts, stage_candidate
from app.services.scheduler import parse_dt, update_block

_SOURCE = "ics_feed"
_COMPARED_FIELDS = ("title", "notes", "start_at", "end_at")


def _same(event: dict[str, Any], other: dict[str, Any]) -> bool:
    return all(event.get(name) == other.get(name) for name in _COMPARED_FIELDS)


def _event_key(event: dict[str, Any]) -> str:
    """A changed date of a repeating event has the UID of that event, and names the date it replaces."""
    uid = event.get("external_uid")
    if not uid:
        return f"{event.get('title')}|{event.get('start_at')}"
    return f"{uid}|{event.get('recurrence_id') or ''}"


def _key_of_item(item: dict[str, Any], events: list[dict[str, Any]]) -> str:
    stored = item["payload"]
    if "recurrence_id" not in stored:
        # Saved before changed dates were told apart: go by the content
        for event in events:
            if event.get("external_uid") == stored.get("external_uid") and _same(event, stored):
                return _event_key(event)
    return _event_key(stored)


def _apply_change(database: SqlClient, user_id: str, item: dict[str, Any], event: dict[str, Any]) -> dict[str, Any]:
    """Carry over only what the feed changed, so that the user's own edits stay."""
    changes = {
        name: event[name] for name in _COMPARED_FIELDS if event.get(name) and event[name] != item["payload"].get(name)
    }
    block_id = item["target_record_id"]
    if block_id and changes and timetable_repo.get_block(database, user_id, block_id):
        block_changes = {("description" if name == "notes" else name): value for name, value in changes.items()}
        if "start_at" in changes:
            block_changes["all_day"] = bool(event.get("all_day"))
        update_block(database, user_id, block_id, TimetableBlockUpdate(**block_changes))
    values = {**changes, "payload": event}
    if item["status"] == "pending":
        values["conflict_summary"] = check_conflicts(
            database, user_id, parse_dt(event.get("start_at")), parse_dt(event.get("end_at"))
        )
    return intake_repo.update_intake_item(database, user_id, item["id"], values) or item


def ingest_feed_events(
    database: SqlClient,
    user_id: str,
    *,
    source_id: str,
    source_label: str,
    events: list[dict[str, Any]],
    auto_apply: bool,
) -> list[dict[str, Any]]:
    """Add new events and update changed ones; returns only those."""
    items_by_key: dict[str, list[dict[str, Any]]] = {}
    for item in intake_repo.list_by_source_ref(database, user_id, _SOURCE, f"ics:{source_id}"):
        items_by_key.setdefault(_key_of_item(item, events), []).append(item)

    touched = []
    for event in events:
        key = _event_key(event)
        items = items_by_key.get(key, [])
        if any(_same(event, item["payload"]) for item in items):
            continue
        if items:
            touched += [
                _apply_change(database, user_id, item, event) for item in items if item["status"] != "dismissed"
            ]
            continue
        created = stage_candidate(
            database,
            user_id,
            event,
            source=_SOURCE,
            source_ref_id=f"ics:{source_id}:{hashlib.sha256(key.encode()).hexdigest()[:32]}",
            source_label=source_label,
            raw_excerpt=str(event.get("title") or ""),
            auto_apply=auto_apply,
        )
        if created:
            items_by_key[key] = [created]
            touched.append(created)
    return touched
