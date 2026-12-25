"""Links between two workspace records."""

from __future__ import annotations

from typing import Any

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from app.db.sql.table import Table
from app.models import Milestone, RecordLink, Todo


def record_link_to_dict(link: RecordLink) -> dict[str, Any]:
    return {"id": link.id, "a_kind": link.a_kind, "a_id": link.a_id, "b_kind": link.b_kind, "b_id": link.b_id}


RECORD_LINKS = Table(
    RecordLink, record_link_to_dict, writable=frozenset({"a_kind", "a_id", "b_kind", "b_id"})
)


def list_links_of(session: Session, user_id: str, kind: str, record_id: str) -> list[dict[str, Any]]:
    """The links on either side of a record, oldest first."""
    statement = (
        select(RecordLink)
        .where(
            RecordLink.user_id == user_id,
            or_(
                and_(RecordLink.a_kind == kind, RecordLink.a_id == record_id),
                and_(RecordLink.b_kind == kind, RecordLink.b_id == record_id),
            ),
        )
        .order_by(RecordLink.created_at, RecordLink.id)
    )
    return [record_link_to_dict(link) for link in session.scalars(statement)]


def count_project_tasks(session: Session, user_id: str, project_ids: list[str]) -> dict[str, tuple[int, int]]:
    """For each project with tasks, how many it has and how many are done.

    Those are the tasks linked to it and the tasks of its linked milestones, each counted once.
    """
    # "projects" sorts between "milestones" and "todos", so it is on another side in each kind of link
    linked_tasks = (
        select(RecordLink.a_id, Todo.id, Todo.completed)
        .join(Todo, Todo.id == RecordLink.b_id)
        .where(RecordLink.a_kind == "projects", RecordLink.b_kind == "todos", RecordLink.a_id.in_(project_ids))
    )
    milestone_tasks = (
        select(RecordLink.b_id, Todo.id, Todo.completed)
        .join(Milestone, Milestone.id == RecordLink.a_id)
        .join(Todo, Todo.milestone_id == Milestone.id)
        .where(
            RecordLink.a_kind == "milestones",
            RecordLink.b_kind == "projects",
            RecordLink.b_id.in_(project_ids),
            Milestone.user_id == user_id,
            Milestone.deleted.is_(False),
        )
    )
    tasks: dict[str, dict[str, bool]] = {}
    for statement in (linked_tasks, milestone_tasks):
        owned = statement.where(
            RecordLink.user_id == user_id, Todo.user_id == user_id, Todo.deleted.is_(False)
        )
        for project_id, todo_id, completed in session.execute(owned):
            tasks.setdefault(project_id, {})[todo_id] = completed
    return {project_id: (len(done), sum(done.values())) for project_id, done in tasks.items()}
