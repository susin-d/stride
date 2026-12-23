"""SQL handlers for the 'users/{user_id}/milestones' collection."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from sqlalchemy.orm import Session

from app.db.sql.base import generic_delete_doc, generic_get_doc, generic_query, generic_set_doc
from app.db.sql.query import SqlSnapshot
from app.models import Milestone

if TYPE_CHECKING:
    from app.db.sql.query import SqlQuery


def milestone_to_dict(m: Milestone) -> dict[str, Any]:
    """Serialize Milestone model to snapshot dictionary."""
    return {
        "id": m.id,
        "title": m.title,
        "due_date": m.due_date,
        "progress_current": m.progress_current,
        "progress_target": m.progress_target,
        "progress_unit": m.progress_unit,
        "deleted": m.deleted,
        "deleted_at": m.deleted_at.isoformat() if m.deleted_at else None,
        "created_at": m.created_at.isoformat() if m.created_at else "",
        "updated_at": m.updated_at.isoformat() if m.updated_at else "",
    }


def get_milestone_doc(session: Session, user_id: str, doc_id: str) -> SqlSnapshot:
    """Fetch milestone document by user ID and document ID."""
    return generic_get_doc(session, Milestone, user_id, doc_id, milestone_to_dict)


def set_milestone_doc(
    session: Session,
    user_id: str,
    doc_id: str,
    data: dict[str, Any],
    merge: bool = False,
) -> None:
    """Create or update a milestone document."""
    generic_set_doc(session, Milestone, user_id, doc_id, data, merge)


def delete_milestone_doc(session: Session, doc_id: str, user_id: str | None = None) -> None:
    """Delete a milestone document by ID."""
    generic_delete_doc(session, Milestone, doc_id, user_id)


def query_milestones(session: Session, user_id: str, query: SqlQuery) -> list[SqlSnapshot]:
    """Execute query on the user's milestones collection."""
    return generic_query(session, Milestone, user_id, query, milestone_to_dict)
