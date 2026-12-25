"""Workspace insight helpers — single responsibility: deadline and dashboard insights."""

from datetime import date, datetime, timedelta, timezone, tzinfo
from typing import Any

from app.db import SqlClient

from app.services.eve.workspace_records import _all_records, _record_text, first_records, open_first
from app.services.user_time import user_zone

_UPCOMING_DAYS = 14
_STALE_DAYS = 14


def _parse_date(value: Any) -> datetime | None:
    if not value:
        return None
    if isinstance(value, datetime):
        return value
    if isinstance(value, date):
        return datetime.combine(value, datetime.min.time(), tzinfo=timezone.utc)
    if isinstance(value, str):
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
            return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
        except ValueError:
            return None
    return None



def _deadline_entries(records: dict[str, list[dict[str, Any]]], zone: tzinfo) -> list[dict[str, Any]]:
    """Dates of tasks, jobs, hackathons, milestones and payments, earliest first; ``done`` marks finished ones."""
    entries = []
    for todo in records["todos"]:
        due = _parse_date(todo.get("due_date"))
        if due:
            entries.append({
                "resource": "todos", "id": todo["id"], "title": todo.get("title"), "date": due.isoformat(),
                "done": bool(todo.get("completed")),
            })
    for job in records["jobs"]:
        for field in ("deadline", "interview_date"):
            due = _parse_date(job.get(field))
            if due:
                entries.append({"resource": "jobs", "id": job["id"], "title": f"{job.get('role')} at {job.get('company')}", "date": due.isoformat(), "kind": field})
    for hackathon in records["hackathons"]:
        starts = _parse_date(hackathon.get("starts_at"))
        if starts:
            entries.append({"resource": "hackathons", "id": hackathon["id"], "title": hackathon.get("title"), "date": starts.astimezone(zone).isoformat()})
    for resource in ("milestones", "payments"):
        for record in records.get(resource, []):
            due = _parse_date(record.get("due_date"))
            if due:
                entries.append({
                    "resource": resource, "id": record["id"], "title": record.get("title"), "date": due.isoformat(),
                    "done": bool(record.get("completed")),
                })
    return sorted(entries, key=lambda item: item["date"])


def _overdue_tasks(records: dict[str, list[dict[str, Any]]], today: str) -> dict[str, Any]:
    """Open tasks due before today, the longest overdue first."""
    overdue = [todo for todo in records["todos"] if not todo.get("completed") and (todo.get("due_date") or today) < today]
    return first_records(sorted(overdue, key=lambda todo: todo["due_date"]), "tasks")


def _stale_projects(records: dict[str, list[dict[str, Any]]], now: datetime) -> dict[str, Any]:
    cutoff = now - timedelta(days=_STALE_DAYS)
    stale = [
        project for project in records["projects"]
        if project.get("status") != "Completed" and (_parse_date(project.get("updated_at")) or now) < cutoff
    ]
    return first_records(stale, "projects")


def _workspace_insight(database: SqlClient, user_id: str, kind: str, date_value: str | None = None, query: str | None = None) -> dict[str, Any]:
    records = _all_records(database, user_id)
    zone = user_zone(database, user_id)
    now = datetime.now(timezone.utc)
    today = now.astimezone(zone).date()
    deadlines = _deadline_entries(records, zone)
    upcoming = [item for item in deadlines if item["date"][:10] >= today.isoformat() and not item.get("done")]
    if kind == "summarize_dashboard":
        return {
            "counts": {resource: len(items) for resource, items in records.items()},
            "open_todos": len([todo for todo in records["todos"] if not todo.get("completed")]),
            "unread_notifications": len([item for item in records["notifications"] if item.get("unread")]),
            "upcoming_deadlines": upcoming[:8],
        }
    if kind == "summarize_upcoming_deadlines":
        last_day = (today + timedelta(days=_UPCOMING_DAYS)).isoformat()
        return first_records([item for item in upcoming if item["date"][:10] <= last_day], "deadlines")
    if kind == "find_overdue_tasks":
        return _overdue_tasks(records, today.isoformat())
    if kind == "find_stale_projects":
        return _stale_projects(records, now)
    if kind == "suggest_next_actions":
        return {"basis": {
            "overdue": _overdue_tasks(records, today.isoformat()),
            "deadlines": upcoming[:5],
            "stale_projects": _stale_projects(records, now),
        }}
    if kind == "export_workspace_summary":
        return {"summary": {resource: first_records(open_first(items)) for resource, items in records.items()}}
    if kind in ("summarize_calendar_day", "filter_calendar_events"):
        day = date_value or today.isoformat()
        events = [{"resource": "calendar_events", **event} for event in records["calendar_events"]]
        matches = [item for item in deadlines if item["date"].startswith(day)]
        matches += [event for event in events if event["date"] <= day <= event["end_date"]]
        if query:
            matches = [item for item in matches if query.lower() in _record_text(item)]
        return {"date": day, **first_records(matches, "events")}
    supported_kinds = (
        "summarize_dashboard",
        "summarize_upcoming_deadlines",
        "find_overdue_tasks",
        "find_stale_projects",
        "suggest_next_actions",
        "export_workspace_summary",
        "summarize_calendar_day",
        "filter_calendar_events",
    )
    return {"error": f"Unknown insight kind '{kind}'. Supported kinds: {', '.join(supported_kinds)}."}
