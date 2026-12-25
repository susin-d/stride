"""External MCP HTTP JSON-RPC 2.0 client (Streamable HTTP + standard JSON)."""

from __future__ import annotations

import json
import logging
from typing import Any

from app.core.public_http import HttpRequestError, create_public_client

logger = logging.getLogger(__name__)

_MCP_PROTOCOL_VERSION = "2025-03-26"
_CLIENT_INFO = {"name": "stride-eve", "version": "1.0.0"}
_TIMEOUT_SECONDS = 20.0
_MAX_TOOLS_PER_SERVER = 40


class McpClientError(RuntimeError):
    """Raised when an external MCP server cannot be reached or returns an error."""


def _parse_rpc_body(content_type: str, text: str) -> dict[str, Any]:
    """Parse either application/json or text/event-stream MCP JSON-RPC responses."""
    ctype = (content_type or "").lower()
    if "text/event-stream" in ctype or text.lstrip().startswith("data:") or text.lstrip().startswith("event:"):
        last_payload: dict[str, Any] | None = None
        for line in text.splitlines():
            stripped = line.strip()
            if stripped.startswith("data:"):
                raw = stripped[5:].strip()
                if not raw or raw == "[DONE]":
                    continue
                try:
                    parsed = json.loads(raw)
                    if isinstance(parsed, dict):
                        last_payload = parsed
                except json.JSONDecodeError:
                    continue
        if last_payload is not None:
            return last_payload
        raise McpClientError("MCP server returned an empty event stream.")
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError as error:
        raise McpClientError("MCP server returned invalid JSON.") from error
    if not isinstance(parsed, dict):
        raise McpClientError("MCP server returned an unexpected response.")
    return parsed


def _rpc_post(
    client,
    url: str,
    headers: dict[str, str],
    method: str,
    params: dict[str, Any] | None = None,
    req_id: int | None = 1,
) -> tuple[dict[str, Any], str | None]:
    payload: dict[str, Any] = {"jsonrpc": "2.0", "method": method}
    if req_id is not None:
        payload["id"] = req_id
    if params is not None:
        payload["params"] = params

    req_headers = {
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
        **headers,
    }
    try:
        response = client.post(url, json=payload, headers=req_headers)
    except HttpRequestError as error:
        raise McpClientError(str(error)) from error
    except Exception as error:
        raise McpClientError(f"Could not reach MCP server: {error}") from error

    if response.status_code >= 400:
        raise McpClientError(f"MCP server returned HTTP {response.status_code}.")

    session_id = response.headers.get("mcp-session-id")
    if req_id is None or response.status_code == 202 or not response.text.strip():
        return {}, session_id

    data = _parse_rpc_body(response.headers.get("content-type", ""), response.text)
    if "error" in data and data["error"]:
        err = data["error"]
        msg = err.get("message") if isinstance(err, dict) else str(err)
        raise McpClientError(f"MCP error: {msg}")
    return data.get("result") or {}, session_id


def discover_mcp_tools(url: str, headers: dict[str, str] | None = None) -> list[dict[str, Any]]:
    """Connect to an external MCP server, run initialize + tools/list, and return tool schemas."""
    base_headers = dict(headers or {})
    with create_public_client(timeout=_TIMEOUT_SECONDS) as client:
        _, session_id = _rpc_post(
            client,
            url,
            base_headers,
            "initialize",
            {"protocolVersion": _MCP_PROTOCOL_VERSION, "capabilities": {}, "clientInfo": _CLIENT_INFO},
            req_id=1,
        )
        if session_id:
            base_headers["Mcp-Session-Id"] = session_id
        # Best-effort initialized notification
        try:
            _rpc_post(client, url, base_headers, "notifications/initialized", {}, req_id=None)
        except McpClientError:
            pass
        result, _ = _rpc_post(client, url, base_headers, "tools/list", {}, req_id=2)

    raw_tools = result.get("tools") if isinstance(result, dict) else []
    if not isinstance(raw_tools, list):
        return []
    tools: list[dict[str, Any]] = []
    for item in raw_tools[:_MAX_TOOLS_PER_SERVER]:
        if not isinstance(item, dict) or not item.get("name"):
            continue
        schema = item.get("inputSchema") or {"type": "object", "properties": {}}
        tools.append(
            {
                "name": str(item["name"])[:100],
                "description": str(item.get("description") or "")[:400],
                "input_schema": schema if isinstance(schema, dict) else {"type": "object", "properties": {}},
            }
        )
    return tools


def call_mcp_tool(
    url: str,
    headers: dict[str, str] | None,
    tool_name: str,
    arguments: dict[str, Any],
) -> dict[str, Any]:
    """Invoke a single tool on an external MCP server and return a normalized result dict."""
    base_headers = dict(headers or {})
    with create_public_client(timeout=_TIMEOUT_SECONDS) as client:
        _, session_id = _rpc_post(
            client,
            url,
            base_headers,
            "initialize",
            {"protocolVersion": _MCP_PROTOCOL_VERSION, "capabilities": {}, "clientInfo": _CLIENT_INFO},
            req_id=1,
        )
        if session_id:
            base_headers["Mcp-Session-Id"] = session_id
        result, _ = _rpc_post(
            client,
            url,
            base_headers,
            "tools/call",
            {"name": tool_name, "arguments": arguments or {}},
            req_id=2,
        )

    if not isinstance(result, dict):
        return {"result": result}
    content = result.get("content")
    if isinstance(content, list):
        texts = [
            block.get("text", "")
            for block in content
            if isinstance(block, dict) and block.get("type") == "text"
        ]
        if texts:
            return {"content": "\n".join(texts), "is_error": bool(result.get("isError"))}
    return result
