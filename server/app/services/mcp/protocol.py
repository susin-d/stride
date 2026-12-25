"""The Model Context Protocol over HTTP: one JSON-RPC message in, at most one out, nothing remembered.

Speaks the revision of 2026-07-28, in which every request names its version, and the two before it,
in which clients say ``initialize`` first. https://modelcontextprotocol.io/specification/2026-07-28
"""

import base64
import binascii
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from app.db import SqlClient
from app.services.mcp.tools import MCP_TOOLS, ToolOutcome, UnknownToolError, call_tool
from app.services.prompts import MCP_INSTRUCTIONS

MODERN_VERSION = "2026-07-28"
LEGACY_VERSIONS = ("2025-11-25", "2025-06-18")
SUPPORTED_VERSIONS = [MODERN_VERSION, *LEGACY_VERSIONS]

PARSE_ERROR = -32700
INVALID_REQUEST = -32600
METHOD_NOT_FOUND = -32601
INVALID_PARAMS = -32602
HEADER_MISMATCH = -32020
UNSUPPORTED_VERSION = -32022

SERVER_INFO = {"name": "stride", "title": "Stride", "version": "1.0.0"}
_CAPABILITIES = {"tools": {}}
_CATALOG_TTL_MS = 3_600_000

_META_PREFIX = "io.modelcontextprotocol/"
_META_VERSION = f"{_META_PREFIX}protocolVersion"
_META_CAPABILITIES = f"{_META_PREFIX}clientCapabilities"
_META_SERVER = f"{_META_PREFIX}serverInfo"

_BASE64_START, _BASE64_END = "=?base64?", "?="


class RpcError(Exception):
    """``status`` is the HTTP status that goes with it."""

    def __init__(self, code: int, message: str, status: int = 400, data: dict[str, Any] | None = None):
        super().__init__(message)
        self.code = code
        self.status = status
        self.data = data


@dataclass(frozen=True)
class Reply:
    """``body`` is None for messages that are only acknowledged."""

    status: int
    body: dict[str, Any] | None = None
    outcome: ToolOutcome | None = None


def error_body(error: RpcError, request_id: str | int | None = None) -> dict[str, Any]:
    details: dict[str, Any] = {"code": error.code, "message": str(error)}
    if error.data is not None:
        details["data"] = error.data
    return {"jsonrpc": "2.0", "id": request_id, "error": details}


def handle_message(database: SqlClient, user_id: str, message: Any, headers: Mapping[str, str]) -> Reply:
    """Blocking. ``headers`` must ignore upper and lower case in names."""
    request_id = None
    try:
        if not isinstance(message, dict) or message.get("jsonrpc") != "2.0":
            raise RpcError(INVALID_REQUEST, "Send a single JSON-RPC 2.0 message.")
        if "id" not in message or "method" not in message:
            return Reply(202)  # a notification, or the answer to a request this server never sends
        request_id = _request_id(message["id"])
        return _answer(database, user_id, request_id, message, headers)
    except RpcError as error:
        return Reply(error.status, error_body(error, request_id))


def _request_id(value: Any) -> str | int:
    if isinstance(value, bool) or not isinstance(value, (str, int)):
        raise RpcError(INVALID_REQUEST, "The id must be a string or an integer.")
    return value


