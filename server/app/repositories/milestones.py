"""Milestone data access — user-defined goals that tasks can be grouped under."""

from app.db import SqlClient
from app.db.sql.milestones import MILESTONES
from app.repositories.user_rows import UserRows
from app.schemas.milestone import MilestoneCreate, MilestoneResponse, MilestoneUpdate


def _rows(database: SqlClient, user_id: str) -> UserRows:
    return UserRows(database, MILESTONES, user_id)


def list_milestones(database: SqlClient, user_id: str) -> list[MilestoneResponse]:
    return [MilestoneResponse(**row) for row in _rows(database, user_id).list()]


def list_milestones_page(
    database: SqlClient, user_id: str, cursor: str | None, limit: int
) -> tuple[list[MilestoneResponse], str | None, bool]:
    rows, next_cursor, has_more = _rows(database, user_id).page(cursor, limit)
    return [MilestoneResponse(**row) for row in rows], next_cursor, has_more


def get_milestone(database: SqlClient, user_id: str, milestone_id: str) -> MilestoneResponse | None:
    row = _rows(database, user_id).get(milestone_id)
    return MilestoneResponse(**row) if row else None


def create_milestone(database: SqlClient, user_id: str, milestone: MilestoneCreate) -> MilestoneResponse:
    return MilestoneResponse(**_rows(database, user_id).create(milestone.model_dump(exclude_unset=True)))


def update_milestone(
    database: SqlClient, user_id: str, milestone_id: str, changes: MilestoneUpdate
) -> MilestoneResponse | None:
    row = _rows(database, user_id).update(milestone_id, changes.model_dump(exclude_unset=True))
    return MilestoneResponse(**row) if row else None


def delete_milestone(database: SqlClient, user_id: str, milestone_id: str) -> bool:
    """Soft-delete; tasks keep their link so a restore brings the grouping back."""
    if get_milestone(database, user_id, milestone_id) is None:
        return False
    return _rows(database, user_id).soft_delete(milestone_id)


def restore_milestone(database: SqlClient, user_id: str, milestone_id: str) -> MilestoneResponse | None:
    _rows(database, user_id).restore(milestone_id)
    return get_milestone(database, user_id, milestone_id)
