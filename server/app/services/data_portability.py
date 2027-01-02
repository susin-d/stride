"""Full workspace data export (JSON/CSV) and import (JSON/CSV) service."""

from __future__ import annotations

import csv
import io
from typing import Any

from app.core.rls import set_rls_user
from app.db import SqlClient
from app.db.sql.contacts import CONTACTS
from app.db.sql.documents import DOCUMENTS
from app.db.sql.eve_artifacts import EVE_ARTIFACT_SUMMARIES
from app.db.sql.eve_skills import EVE_SKILLS
from app.db.sql.hackathons import HACKATHONS
from app.db.sql.jobs import JOBS
from app.db.sql.milestones import MILESTONES
from app.db.sql.payments import PAYMENTS
from app.db.sql.projects import PROJECTS
from app.db.sql.scheduler import TIMETABLE_BLOCKS
from app.db.sql.todos import TODOS
from app.db.sql.values import utc_now
from app.db.sql.watchlist import WATCHLIST_ITEMS
from app.services.workspace_cache import forget_cached_records

_EXPORT_TABLES = {
    "todos": TODOS,
    "milestones": MILESTONES,
    "projects": PROJECTS,
    "documents": DOCUMENTS,
    "jobs": JOBS,
    "hackathons": HACKATHONS,
    "payments": PAYMENTS,
    "watchlist": WATCHLIST_ITEMS,
    "contacts": CONTACTS,
    "eve_skills": EVE_SKILLS,
    "eve_artifacts": EVE_ARTIFACT_SUMMARIES,
    "timetable_blocks": TIMETABLE_BLOCKS,
}

_IMPORTABLE = {
    "todos": TODOS,
    "milestones": MILESTONES,
    "projects": PROJECTS,
    "documents": DOCUMENTS,
    "jobs": JOBS,
    "hackathons": HACKATHONS,
    "payments": PAYMENTS,
    "watchlist": WATCHLIST_ITEMS,
    "contacts": CONTACTS,
}

_CSV_FIELDS = {
    "todos": ("id", "title", "status", "completed", "priority", "due_date", "duration_minutes", "description"),
    "contacts": ("id", "name", "email", "phone", "company", "role", "category"),
    "payments": ("id", "title", "kind", "amount", "currency", "due_date", "repeats"),
    "jobs": ("id", "company", "role", "status", "location", "work_type", "salary", "applied_date"),
    "projects": ("id", "name", "status", "progress", "lifecycle_phase", "github_url", "live_url"),
}


def export_workspace_bundle(database: SqlClient, user_id: str) -> dict[str, Any]:
    data: dict[str, list[dict[str, Any]]] = {}
    with database.transaction() as session:
        set_rls_user(session, user_id)
        for name, table in _EXPORT_TABLES.items():
            rows = table.list(session, user_id, limit=2000)
            data[name] = [table.to_dict(r) for r in rows]
    return {
        "version": 1,
        "exported_at": utc_now().isoformat(),
        "counts": {k: len(v) for k, v in data.items()},
        "data": data,
    }


def export_resource_csv(database: SqlClient, user_id: str, resource: str) -> str:
    if resource not in _CSV_FIELDS:
        raise ValueError(f"CSV export is not supported for {resource!r}.")
    table = _EXPORT_TABLES[resource]
    fields = _CSV_FIELDS[resource]
    with database.transaction() as session:
        set_rls_user(session, user_id)
        rows = [table.to_dict(r) for r in table.list(session, user_id, limit=5000)]

    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=list(fields), extrasaction="ignore")
    writer.writeheader()
    for row in rows:
        writer.writerow({k: row.get(k, "") for k in fields})
    return buf.getvalue()


def import_workspace_bundle(database: SqlClient, user_id: str, data: dict[str, Any]) -> dict[str, int]:
    """Import records from a Stride export bundle; returns counts imported per resource."""
    payload = data.get("data") if isinstance(data.get("data"), dict) else data
    imported: dict[str, int] = {}
    with database.transaction() as session:
        set_rls_user(session, user_id)
        for name, table in _IMPORTABLE.items():
            records = payload.get(name)
            if not isinstance(records, list):
                continue
            count = 0
            for item in records[:1000]:
                if not isinstance(item, dict):
                    continue
                table.insert(session, user_id, item)
                count += 1
            if count:
                imported[name] = count
    if imported:
        forget_cached_records(user_id, *imported.keys())
    return imported


def import_csv_todos(database: SqlClient, user_id: str, csv_text: str) -> int:
    """Import tasks from CSV text (expects a 'title' column)."""
    reader = csv.DictReader(io.StringIO(csv_text))
    count = 0
    with database.transaction() as session:
        set_rls_user(session, user_id)
        for row in reader:
            if count >= 1000:
                break
            title = (row.get("title") or row.get("Title") or row.get("CONTENT") or "").strip()
            if not title:
                continue
            priority = (row.get("priority") or "medium").strip().lower()
            if priority not in ("low", "medium", "high", "urgent"):
                priority = "medium"
            status = (row.get("status") or "todo").strip().lower()
            completed = str(row.get("completed") or "").strip().lower() in ("true", "1", "yes") or status == "done"
            TODOS.insert(
                session,
                user_id,
                {
                    "title": title[:255],
                    "priority": priority,
                    "status": "done" if completed else (status or "todo"),
                    "completed": completed,
                    "due_date": (row.get("due_date") or row.get("due") or "").strip() or None,
                    "description": (row.get("description") or row.get("notes") or "").strip(),
                },
            )
            count += 1
    if count:
        forget_cached_records(user_id, "todos")
    return count
