"""Scheduler Intake Queue repository — pure data access."""

from __future__ import annotations

from typing import Any

from app.core.rls import set_rls_user
from app.db import SqlClient
from app.db.sql.intake import INTAKE_ITEMS, intake_item_to_dict, items_of_source_ref
from app.repositories.user_rows import UserRows
from app.schemas.intake import IntakeItemCreate


def _rows(database: SqlClient, user_id: str) -> UserRows:
    return UserRows(database, INTAKE_ITEMS, user_id)


def list_intake_items(
    database: SqlClient, user_id: str, status: str | None = None, limit: int = 50
) -> list[dict[str, Any]]:
    return _rows(database, user_id).list(limit=limit, **({"status": status} if status else {}))


def list_by_source_ref(database: SqlClient, user_id: str, source: str, source_ref_id: str) -> list[dict[str, Any]]:
    """Everything that was made from one message or feed, oldest first."""
    with database.transaction() as session:
        set_rls_user(session, user_id)
        return [intake_item_to_dict(i) for i in items_of_source_ref(session, user_id, source, source_ref_id)]


def find_by_source_ref(database: SqlClient, user_id: str, source: str, source_ref_id: str) -> dict[str, Any] | None:
    if not source_ref_id:
        return None
    found = list_by_source_ref(database, user_id, source, source_ref_id)
    return found[0] if found else None


def get_intake_item(database: SqlClient, user_id: str, item_id: str) -> dict[str, Any] | None:
    return _rows(database, user_id).get(item_id)


def create_intake_item(database: SqlClient, user_id: str, payload: IntakeItemCreate) -> dict[str, Any]:
    return _rows(database, user_id).create(payload.model_dump())


def update_intake_item(
    database: SqlClient, user_id: str, item_id: str, changes: dict[str, Any]
) -> dict[str, Any] | None:
    return _rows(database, user_id).update(item_id, changes)


def delete_intake_item(database: SqlClient, user_id: str, item_id: str) -> bool:
    return _rows(database, user_id).soft_delete(item_id)
