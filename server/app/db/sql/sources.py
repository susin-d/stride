"""Connected sources of the scheduler."""

from __future__ import annotations

from typing import Any

from app.db.sql.table import Table
from app.models import SchedulerSource


def source_to_dict(src: SchedulerSource) -> dict[str, Any]:
    return {
        "id": src.id,
        "provider": src.provider,
        "label": src.label,
        "enabled": bool(src.enabled),
        "auto_apply": bool(src.auto_apply),
        "sync_interval_minutes": src.sync_interval_minutes,
        "encrypted_config": src.encrypted_config,
        "webhook_token_hash": src.webhook_token_hash,
        "last_synced_at": src.last_synced_at.isoformat() if src.last_synced_at else None,
        "last_error": src.last_error,
        "deleted": bool(src.deleted),
        "deleted_at": src.deleted_at.isoformat() if src.deleted_at else None,
        "created_at": src.created_at.isoformat() if src.created_at else "",
        "updated_at": src.updated_at.isoformat() if src.updated_at else "",
    }


SOURCES = Table(
    SchedulerSource,
    source_to_dict,
    writable=frozenset(
        {
            "provider", "label", "enabled", "auto_apply", "sync_interval_minutes", "encrypted_config",
            "webhook_token_hash", "last_synced_at", "last_error",
        }
    ),
)
