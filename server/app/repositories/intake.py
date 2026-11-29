"""Scheduler Intake Queue repository — pure data access."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from app.db import FieldFilter, SERVER_TIMESTAMP, SqlClient
from app.repositories.helpers import soft_delete_payload
from app.schemas.intake import IntakeItemCreate


def _intake_collection(database: SqlClient, user_id: str):
    return database.collection("users").document(user_id).collection("scheduler_intake_items")


def _serialize(values: dict[str, Any]) -> dict[str, Any]:
    out = dict(values)
    for k in ("start_at", "end_at"):
        val = out.get(k)
        if val is not None and hasattr(val, "isoformat"):
            out[k] = val.isoformat()
    return out


def list_intake_items(
    database: SqlClient,
    user_id: str,
    status: str | None = None,
    limit: int = 50,
) -> list[dict[str, Any]]:
    coll = _intake_collection(database, user_id)
    q = coll.where(filter=FieldFilter("status", "==", status)) if status else coll
    rows = []
    for snap in q.limit(limit).stream():
        data = dict(snap.to_dict() or {})
        if data.get("deleted"):
            continue
        data["id"] = snap.id
        rows.append(data)
    return rows


def find_by_source_ref(
    database: SqlClient,
    user_id: str,
    source: str,
    source_ref_id: str,
) -> dict[str, Any] | None:
    if not source_ref_id:
        return None
    coll = _intake_collection(database, user_id)
    for snap in coll.where(filter=FieldFilter("source_ref_id", "==", source_ref_id)).stream():
        data = dict(snap.to_dict() or {})
        if not data.get("deleted") and data.get("source") == source:
            data["id"] = snap.id
            return data
    return None


def get_intake_item(database: SqlClient, user_id: str, item_id: str) -> dict[str, Any] | None:
    snap = _intake_collection(database, user_id).document(item_id).get()
    if not snap.exists:
        return None
    data = dict(snap.to_dict() or {})
    if data.get("deleted"):
        return None
    data["id"] = snap.id
    return data


def create_intake_item(database: SqlClient, user_id: str, payload: IntakeItemCreate) -> dict[str, Any]:
    ref = _intake_collection(database, user_id).document()
    now = datetime.now(timezone.utc).isoformat()
    data = _serialize(payload.model_dump(mode="python"))
    ref.set({**data, "created_at": SERVER_TIMESTAMP, "updated_at": SERVER_TIMESTAMP})
    return {"id": ref.id, **data, "created_at": now, "updated_at": now}


def update_intake_item(database: SqlClient, user_id: str, item_id: str, changes: dict[str, Any]) -> dict[str, Any] | None:
    ref = _intake_collection(database, user_id).document(item_id)
    snap = ref.get()
    if not snap.exists or (snap.to_dict() or {}).get("deleted"):
        return None
    ref.update({**_serialize(changes), "updated_at": SERVER_TIMESTAMP})
    updated = dict(ref.get().to_dict() or {})
    updated["id"] = item_id
    return updated


def delete_intake_item(database: SqlClient, user_id: str, item_id: str) -> bool:
    ref = _intake_collection(database, user_id).document(item_id)
    if not ref.get().exists:
        return False
    ref.update(soft_delete_payload())
    return True
