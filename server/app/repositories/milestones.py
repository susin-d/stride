"""Milestone data access — user-defined goals that tasks can be grouped under."""

from app.db import SERVER_TIMESTAMP, SqlClient

from app.repositories.helpers import restore_payload, soft_delete_payload
from app.repositories.pagination import paginate_collection
from app.schemas.milestone import MilestoneCreate, MilestoneResponse, MilestoneUpdate


def _collection(database: SqlClient, user_id: str):
    return database.collection("users").document(user_id).collection("milestones")


def _to_values(milestone: MilestoneCreate | MilestoneUpdate) -> dict:
    return milestone.model_dump(exclude_unset=True, mode="json")


def list_milestones_page(
    database: SqlClient, user_id: str, cursor: str | None, limit: int
) -> tuple[list[MilestoneResponse], str | None, bool]:
    rows, next_cursor, has_more = paginate_collection(_collection(database, user_id), "created_at", cursor, limit)
    return [MilestoneResponse(**row) for row in rows if not row.get("deleted")], next_cursor, has_more


def get_milestone(database: SqlClient, user_id: str, milestone_id: str) -> MilestoneResponse | None:
    snapshot = _collection(database, user_id).document(milestone_id).get()
    data = (snapshot.to_dict() or {}) if snapshot.exists else {}
    if not data or data.get("deleted"):
        return None
    return MilestoneResponse(**{**data, "id": snapshot.id})


def create_milestone(database: SqlClient, user_id: str, milestone: MilestoneCreate) -> MilestoneResponse:
    reference = _collection(database, user_id).document()
    reference.set({**_to_values(milestone), "created_at": SERVER_TIMESTAMP, "updated_at": SERVER_TIMESTAMP})
    return get_milestone(database, user_id, reference.id)


def update_milestone(
    database: SqlClient, user_id: str, milestone_id: str, changes: MilestoneUpdate
) -> MilestoneResponse | None:
    if get_milestone(database, user_id, milestone_id) is None:
        return None
    _collection(database, user_id).document(milestone_id).update(
        {**_to_values(changes), "updated_at": SERVER_TIMESTAMP}
    )
    return get_milestone(database, user_id, milestone_id)


def delete_milestone(database: SqlClient, user_id: str, milestone_id: str) -> bool:
    """Soft-delete; tasks keep their link so a restore brings the grouping back."""
    if get_milestone(database, user_id, milestone_id) is None:
        return False
    _collection(database, user_id).document(milestone_id).update(soft_delete_payload())
    return True


def restore_milestone(database: SqlClient, user_id: str, milestone_id: str) -> MilestoneResponse | None:
    reference = _collection(database, user_id).document(milestone_id)
    if not reference.get().exists:
        return None
    reference.update(restore_payload())
    return get_milestone(database, user_id, milestone_id)
