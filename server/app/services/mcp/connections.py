"""User-configured external MCP server connections stored in user settings."""

from __future__ import annotations

from datetime import datetime, timezone
import re
from typing import Any
from uuid import uuid4

from app.db import SqlClient
from app.repositories import settings as settings_repo
from app.services.ai_models.key_encryption import AiKeyEncryptionError, decrypt_user_key, encrypt_user_key
from app.services.mcp.client import McpClientError, call_mcp_tool, discover_mcp_tools

_SETTING_NAME = "eve_mcp_servers"
_MAX_SERVERS = 12


def _slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")
    return (slug or "server")[:24]


def _encrypt_secret(raw: str | None) -> str | None:
    if not raw or not raw.strip():
        return None
    cleaned = raw.strip()
    try:
        return encrypt_user_key(cleaned)
    except AiKeyEncryptionError:
        return cleaned


def _decrypt_secret(stored: str | None) -> str | None:
    if not stored:
        return None
    try:
        return decrypt_user_key("mcp", stored)
    except AiKeyEncryptionError:
        return stored


def _auth_headers(record: dict[str, Any]) -> dict[str, str]:
    secret = _decrypt_secret(record.get("auth_header_value"))
    if not secret:
        return {}
    header_name = (record.get("auth_header_name") or "Authorization").strip() or "Authorization"
    return {header_name: secret}


def _to_public(record: dict[str, Any]) -> dict[str, Any]:
    tools = record.get("tools") or []
    return {
        "id": record["id"],
        "name": record["name"],
        "slug": record.get("slug") or _slugify(record["name"]),
        "url": record["url"],
        "auth_header_name": record.get("auth_header_name") or "Authorization",
        "has_auth": bool(record.get("auth_header_value")),
        "enabled": bool(record.get("enabled", True)),
        "tools": tools,
        "tool_count": len(tools),
        "last_synced_at": record.get("last_synced_at"),
        "last_error": record.get("last_error"),
    }


def _load_raw(database: SqlClient, user_id: str) -> list[dict[str, Any]]:
    data = settings_repo.load_setting(database, user_id, _SETTING_NAME) or {}
    servers = data.get("servers")
    return list(servers) if isinstance(servers, list) else []


def _save_raw(database: SqlClient, user_id: str, servers: list[dict[str, Any]]) -> None:
    settings_repo.save_setting(database, user_id, _SETTING_NAME, {"servers": servers}, replace=True)


def list_connections(database: SqlClient, user_id: str) -> list[dict[str, Any]]:
    return [_to_public(item) for item in _load_raw(database, user_id)]


def create_connection(
    database: SqlClient,
    user_id: str,
    *,
    name: str,
    url: str,
    auth_header_name: str = "Authorization",
    auth_header_value: str | None = None,
) -> dict[str, Any]:
    servers = _load_raw(database, user_id)
    if len(servers) >= _MAX_SERVERS:
        raise ValueError(f"You can connect up to {_MAX_SERVERS} MCP servers.")

    record: dict[str, Any] = {
        "id": str(uuid4()),
        "name": name.strip(),
        "slug": _slugify(name),
        "url": url.strip(),
        "auth_header_name": (auth_header_name or "Authorization").strip() or "Authorization",
        "auth_header_value": _encrypt_secret(auth_header_value),
        "enabled": True,
        "tools": [],
        "last_synced_at": None,
        "last_error": None,
    }
    try:
        record["tools"] = discover_mcp_tools(record["url"], _auth_headers(record))
        record["last_synced_at"] = datetime.now(timezone.utc).isoformat()
    except McpClientError as error:
        record["last_error"] = str(error)

    servers.append(record)
    _save_raw(database, user_id, servers)
    return _to_public(record)


def update_connection(
    database: SqlClient,
    user_id: str,
    connection_id: str,
    changes: dict[str, Any],
) -> dict[str, Any]:
    servers = _load_raw(database, user_id)
    target = next((s for s in servers if s.get("id") == connection_id), None)
    if target is None:
        raise KeyError("MCP connection not found.")
    if "name" in changes and changes["name"]:
        target["name"] = changes["name"].strip()
        target["slug"] = _slugify(target["name"])
    if "url" in changes and changes["url"]:
        target["url"] = changes["url"].strip()
    if "auth_header_name" in changes and changes["auth_header_name"]:
        target["auth_header_name"] = changes["auth_header_name"].strip()
    if "auth_header_value" in changes:
        target["auth_header_value"] = _encrypt_secret(changes["auth_header_value"])
    if "enabled" in changes and changes["enabled"] is not None:
        target["enabled"] = bool(changes["enabled"])
    _save_raw(database, user_id, servers)
    return _to_public(target)


def sync_connection(database: SqlClient, user_id: str, connection_id: str) -> dict[str, Any]:
    servers = _load_raw(database, user_id)
    target = next((s for s in servers if s.get("id") == connection_id), None)
    if target is None:
        raise KeyError("MCP connection not found.")
    try:
        target["tools"] = discover_mcp_tools(target["url"], _auth_headers(target))
        target["last_synced_at"] = datetime.now(timezone.utc).isoformat()
        target["last_error"] = None
    except McpClientError as error:
        target["last_error"] = str(error)
    _save_raw(database, user_id, servers)
    return _to_public(target)


def delete_connection(database: SqlClient, user_id: str, connection_id: str) -> None:
    servers = _load_raw(database, user_id)
    remaining = [s for s in servers if s.get("id") != connection_id]
    if len(remaining) == len(servers):
        raise KeyError("MCP connection not found.")
    _save_raw(database, user_id, remaining)


def enabled_mcp_toolset(
    database: SqlClient, user_id: str
) -> tuple[list[dict[str, Any]], dict[str, tuple[dict[str, Any], str]]]:
    """Return (eve_tool_defs, lookup_by_full_name) for all enabled external MCP servers."""
    tool_defs: list[dict[str, Any]] = []
    lookup: dict[str, tuple[dict[str, Any], str]] = {}
    for server in _load_raw(database, user_id):
        if not server.get("enabled", True):
            continue
        slug = server.get("slug") or _slugify(server.get("name", "mcp"))
        for tool in server.get("tools") or []:
            raw_name = str(tool.get("name") or "")
            if not raw_name:
                continue
            safe_tool = re.sub(r"[^a-zA-Z0-9_-]", "_", raw_name)
            full_name = f"mcp_{slug}__{safe_tool}"[:64]
            if full_name in lookup:
                continue
            desc = tool.get("description") or f"External MCP tool '{raw_name}' from {server.get('name', slug)}."
            tool_defs.append(
                {
                    "name": full_name,
                    "description": f"[{server.get('name', slug)}] {desc}",
                    "parameters": tool.get("input_schema") or {"type": "object", "properties": {}},
                }
            )
            lookup[full_name] = (server, raw_name)
    return tool_defs, lookup


def invoke_external_mcp(server: dict[str, Any], tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    return call_mcp_tool(server["url"], _auth_headers(server), tool_name, arguments)
