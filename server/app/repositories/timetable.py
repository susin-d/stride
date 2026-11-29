"""Timetable & scheduler preferences repository — pure data access."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from app.db import SERVER_TIMESTAMP, SqlClient
from app.repositories.helpers import restore_payload, soft_delete_payload
from app.schemas.scheduler import SchedulerPreferences, TimetableBlockCreate, TimetableBlockUpdate


def _blocks_collection(database: SqlClient, user_id: str):
    return database.collection("users").document(user_id).collection("timetable_blocks")


def _settings_doc(database: SqlClient, user_id: str):
    return database.collection("users").document(user_id).collection("settings").document("scheduler")


def _serialize_payload(values: dict[str, Any]) -> dict[str, Any]:
    out = dict(values)
    for key in ("start_at", "end_at"):
        val = out.get(key)
        if val is not None and hasattr(val, "isoformat"):
            out[key] = val.isoformat()
    return out


def list_blocks(
    database: SqlClient,
    user_id: str,
    start_at: datetime | None = None,
    end_at: datetime | None = None,
) -> list[dict[str, Any]]:
    rows = []
    for snap in _blocks_collection(database, user_id).stream():
        data = dict(snap.to_dict() or {})
        if data.get("deleted"):
            continue
        data["id"] = snap.id
        if start_at or end_at:
            b_start_raw = data.get("start_at")
            b_end_raw = data.get("end_at")
            try:
                b_start = datetime.fromisoformat(str(b_start_raw).replace("Z", "+00:00"))
                b_end = datetime.fromisoformat(str(b_end_raw).replace("Z", "+00:00"))
                if b_start.tzinfo is None:
                    b_start = b_start.replace(tzinfo=timezone.utc)
                if b_end.tzinfo is None:
                    b_end = b_end.replace(tzinfo=timezone.utc)
                # Keep recurring routines regardless of base date so service can expand them
                if not data.get("recurrence_rule"):
                    if end_at and b_start >= end_at:
                        continue
                    if start_at and b_end <= start_at:
                        continue
            except Exception:
                pass
        rows.append(data)
    rows.sort(key=lambda item: str(item.get("start_at") or ""))
    return rows


def get_block(database: SqlClient, user_id: str, block_id: str) -> dict[str, Any] | None:
    snap = _blocks_collection(database, user_id).document(block_id).get()
    if not snap.exists:
        return None
    data = dict(snap.to_dict() or {})
    if data.get("deleted"):
        return None
    data["id"] = snap.id
    return data


def create_block(database: SqlClient, user_id: str, payload: TimetableBlockCreate) -> dict[str, Any]:
    ref = _blocks_collection(database, user_id).document()
    now = datetime.now(timezone.utc).isoformat()
    data = _serialize_payload(payload.model_dump(mode="python"))
    ref.set({**data, "created_at": SERVER_TIMESTAMP, "updated_at": SERVER_TIMESTAMP})
    return {"id": ref.id, **data, "created_at": now, "updated_at": now}


def update_block(
    database: SqlClient,
    user_id: str,
    block_id: str,
    changes: TimetableBlockUpdate,
) -> dict[str, Any] | None:
    ref = _blocks_collection(database, user_id).document(block_id)
    snap = ref.get()
    if not snap.exists:
        return None
    existing = snap.to_dict() or {}
    if existing.get("deleted"):
        return None
    data = _serialize_payload(changes.model_dump(exclude_unset=True, mode="python"))
    ref.update({**data, "updated_at": SERVER_TIMESTAMP})
    updated = dict(ref.get().to_dict() or {})
    updated["id"] = block_id
    return updated


def delete_block(database: SqlClient, user_id: str, block_id: str) -> bool:
    ref = _blocks_collection(database, user_id).document(block_id)
    if not ref.get().exists:
        return False
    ref.update(soft_delete_payload())
    return True


def restore_block(database: SqlClient, user_id: str, block_id: str) -> bool:
    ref = _blocks_collection(database, user_id).document(block_id)
    if not ref.get().exists:
        return False
    ref.update(restore_payload())
    return True


def get_preferences(database: SqlClient, user_id: str) -> SchedulerPreferences:
    snap = _settings_doc(database, user_id).get()
    if not snap.exists:
        return SchedulerPreferences()
    data = snap.to_dict() or {}
    try:
        return SchedulerPreferences(**data)
    except Exception:
        return SchedulerPreferences()


def save_preferences(database: SqlClient, user_id: str, prefs: SchedulerPreferences) -> SchedulerPreferences:
    _settings_doc(database, user_id).set(
        {**prefs.model_dump(mode="python"), "updated_at": SERVER_TIMESTAMP},
        merge=True,
    )
    return prefs
