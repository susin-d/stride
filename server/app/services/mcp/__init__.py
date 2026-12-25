"""Stride's MCP server: lets AI clients such as Claude Code or Cursor use the workspace."""

from app.services.mcp.changes import announce_change
from app.services.mcp.protocol import MODERN_VERSION, PARSE_ERROR, Reply, RpcError, error_body, handle_message
from app.services.mcp.tools import ToolOutcome

__all__ = [
    "MODERN_VERSION",
    "PARSE_ERROR",
    "Reply",
    "RpcError",
    "ToolOutcome",
    "announce_change",
    "error_body",
    "handle_message",
]