def _answer(
    database: SqlClient, user_id: str, request_id: str | int, message: dict[str, Any], headers: Mapping[str, str]
) -> Reply:
    method, params = message["method"], message.get("params") or {}
    if not isinstance(method, str) or not isinstance(params, dict):
        raise RpcError(INVALID_REQUEST, "The method must be a string and params an object.")
    modern = _is_modern(method, params, headers)
    if modern:
        _check_modern_request(method, params, headers)

    outcome = None
    if method == "tools/list":
        result: dict[str, Any] = {"tools": MCP_TOOLS}
    elif method == "tools/call":
        outcome = _call_tool(database, user_id, params)
        result = {"content": [{"type": "text", "text": outcome.text}], "isError": outcome.is_error}
    elif modern and method == "server/discover":
        result = {
            "supportedVersions": SUPPORTED_VERSIONS,
            "capabilities": _CAPABILITIES,
            "instructions": MCP_INSTRUCTIONS,
        }
    elif not modern and method == "initialize":
        result = _initialize(params)
    elif not modern and method == "ping":
        result = {}
    else:
        # Older clients take a 404 for a server that is gone
        raise RpcError(METHOD_NOT_FOUND, f"Method not found: {method}", status=404 if modern else 200)

    if modern:
        result |= {"resultType": "complete", "_meta": {_META_SERVER: SERVER_INFO}}
        if outcome is None:
            result |= {"ttlMs": _CATALOG_TTL_MS, "cacheScope": "public"}
    return Reply(200, {"jsonrpc": "2.0", "id": request_id, "result": result}, outcome)


def _call_tool(database: SqlClient, user_id: str, params: dict[str, Any]) -> ToolOutcome:
    name, arguments = params.get("name"), params.get("arguments") or {}
    if not isinstance(name, str) or not isinstance(arguments, dict):
        raise RpcError(INVALID_PARAMS, "A tool call needs a name and an arguments object.", status=200)
    try:
        return call_tool(database, user_id, name, arguments)
    except UnknownToolError as error:
        raise RpcError(INVALID_PARAMS, str(error), status=200) from None


def _initialize(params: dict[str, Any]) -> dict[str, Any]:
    requested = params.get("protocolVersion")
    return {
        "protocolVersion": requested if requested in LEGACY_VERSIONS else LEGACY_VERSIONS[0],
        "capabilities": _CAPABILITIES,
        "serverInfo": SERVER_INFO,
        "instructions": MCP_INSTRUCTIONS,
    }


def _meta(params: dict[str, Any]) -> dict[str, Any]:
    meta = params.get("_meta")
    return meta if isinstance(meta, dict) else {}


def _is_modern(method: str, params: dict[str, Any], headers: Mapping[str, str]) -> bool:
    if _META_VERSION in _meta(params):
        return True
    if method == "initialize":
        return False
    version = headers.get("mcp-protocol-version")
    return version is not None and version not in LEGACY_VERSIONS


def _check_modern_request(method: str, params: dict[str, Any], headers: Mapping[str, str]) -> None:
    """Proxies route by the headers, so they must say the same as the body."""
    meta = _meta(params)
    version = meta.get(_META_VERSION)
    if not isinstance(version, str):
        raise RpcError(INVALID_PARAMS, f"_meta needs {_META_VERSION}.")
    _check_header(headers, "MCP-Protocol-Version", version)
    if version != MODERN_VERSION:
        raise RpcError(
            UNSUPPORTED_VERSION,
            "Unsupported protocol version",
            data={"supported": SUPPORTED_VERSIONS, "requested": version},
        )
    if not isinstance(meta.get(_META_CAPABILITIES), dict):
        raise RpcError(INVALID_PARAMS, f"_meta needs {_META_CAPABILITIES}.")
    _check_header(headers, "Mcp-Method", method)
    if method == "tools/call":
        _check_header(headers, "Mcp-Name", params.get("name"), decode=True)


def _check_header(headers: Mapping[str, str], name: str, expected: Any, decode: bool = False) -> None:
    value = headers.get(name.lower())
    if value is not None and decode:
        value = _decode_header(value)
    if value is None or value != expected:
        raise RpcError(HEADER_MISMATCH, f"Header mismatch: {name} is missing or differs from the body")


def _decode_header(value: str) -> str | None:
    """Names that do not fit into a header are sent as ``=?base64?…?=``."""
    if not (value.startswith(_BASE64_START) and value.endswith(_BASE64_END)):
        return value
    try:
        return base64.b64decode(value[len(_BASE64_START) : -len(_BASE64_END)], validate=True).decode()
    except (binascii.Error, UnicodeDecodeError):
        return None
