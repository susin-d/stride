from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field, model_validator

PriorityLevel = Literal["low", "medium", "high", "urgent"]
PreferredWindow = Literal["any", "morning", "afternoon", "evening"]
EnergyLevel = Literal["deep", "medium", "light"]


class TodoCreate(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    completed: bool = False
    due_date: date | None = None
    priority: PriorityLevel = "medium"
    duration_minutes: int = Field(default=30, ge=5, le=480)
    scheduled_start: datetime | None = None
    scheduled_end: datetime | None = None
    preferred_window: PreferredWindow = "any"
    energy_level: EnergyLevel = "medium"
    source: str = Field(default="manual", max_length=64)
    source_ref_id: str | None = Field(default=None, max_length=255)
    auto_scheduled: bool = False
    locked: bool = False


class TodoUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=300)
    completed: bool | None = None
    due_date: date | None = None
    priority: PriorityLevel | None = None
    duration_minutes: int | None = Field(default=None, ge=5, le=480)
    scheduled_start: datetime | None = None
    scheduled_end: datetime | None = None
    preferred_window: PreferredWindow | None = None
    energy_level: EnergyLevel | None = None
    source: str | None = Field(default=None, max_length=64)
    source_ref_id: str | None = Field(default=None, max_length=255)
    auto_scheduled: bool | None = None
    locked: bool | None = None

    @model_validator(mode="after")
    def require_change(self):
        if not self.model_fields_set:
            raise ValueError("At least one todo field is required.")
        return self


class TodoResponse(TodoCreate):
    id: str
    created_at: datetime | None = None
    updated_at: datetime | None = None
