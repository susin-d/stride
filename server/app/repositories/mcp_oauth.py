"""Repository for MCP OAuth 2.1 clients and one-time authorization codes."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import delete, select

from app.db import get_db_client
from app.models.mcp_oauth import McpOAuthClient, McpOAuthCode


def _utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def _client_dict(row: McpOAuthClient) -> dict[str, Any]:
    try:
        uris = json.loads(row.redirect_uris or "[]")
    except ValueError:
        uris = []
    return {
        "id": row.id,
        "user_id": row.user_id,
        "name": row.name,
        "client_id": row.client_id,
        "client_secret_hash": row.client_secret_hash,
        "redirect_uris": uris if isinstance(uris, list) else [],
        "is_dynamic": bool(row.is_dynamic),
        "revoked_at": _utc(row.revoked_at),
        "created_at": _utc(row.created_at),
    }


def create_client(
    *,
    user_id: str | None,
    name: str,
    client_id: str,
    client_secret_hash: str | None,
    redirect_uris: list[str],
    is_dynamic: bool = False,
) -> dict[str, Any]:
    with get_db_client().transaction() as session:
        row = McpOAuthClient(
            user_id=user_id,
            name=name,
            client_id=client_id,
            client_secret_hash=client_secret_hash,
            redirect_uris=json.dumps(redirect_uris),
            is_dynamic=is_dynamic,
        )
        session.add(row)
        session.flush()
        return _client_dict(row)


def get_active_client(client_id: str) -> dict[str, Any] | None:
    with get_db_client().transaction() as session:
        row = session.execute(
            select(McpOAuthClient).where(
                McpOAuthClient.client_id == client_id,
                McpOAuthClient.revoked_at.is_(None),
            )
        ).scalar_one_or_none()
        return _client_dict(row) if row is not None else None


def list_user_clients(user_id: str) -> list[dict[str, Any]]:
    with get_db_client().transaction() as session:
        rows = session.execute(
            select(McpOAuthClient)
            .where(
                McpOAuthClient.user_id == user_id,
                McpOAuthClient.revoked_at.is_(None),
            )
            .order_by(McpOAuthClient.created_at.desc())
        ).scalars().all()
        return [_client_dict(row) for row in rows]


def revoke_user_client(user_id: str, record_id: str) -> bool:
    with get_db_client().transaction() as session:
        row = session.execute(
            select(McpOAuthClient).where(
                McpOAuthClient.id == record_id,
                McpOAuthClient.user_id == user_id,
                McpOAuthClient.revoked_at.is_(None),
            )
        ).scalar_one_or_none()
        if row is None:
            return False
        row.revoked_at = datetime.now(timezone.utc)
        return True


def save_auth_code(
    *,
    code_hash: str,
    client_id: str,
    user_id: str,
    redirect_uri: str,
    scope: str,
    resource: str | None,
    code_challenge: str | None,
    code_challenge_method: str | None,
    expires_at: datetime,
) -> None:
    now = datetime.now(timezone.utc)
    with get_db_client().transaction() as session:
        # Opportunistic cleanup of expired codes so the table stays tiny.
        session.execute(delete(McpOAuthCode).where(McpOAuthCode.expires_at < now))
        session.add(
            McpOAuthCode(
                code_hash=code_hash,
                client_id=client_id,
                user_id=user_id,
                redirect_uri=redirect_uri,
                scope=scope,
                resource=resource,
                code_challenge=code_challenge,
                code_challenge_method=code_challenge_method,
                expires_at=expires_at,
            )
        )


def consume_auth_code(code_hash: str) -> dict[str, Any] | None:
    """Marks a code used on first read and returns its payload, or None if missing/used/expired."""
    now = datetime.now(timezone.utc)
    with get_db_client().transaction() as session:
        row = session.execute(
            select(McpOAuthCode).where(McpOAuthCode.code_hash == code_hash)
        ).scalar_one_or_none()
        if row is None or row.used_at is not None:
            return None
        expires_at = _utc(row.expires_at)
        if expires_at is None or expires_at <= now:
            return None
        row.used_at = now
        return {
            "client_id": row.client_id,
            "user_id": row.user_id,
            "redirect_uri": row.redirect_uri,
            "scope": row.scope,
            "resource": row.resource,
            "code_challenge": row.code_challenge,
            "code_challenge_method": row.code_challenge_method,
        }
