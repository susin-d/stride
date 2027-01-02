"""Business logic for Trash / Recently Deleted items and automatic 30-day purge."""

from __future__ import annotations

import logging

from app.db import SqlClient
from app.repositories.trash import TRASH_RETENTION_DAYS, TRASH_SPECS, TrashRepository
from app.schemas.trash import TrashItemResponse, TrashListResponse
from app.services.scheduler import task_blocks
from app.services.workspace_cache import forget_cached_records

logger = logging.getLogger(__name__)


def validate_kind(kind: str | None) -> str | None:
    if kind is None or kind == "":
        return None
    if kind not in TRASH_SPECS:
        raise ValueError(f"Unsupported trash record kind: {kind!r}")
    return kind


def list_trash(
    database: SqlClient,
    user_id: str,
    *,
    kind: str | None = None,
    query: str | None = None,
    limit: int = 200,
) -> TrashListResponse:
    validated_kind = validate_kind(kind)
    items, counts = TrashRepository(database).list_deleted(
        user_id, kind=validated_kind, query=query, limit=limit
    )
    return TrashListResponse(
        items=[TrashItemResponse(**item) for item in items],
        counts=counts,
        total=sum(counts.values()),
        retention_days=TRASH_RETENTION_DAYS,
    )


def restore_item(database: SqlClient, user_id: str, kind: str, record_id: str) -> bool:
    validated_kind = validate_kind(kind)
    assert validated_kind is not None
    if validated_kind == "todos":
        restored = task_blocks.restore_task(database, user_id, record_id)
    else:
        restored = TrashRepository(database).restore(user_id, validated_kind, record_id)
    if restored:
        resource = TRASH_SPECS[validated_kind].cache_resource
        if resource:
            forget_cached_records(user_id, resource)
        else:
            forget_cached_records(user_id)
    return restored


def purge_item(database: SqlClient, user_id: str, kind: str, record_id: str) -> bool:
    validated_kind = validate_kind(kind)
    assert validated_kind is not None
    purged = TrashRepository(database).purge_one(user_id, validated_kind, record_id)
    if purged:
        resource = TRASH_SPECS[validated_kind].cache_resource
        if resource:
            forget_cached_records(user_id, resource)
    return purged


def empty_trash(database: SqlClient, user_id: str, *, kind: str | None = None) -> int:
    validated_kind = validate_kind(kind)
    purged = TrashRepository(database).empty_trash(user_id, kind=validated_kind)
    if purged:
        if validated_kind:
            resource = TRASH_SPECS[validated_kind].cache_resource
            if resource:
                forget_cached_records(user_id, resource)
        else:
            resources = [spec.cache_resource for spec in TRASH_SPECS.values() if spec.cache_resource]
            forget_cached_records(user_id, *resources)
    return purged


def purge_expired_trash(
    database: SqlClient,
    *,
    days: int = TRASH_RETENTION_DAYS,
    limit: int = 500,
) -> int:
    """Purge soft-deleted records older than ``days`` across all users."""
    purged = TrashRepository(database).purge_expired(days=days, limit=limit)
    if purged:
        logger.info("Purged %d expired trash records older than %d days.", purged, days)
    return purged
