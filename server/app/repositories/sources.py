"""Scheduler Sources repository — encrypts connector configs & hashes webhook secrets."""

from __future__ import annotations

import hashlib
import json
import secrets
from datetime import datetime, timezone
from typing import Any

from app.db import SERVER_TIMESTAMP, SqlClient
from app.repositories.helpers import soft_delete_payload
from app.schemas.sources import SchedulerSourceCreate, SchedulerSourceUpdate
from app.services.oauth import decrypt_google_token, encrypt_google_token


def _sources_collection(database: SqlClient, user_id: str):
    return database.collection("users").document(user_id).collection("scheduler_sources")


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


def _public_shape(doc_id: str, data: dict[str, Any], *, raw_secret: str | None = None) -> dict[str, Any]:
    return {
        "id": doc_id,
        "provider": data.get("provider", "webhook"),
        "label": data.get("label", "Source"),
        "enabled": bool(data.get("enabled", True)),
        "auto_apply": bool(data.get("auto_apply", False)),
        "sync_interval_minutes": int(data.get("sync_interval_minutes") or 30),
        "webhook_url": f"/api/v1/scheduler/webhooks/{doc_id}" if data.get("provider") == "webhook" else None,
        "webhook_secret": raw_secret,
        "has_config": bool(data.get("encrypted_config")),
        "last_synced_at": data.get("last_synced_at"),
        "last_error": data.get("last_error"),
        "created_at": data.get("created_at"),
        "updated_at": data.get("updated_at"),
    }


def list_sources(database: SqlClient, user_id: str) -> list[dict[str, Any]]:
    rows = []
    for snap in _sources_collection(database, user_id).stream():
        data = dict(snap.to_dict() or {})
        if data.get("deleted"):
            continue
        rows.append(_public_shape(snap.id, data))
    return rows


def get_source_raw(database: SqlClient, user_id: str, source_id: str) -> dict[str, Any] | None:
    snap = _sources_collection(database, user_id).document(source_id).get()
    if not snap.exists:
        return None
    data = dict(snap.to_dict() or {})
    if data.get("deleted"):
        return None
    data["id"] = snap.id
    data["config"] = decrypt_config(data.get("encrypted_config"))
    return data


def create_source(database: SqlClient, user_id: str, payload: SchedulerSourceCreate) -> dict[str, Any]:
    ref = _sources_collection(database, user_id).document()
    now = datetime.now(timezone.utc).isoformat()
    raw_secret = secrets.token_urlsafe(24) if payload.provider == "webhook" else None
    doc_data = {
        "provider": payload.provider,
        "label": payload.label.strip(),
        "enabled": payload.enabled,
        "auto_apply": payload.auto_apply,
        "sync_interval_minutes": payload.sync_interval_minutes,
        "encrypted_config": encrypt_config(payload.config),
        "webhook_token_hash": hash_webhook_token(raw_secret) if raw_secret else None,
        "last_synced_at": None,
        "last_error": None,
        "created_at": SERVER_TIMESTAMP,
        "updated_at": SERVER_TIMESTAMP,
    }
    ref.set(doc_data)
    return _public_shape(ref.id, {**doc_data, "created_at": now, "updated_at": now}, raw_secret=raw_secret)


def update_source(
    database: SqlClient,
    user_id: str,
    source_id: str,
    changes: SchedulerSourceUpdate,
) -> dict[str, Any] | None:
    ref = _sources_collection(database, user_id).document(source_id)
    snap = ref.get()
    if not snap.exists or (snap.to_dict() or {}).get("deleted"):
        return None
    payload = changes.model_dump(exclude_unset=True)
    update_doc: dict[str, Any] = {"updated_at": SERVER_TIMESTAMP}
    for k in ("label", "enabled", "auto_apply", "sync_interval_minutes"):
        if k in payload:
            update_doc[k] = payload[k]
    if "config" in payload and payload["config"] is not None:
        update_doc["encrypted_config"] = encrypt_config(payload["config"])
    ref.update(update_doc)
    updated = dict(ref.get().to_dict() or {})
    return _public_shape(source_id, updated)


def mark_sync_status(database: SqlClient, user_id: str, source_id: str, error: str | None = None) -> None:
    ref = _sources_collection(database, user_id).document(source_id)
    if not ref.get().exists:
        return
    ref.update(
        {
            "last_synced_at": datetime.now(timezone.utc).isoformat(),
            "last_error": error,
            "updated_at": SERVER_TIMESTAMP,
        }
    )


def delete_source(database: SqlClient, user_id: str, source_id: str) -> bool:
    ref = _sources_collection(database, user_id).document(source_id)
    if not ref.get().exists:
        return False
    ref.update(soft_delete_payload())
    return True
