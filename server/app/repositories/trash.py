"""Unified data access for soft-deleted workspace records (Trash / Recently Deleted)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import delete, func, or_, select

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
from app.db.sql.record_links import RECORD_LINKS
from app.db.sql.scheduler import TIMETABLE_BLOCKS
from app.db.sql.table import Table
from app.db.sql.todos import TODOS
from app.db.sql.values import utc_now
from app.db.sql.watchlist import WATCHLIST_ITEMS

TRASH_RETENTION_DAYS = 30


@dataclass(frozen=True)
class TrashSpec:
    kind: str
    table: Table
    title_of: Callable[[Any], str]
    subtitle_of: Callable[[Any], str]
    cache_resource: str | None = None
    standalone_only: bool = False


def _join_parts(*parts: Any) -> str:
    return " · ".join(str(p).strip() for p in parts if p is not None and str(p).strip())


def _job_title(row: Any) -> str:
    role = (row.role or "").strip()
    company = (row.company or "").strip()
    if role and company:
        return f"{role} @ {company}"
    return role or company or "Untitled job"


def _payment_subtitle(row: Any) -> str:
    amount = f"{row.currency} {row.amount:g}" if row.amount is not None else None
    return _join_parts(row.kind, amount, f"Due {row.due_date}" if row.due_date else None)


def _event_subtitle(row: Any) -> str:
    start = row.start_at.strftime("%Y-%m-%d %H:%M") if getattr(row, "start_at", None) else None
    return _join_parts(row.block_type, start)


_SPECS: tuple[TrashSpec, ...] = (
    TrashSpec(
        "todos",
        TODOS,
        lambda r: r.title or "Untitled task",
        lambda r: _join_parts(r.priority, r.due_date),
        cache_resource="todos",
    ),
    TrashSpec(
        "milestones",
        MILESTONES,
        lambda r: r.title or "Untitled milestone",
        lambda r: _join_parts(f"Due {r.due_date}" if r.due_date else None),
        cache_resource="milestones",
    ),
    TrashSpec(
        "projects",
        PROJECTS,
        lambda r: r.name or "Untitled project",
        lambda r: _join_parts(r.status, r.lifecycle_phase),
        cache_resource="projects",
    ),
    TrashSpec(
        "documents",
        DOCUMENTS,
        lambda r: r.title or "Untitled document",
        lambda r: _join_parts(r.folder, r.doc_type),
        cache_resource="documents",
    ),
    TrashSpec(
        "jobs",
        JOBS,
        _job_title,
        lambda r: _join_parts(r.status, r.location),
        cache_resource="jobs",
    ),
    TrashSpec(
        "hackathons",
        HACKATHONS,
        lambda r: r.title or "Untitled hackathon",
        lambda r: _join_parts(r.organizer, r.status),
        cache_resource="hackathons",
    ),
    TrashSpec(
        "payments",
        PAYMENTS,
        lambda r: r.title or "Untitled payment",
        _payment_subtitle,
        cache_resource="payments",
    ),
    TrashSpec(
        "watchlist",
        WATCHLIST_ITEMS,
        lambda r: r.title or "Untitled title",
        lambda r: _join_parts(r.kind),
        cache_resource="watchlist",
    ),
    TrashSpec(
        "contacts",
        CONTACTS,
        lambda r: r.name or "Unnamed contact",
        lambda r: _join_parts(r.company, r.email, r.category),
        cache_resource="contacts",
    ),
    TrashSpec(
        "eve_artifacts",
        EVE_ARTIFACT_SUMMARIES,
        lambda r: r.title or "Untitled artifact",
        lambda r: _join_parts(r.kind),
    ),
    TrashSpec(
        "eve_skills",
        EVE_SKILLS,
        lambda r: r.name or "Untitled skill",
        lambda r: f"/{r.command}" if r.command else "",
    ),
    TrashSpec(
        "calendar_events",
        TIMETABLE_BLOCKS,
        lambda r: r.title or "Untitled event",
        _event_subtitle,
        cache_resource="timetable",
        standalone_only=True,
    ),
)

TRASH_SPECS: dict[str, TrashSpec] = {spec.kind: spec for spec in _SPECS}
TRASH_KINDS: tuple[str, ...] = tuple(TRASH_SPECS)


def _as_utc(dt: datetime | None) -> datetime:
    if dt is None:
        return utc_now()
    return dt.astimezone(timezone.utc) if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _deleted_filter(spec: TrashSpec, user_id: str | None = None):
    model = spec.table.model
    clauses = [model.deleted.is_(True)]
    if user_id is not None:
        clauses.append(model.user_id == user_id)
    if spec.standalone_only and hasattr(model, "todo_id"):
        clauses.append(model.todo_id.is_(None))
    return clauses


def _format_item(spec: TrashSpec, row: Any, now: datetime) -> dict[str, Any]:
    deleted_at = _as_utc(getattr(row, "deleted_at", None) or getattr(row, "updated_at", None))
    expires_at = deleted_at + timedelta(days=TRASH_RETENTION_DAYS)
    remaining_seconds = (expires_at - now).total_seconds()
    days_remaining = max(0, int((remaining_seconds + 86399) // 86400))
    return {
        "id": row.id,
        "kind": spec.kind,
        "title": spec.title_of(row),
        "subtitle": spec.subtitle_of(row),
        "deleted_at": deleted_at.isoformat(),
        "expires_at": expires_at.isoformat(),
        "days_remaining": days_remaining,
    }


def _cleanup_record_links(session, user_id: str, kind: str, record_ids: list[str]) -> None:
    if not record_ids:
        return
    model = RECORD_LINKS.model
    session.execute(
        delete(model).where(
            model.user_id == user_id,
            or_(
                (model.a_kind == kind) & model.a_id.in_(record_ids),
                (model.b_kind == kind) & model.b_id.in_(record_ids),
            ),
        )
    )


class TrashRepository:
    def __init__(self, database: SqlClient):
        self._database = database

    def list_deleted(
        self,
        user_id: str,
        *,
        kind: str | None = None,
        query: str | None = None,
        limit: int = 200,
    ) -> tuple[list[dict[str, Any]], dict[str, int]]:
        """List soft-deleted items and per-kind counts in a single transaction."""
        now = utc_now()
        selected_specs = [TRASH_SPECS[kind]] if kind else list(_SPECS)
        needle = (query or "").strip().lower()

        with self._database.transaction() as session:
            set_rls_user(session, user_id)

            counts: dict[str, int] = {}
            for spec in _SPECS:
                model = spec.table.model
                count = session.scalar(
                    select(func.count(model.id)).where(*_deleted_filter(spec, user_id))
                )
                if count:
                    counts[spec.kind] = int(count)

            items: list[dict[str, Any]] = []
            for spec in selected_specs:
                if spec.kind not in counts:
                    continue
                model = spec.table.model
                order_col = getattr(model, "deleted_at", model.updated_at)
                rows = session.scalars(
                    select(model)
                    .where(*_deleted_filter(spec, user_id))
                    .order_by(order_col.desc().nullslast(), model.updated_at.desc())
                    .limit(limit)
                )
                for row in rows:
                    item = _format_item(spec, row, now)
                    if needle and needle not in item["title"].lower() and needle not in item["subtitle"].lower():
                        continue
                    items.append(item)

        items.sort(key=lambda item: item["deleted_at"], reverse=True)
        return items[:limit], counts

    def restore(self, user_id: str, kind: str, record_id: str) -> bool:
        """Restore a soft-deleted record; returns False if it does not exist or is not deleted."""
        spec = TRASH_SPECS[kind]
        with self._database.transaction() as session:
            set_rls_user(session, user_id)
            row = spec.table.find(session, user_id, record_id, include_deleted=True)
            if row is None or not getattr(row, "deleted", False):
                return False
            spec.table.mark_deleted(session, row, False)
            return True

    def purge_one(self, user_id: str, kind: str, record_id: str) -> bool:
        """Permanently delete a single soft-deleted record."""
        spec = TRASH_SPECS[kind]
        model = spec.table.model
        with self._database.transaction() as session:
            set_rls_user(session, user_id)
            row = spec.table.find(session, user_id, record_id, include_deleted=True)
            if row is None or not getattr(row, "deleted", False):
                return False
            if kind == "todos":
                # Also remove soft-deleted timetable blocks that belonged to this task
                session.execute(
                    delete(TIMETABLE_BLOCKS.model).where(
                        TIMETABLE_BLOCKS.model.user_id == user_id,
                        TIMETABLE_BLOCKS.model.todo_id == record_id,
                        TIMETABLE_BLOCKS.model.deleted.is_(True),
                    )
                )
            _cleanup_record_links(session, user_id, kind, [record_id])
            result = session.execute(
                delete(model).where(
                    model.user_id == user_id,
                    model.id == record_id,
                    model.deleted.is_(True),
                )
            )
            return (result.rowcount or 0) > 0

    def empty_trash(self, user_id: str, *, kind: str | None = None) -> int:
        """Permanently delete all soft-deleted records for a user (optionally filtered by kind)."""
        specs = [TRASH_SPECS[kind]] if kind else list(_SPECS)
        purged = 0
        with self._database.transaction() as session:
            set_rls_user(session, user_id)
            for spec in specs:
                model = spec.table.model
                ids = list(
                    session.scalars(
                        select(model.id).where(*_deleted_filter(spec, user_id))
                    )
                )
                if not ids:
                    continue
                if spec.kind == "todos":
                    session.execute(
                        delete(TIMETABLE_BLOCKS.model).where(
                            TIMETABLE_BLOCKS.model.user_id == user_id,
                            TIMETABLE_BLOCKS.model.todo_id.in_(ids),
                            TIMETABLE_BLOCKS.model.deleted.is_(True),
                        )
                    )
                _cleanup_record_links(session, user_id, spec.kind, ids)
                result = session.execute(
                    delete(model).where(
                        model.user_id == user_id,
                        model.id.in_(ids),
                        model.deleted.is_(True),
                    )
                )
                purged += int(result.rowcount or 0)
        return purged

    def purge_expired(self, *, days: int = TRASH_RETENTION_DAYS, limit: int = 500) -> int:
        """Background maintenance: hard-delete records soft-deleted more than ``days`` ago."""
        cutoff = utc_now() - timedelta(days=days)
        total_purged = 0
        with self._database.transaction() as session:
            for spec in _SPECS:
                remaining = limit - total_purged
                if remaining <= 0:
                    break
                model = spec.table.model
                expired_clause = or_(
                    model.deleted_at < cutoff,
                    model.deleted_at.is_(None) & (model.updated_at < cutoff),
                )
                ids = list(
                    session.scalars(
                        select(model.id)
                        .where(model.deleted.is_(True), expired_clause)
                        .limit(remaining)
                    )
                )
                if not ids:
                    continue
                result = session.execute(
                    delete(model).where(model.id.in_(ids), model.deleted.is_(True))
                )
                total_purged += int(result.rowcount or 0)
        return total_purged
