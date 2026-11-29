"""SQL handlers for 'users/{user_id}/scheduler_sources'."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.sql._shared import coerce_model_value
from app.db.sql.query import SqlSnapshot
from app.models import SchedulerSource

if TYPE_CHECKING:
    from app.db.sql.query import SqlQuery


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


def get_source_doc(session: Session, user_id: str, doc_id: str) -> SqlSnapshot:
    src = session.get(SchedulerSource, doc_id)
    if not src or src.user_id != user_id:
        return SqlSnapshot(doc_id, None, exists=False)
    return SqlSnapshot(doc_id, source_to_dict(src))


def set_source_doc(
    session: Session,
    user_id: str,
    doc_id: str,
    data: dict[str, Any],
    merge: bool = False,
) -> None:
    src = session.get(SchedulerSource, doc_id)
    if not src:
        src = SchedulerSource(
            id=doc_id,
            user_id=user_id,
            provider=str(data.get("provider") or "webhook"),
            label=str(data.get("label") or "Source"),
            enabled=bool(data.get("enabled", True)),
            auto_apply=bool(data.get("auto_apply", False)),
            sync_interval_minutes=int(data.get("sync_interval_minutes") or 30),
            encrypted_config=str(data.get("encrypted_config") or ""),
            webhook_token_hash=data.get("webhook_token_hash"),
            last_synced_at=coerce_model_value("last_synced_at", data.get("last_synced_at")),
            last_error=data.get("last_error"),
        )
        session.add(src)
    else:
        if src.user_id != user_id:
            raise PermissionError("Not owner")
        _ALLOWED = {
            "label",
            "enabled",
            "auto_apply",
            "sync_interval_minutes",
            "encrypted_config",
            "webhook_token_hash",
            "last_synced_at",
            "last_error",
            "deleted",
            "deleted_at",
        }
        for k, val in data.items():
            if k in _ALLOWED and hasattr(src, k):
                setattr(src, k, coerce_model_value(k, val))
    session.commit()


def delete_source_doc(session: Session, doc_id: str, user_id: str | None = None) -> None:
    src = session.get(SchedulerSource, doc_id)
    if not src:
        return
    if user_id is not None and src.user_id != user_id:
        return
    session.delete(src)
    session.commit()


def query_sources(session: Session, user_id: str, query: SqlQuery) -> list[SqlSnapshot]:
    stmt = select(SchedulerSource).where(SchedulerSource.user_id == user_id)
    has_deleted = any(f[0] == "deleted" for f in query.filters)
    if not has_deleted:
        stmt = stmt.where(SchedulerSource.deleted == False)  # noqa: E712
    for field, op, val in query.filters:
        if field == "enabled" and op in ("==", "="):
            stmt = stmt.where(SchedulerSource.enabled == val)
        elif field == "provider" and op in ("==", "="):
            stmt = stmt.where(SchedulerSource.provider == val)
    stmt = stmt.order_by(SchedulerSource.created_at.desc(), SchedulerSource.id.desc())
    if query._limit:
        stmt = stmt.limit(query._limit)
    rows = session.scalars(stmt).all()
    return [SqlSnapshot(row.id, source_to_dict(row)) for row in rows]
