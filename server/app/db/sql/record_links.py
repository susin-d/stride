"""Links between two workspace records."""

from __future__ import annotations

from typing import Any

from sqlalchemy import and_, case, func, or_, select, union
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
    # "projects" sorts between "milestones" and "todos", so it is on another side in each kind of link.
    # A single UNION deduplicates tasks linked both directly and through a milestone, and SQL aggregates
    # totals so only one row per project crosses the wire.
    linked_tasks = (
        select(
            RecordLink.a_id.label("project_id"),
            Todo.id.label("todo_id"),
            Todo.completed.label("completed"),
        )
        .join(Todo, Todo.id == RecordLink.b_id)
        .where(
            RecordLink.user_id == user_id,
            RecordLink.a_kind == "projects",
            RecordLink.b_kind == "todos",
            RecordLink.a_id.in_(project_ids),
            Todo.user_id == user_id,
            Todo.deleted.is_(False),
        )
    )
    milestone_tasks = (
        select(
            RecordLink.b_id.label("project_id"),
            Todo.id.label("todo_id"),
            Todo.completed.label("completed"),
        )
        .join(Milestone, Milestone.id == RecordLink.a_id)
        .join(Todo, Todo.milestone_id == Milestone.id)
        .where(
            RecordLink.user_id == user_id,
            RecordLink.a_kind == "milestones",
            RecordLink.b_kind == "projects",
            RecordLink.b_id.in_(project_ids),
            Milestone.user_id == user_id,
            Milestone.deleted.is_(False),
            Todo.user_id == user_id,
            Todo.deleted.is_(False),
        )
    )
    distinct_tasks = union(linked_tasks, milestone_tasks).subquery()
    summary = (
        select(
            distinct_tasks.c.project_id,
            func.count(distinct_tasks.c.todo_id),
            func.coalesce(func.sum(case((distinct_tasks.c.completed.is_(True), 1), else_=0)), 0),
        )
        .group_by(distinct_tasks.c.project_id)
    )
    return {project_id: (int(total), int(done)) for project_id, total, done in session.execute(summary)}
