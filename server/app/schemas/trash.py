"""Pydantic schemas for the Trash / Recently Deleted endpoints."""

from __future__ import annotations

from pydantic import BaseModel


class TrashItemResponse(BaseModel):
    id: str
    kind: str
    title: str
    subtitle: str = ""
    deleted_at: str
    expires_at: str
    days_remaining: int


class TrashListResponse(BaseModel):
    items: list[TrashItemResponse]
    counts: dict[str, int]
    total: int
    retention_days: int


class TrashRestoreResponse(BaseModel):
    id: str
    kind: str
    restored: bool = True


class TrashEmptyResponse(BaseModel):
    purged: int
