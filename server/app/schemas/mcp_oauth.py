"""Pydantic schemas for Stride's MCP OAuth 2.1 endpoints."""

from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints

_ClientName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120, pattern=r"^[^<>]+$")]


class McpOAuthClientCreate(BaseModel):
    name: _ClientName
    redirect_uris: list[str] = Field(default_factory=list, max_length=10)


class McpOAuthClientItem(BaseModel):
    id: str
    name: str
    client_id: str
    redirect_uris: list[str]
    created_at: datetime


class McpOAuthClientCreated(McpOAuthClientItem):
    """client_secret is returned once at creation time."""

    client_secret: str


class McpDcrRequest(BaseModel):
    client_name: str | None = Field(default=None, max_length=120)
    redirect_uris: list[str] = Field(default_factory=list, max_length=10)
    token_endpoint_auth_method: str | None = Field(default=None, max_length=64)


class McpAuthorizePreviewResponse(BaseModel):
    client_id: str
    client_name: str
    redirect_uri: str
    redirect_origin: str
    scope: str


class McpAuthorizeApproveRequest(BaseModel):
    client_id: str = Field(min_length=1, max_length=128)
    redirect_uri: str = Field(min_length=1, max_length=2048)
    response_type: str = Field(default="code", max_length=32)
    scope: str | None = Field(default=None, max_length=255)
    state: str | None = Field(default=None, max_length=1024)
    resource: str | None = Field(default=None, max_length=2048)
    code_challenge: str | None = Field(default=None, max_length=256)
    code_challenge_method: str | None = Field(default=None, max_length=32)


class McpAuthorizeApproveResponse(BaseModel):
    redirect_url: str
