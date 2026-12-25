"""Pydantic schemas for user-configured external MCP server connections."""

from typing import Any

from pydantic import BaseModel, Field


class McpToolInfo(BaseModel):
    name: str
    description: str = ""
    input_schema: dict[str, Any] = Field(default_factory=lambda: {"type": "object", "properties": {}})


class McpConnectionCreate(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    url: str = Field(min_length=8, max_length=500, pattern=r"^https?://")
    auth_header_name: str = Field(default="Authorization", max_length=80)
    auth_header_value: str | None = Field(default=None, max_length=2000)


class McpConnectionUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=80)
    url: str | None = Field(default=None, min_length=8, max_length=500, pattern=r"^https?://")
    auth_header_name: str | None = Field(default=None, max_length=80)
    auth_header_value: str | None = Field(default=None, max_length=2000)
    enabled: bool | None = None


class McpConnectionPublic(BaseModel):
    id: str
    name: str
    slug: str
    url: str
    auth_header_name: str = "Authorization"
    has_auth: bool = False
    enabled: bool = True
    tools: list[McpToolInfo] = Field(default_factory=list)
    tool_count: int = 0
    last_synced_at: str | None = None
    last_error: str | None = None
