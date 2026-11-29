"""Pydantic schemas for third-party Scheduler Source Connectors."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

SourceProvider = Literal["ics_url", "outlook_ics", "webhook", "notion", "slack", "discord"]


class SchedulerSourceCreate(BaseModel):
    provider: SourceProvider
    label: str = Field(min_length=1, max_length=255)
    enabled: bool = True
    auto_apply: bool = False
    sync_interval_minutes: int = Field(default=30, ge=5, le=1440)
    config: dict[str, Any] = Field(default_factory=dict)


class SchedulerSourceUpdate(BaseModel):
    label: str | None = Field(default=None, min_length=1, max_length=255)
    enabled: bool | None = None
    auto_apply: bool | None = None
    sync_interval_minutes: int | None = Field(default=None, ge=5, le=1440)
    config: dict[str, Any] | None = None


class SchedulerSourceResponse(BaseModel):
    id: str
    provider: str
    label: str
    enabled: bool
    auto_apply: bool
    sync_interval_minutes: int
    webhook_url: str | None = None
    webhook_secret: str | None = None  # Returned only on creation/rotation
    has_config: bool = False
    last_synced_at: datetime | None = None
    last_error: str | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None
