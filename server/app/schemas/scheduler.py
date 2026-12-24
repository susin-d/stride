"""Pydantic schemas for the AI Timetable & Task Scheduler."""

from datetime import datetime
from typing import Any, Literal
from zoneinfo import ZoneInfo

from pydantic import BaseModel, Field, field_validator, model_validator

BlockType = Literal["task", "routine", "event", "focus", "external"]
BlockStatus = Literal["scheduled", "completed", "skipped"]


class TimetableBlockCreate(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    description: str = Field(default="", max_length=4000)
    block_type: BlockType = "event"
    start_at: datetime
    end_at: datetime
    all_day: bool = False
    recurrence_rule: str | None = Field(default=None, max_length=255)
    todo_id: str | None = Field(default=None, max_length=64)
    source: str = Field(default="manual", max_length=64)
    source_ref_id: str | None = Field(default=None, max_length=255)
    external_calendar_id: str | None = Field(default=None, max_length=255)
    external_event_id: str | None = Field(default=None, max_length=255)
    locked: bool = False
    status: BlockStatus = "scheduled"
    metadata: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_range(self):
        if self.end_at <= self.start_at:
            raise ValueError("end_at must be strictly after start_at.")
        return self


class TimetableBlockUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=4000)
    block_type: BlockType | None = None
    start_at: datetime | None = None
    end_at: datetime | None = None
    all_day: bool | None = None
    recurrence_rule: str | None = Field(default=None, max_length=255)
    todo_id: str | None = Field(default=None, max_length=64)
    locked: bool | None = None
    status: BlockStatus | None = None
    metadata: dict[str, Any] | None = None

    @model_validator(mode="after")
    def require_change(self):
        if not self.model_fields_set:
            raise ValueError("At least one block field is required.")
        if self.start_at and self.end_at and self.end_at <= self.start_at:
            raise ValueError("end_at must be strictly after start_at.")
        return self


class TimetableBlockResponse(TimetableBlockCreate):
    id: str
    created_at: datetime | None = None
    updated_at: datetime | None = None


class SchedulerPreferences(BaseModel):
    work_start: str = Field(default="09:00", pattern=r"^\d{2}:\d{2}$")
    work_end: str = Field(default="18:00", pattern=r"^\d{2}:\d{2}$")
    focus_window: Literal["morning", "afternoon", "evening"] = "morning"
    buffer_minutes: int = Field(default=10, ge=0, le=60)
    default_duration_minutes: int = Field(default=30, ge=10, le=240)
    schedule_weekends: bool = False
    auto_rebalance_overdue: bool = True
    # IANA name such as "Asia/Kolkata"; unset until the app reports the one of the browser
    timezone: str | None = Field(default=None, max_length=64)
    auto_apply_sources: dict[str, bool] = Field(
        default_factory=lambda: {
            "whatsapp": True,
            "gmail": False,
            "google_chat": False,
            "call": False,
            "quick_drop": True,
            "webhook": False,
            "ics_feed": True,
            "notion": False,
            "slack": False,
            "discord": False,
        }
    )

    @field_validator("timezone")
    @classmethod
    def validate_timezone(cls, value: str | None) -> str | None:
        if not value:
            return None
        try:
            ZoneInfo(value)
        except (KeyError, ValueError, OSError) as error:
            raise ValueError("Unknown time zone.") from error
        return value

    @property
    def zone(self) -> ZoneInfo:
        """The user's time zone; working hours, days and weekdays are read in it."""
        return ZoneInfo(self.timezone or "UTC")


class AutoPlanRequest(BaseModel):
    start_date: str | None = None  # YYYY-MM-DD, defaults to today
    days: int = Field(default=7, ge=1, le=14)
    dry_run: bool = False
    todo_ids: list[str] | None = None
    include_external_busy: bool = True


class PlannedSlot(BaseModel):
    todo_id: str
    title: str
    priority: str
    duration_minutes: int
    start_at: datetime
    end_at: datetime
    block_id: str | None = None
    reason: str = ""


class ConflictInfo(BaseModel):
    block_id: str
    title: str
    start_at: datetime
    end_at: datetime
    overlaps_with: list[str] = Field(default_factory=list)


class AutoPlanResponse(BaseModel):
    dry_run: bool
    planned: list[PlannedSlot]
    unscheduled_todo_ids: list[str]
    conflicts: list[ConflictInfo] = Field(default_factory=list)
    summary: str
