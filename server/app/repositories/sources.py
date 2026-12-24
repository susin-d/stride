"""Scheduler Sources repository — encrypts connector configs & hashes webhook secrets."""

from __future__ import annotations

import hashlib
import json
import secrets
from datetime import datetime, timezone
from typing import Any

from app.db import SqlClient
from app.db.sql.sources import SOURCES
from app.repositories.user_rows import UserRows
from app.schemas.sources import SchedulerSourceCreate, SchedulerSourceUpdate
from app.services.oauth import decrypt_google_token, encrypt_google_token


def _rows(database: SqlClient, user_id: str) -> UserRows:
    return UserRows(database, SOURCES, user_id)


def encrypt_config(config: dict[str, Any]) -> str:
    if not config:
        return ""
    return encrypt_google_token(json.dumps(config))


def decrypt_config(raw: str | None) -> dict[str, Any]:
    if not raw:
        return {}
    try:
        return json.loads(decrypt_google_token(raw))
    except Exception:
        return {}


def hash_webhook_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _public_shape(source: dict[str, Any], *, raw_secret: str | None = None) -> dict[str, Any]:
    kept = (
        "id", "provider", "label", "enabled", "auto_apply", "sync_interval_minutes",
        "last_synced_at", "last_error", "created_at", "updated_at",
    )
    return {
        **{name: source[name] for name in kept},
        "webhook_url": f"/api/v1/scheduler/webhooks/{source['id']}" if source["provider"] == "webhook" else None,
        "webhook_secret": raw_secret,
        "has_config": bool(source["encrypted_config"]),
    }


def list_sources(database: SqlClient, user_id: str) -> list[dict[str, Any]]:
    return [_public_shape(source) for source in _rows(database, user_id).list()]


def get_source_raw(database: SqlClient, user_id: str, source_id: str) -> dict[str, Any] | None:
    source = _rows(database, user_id).get(source_id)
    return {**source, "config": decrypt_config(source["encrypted_config"])} if source else None


def create_source(database: SqlClient, user_id: str, payload: SchedulerSourceCreate) -> dict[str, Any]:
    raw_secret = secrets.token_urlsafe(24) if payload.provider == "webhook" else None
    source = _rows(database, user_id).create(
        {
            **payload.model_dump(exclude={"config"}),
            "label": payload.label.strip(),
            "encrypted_config": encrypt_config(payload.config),
            "webhook_token_hash": hash_webhook_token(raw_secret) if raw_secret else None,
        }
    )
    return _public_shape(source, raw_secret=raw_secret)


def _seen_ids(database: SqlClient, user_id: str, source_id: str) -> dict[str, Any]:
    source = get_source_raw(database, user_id, source_id)
    return {"seen_ids": source["config"]["seen_ids"]} if source and "seen_ids" in source["config"] else {}


def save_seen_ids(database: SqlClient, user_id: str, source_id: str, seen_ids: list[str]) -> None:
    """Remember which messages were read, next to the settings of the source."""
    source = get_source_raw(database, user_id, source_id)
    if source:
        config = encrypt_config({**source["config"], "seen_ids": seen_ids})
        _rows(database, user_id).update(source_id, {"encrypted_config": config})


def update_source(
    database: SqlClient,
    user_id: str,
    source_id: str,
    changes: SchedulerSourceUpdate,
) -> dict[str, Any] | None:
    payload = changes.model_dump(exclude_unset=True)
    values = {k: payload[k] for k in ("label", "enabled", "auto_apply", "sync_interval_minutes") if k in payload}
    if payload.get("config") is not None:
        seen = _seen_ids(database, user_id, source_id)
        values["encrypted_config"] = encrypt_config({**payload["config"], **seen})
    source = _rows(database, user_id).update(source_id, values)
    return _public_shape(source) if source else None


def mark_sync_status(database: SqlClient, user_id: str, source_id: str, error: str | None = None) -> None:
    _rows(database, user_id).update(source_id, {"last_synced_at": datetime.now(timezone.utc), "last_error": error})


def delete_source(database: SqlClient, user_id: str, source_id: str) -> bool:
    return _rows(database, user_id).soft_delete(source_id)
