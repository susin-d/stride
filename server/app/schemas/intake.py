"""Pydantic schemas for Unified AI Intake & Hybrid Triage Queue."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

IntakeSource = Literal[
    "whatsapp",
    "gmail",
    "google_chat",
    "call",
    "quick_drop",
    "webhook",
    "ics_feed",
    "notion",
    "slack",
    "discord",
]
ProposedKind = Literal["todo", "timetable_block", "eve_schedule", "job", "hackathon"]
IntakeStatus = Literal["pending", "approved", "auto_applied", "dismissed"]


class IntakeItemCreate(BaseModel):
    source: str = Field(min_length=1, max_length=64)
    source_ref_id: str | None = Field(default=None, max_length=255)
    source_label: str = Field(default="", max_length=255)
    raw_excerpt: str = Field(default="", max_length=4000)
    proposed_kind: ProposedKind = "todo"
    title: str = Field(min_length=1, max_length=300)
    notes: str = Field(default="", max_length=4000)
    due_date: str | None = None
    start_at: datetime | None = None
    end_at: datetime | None = None
    duration_minutes: int = Field(default=30, ge=5, le=480)
    priority: Literal["low", "medium", "high", "urgent"] = "medium"
    confidence: float = Field(default=0.8, ge=0.0, le=1.0)
    conflict_summary: list[str] = Field(default_factory=list)
    status: IntakeStatus = "pending"
    target_record_id: str | None = None
    payload: dict[str, Any] = Field(default_factory=dict)


class IntakeItemResponse(IntakeItemCreate):
    id: str
    created_at: datetime | None = None
    updated_at: datetime | None = None


class IntakeApproveRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=300)
    proposed_kind: ProposedKind | None = None
    due_date: str | None = None
    start_at: datetime | None = None
    end_at: datetime | None = None
    duration_minutes: int | None = Field(default=None, ge=5, le=480)
    priority: Literal["low", "medium", "high", "urgent"] | None = None
    auto_slot: bool = True


class QuickDropTextRequest(BaseModel):
    text: str = Field(min_length=1, max_length=40000)
    source_label: str = Field(default="Quick Drop", max_length=120)
    auto_apply: bool | None = None
