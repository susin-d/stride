from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, model_validator

PriorityLevel = Literal["low", "medium", "high", "urgent"]
PreferredWindow = Literal["any", "morning", "afternoon", "evening"]
EnergyLevel = Literal["deep", "medium", "light"]
TaskStatus = Annotated[str, Field(min_length=1, max_length=32, pattern=r"^[a-z0-9][a-z0-9_-]{0,31}$")]

DEFAULT_KANBAN_COLUMNS = (
    {"id": "todo", "label": "To do"},
    {"id": "in_progress", "label": "In progress"},
    {"id": "done", "label": "Done"},
)


class KanbanColumn(BaseModel):
    id: TaskStatus
    label: str = Field(min_length=1, max_length=40)


class KanbanColumnsPayload(BaseModel):
    columns: list[KanbanColumn] = Field(min_length=1, max_length=12)


def _sync_completion(todo: BaseModel) -> None:
    """Keep the kanban ``status`` and the ``completed`` flag in step; ``status`` wins when both are sent."""
    if "status" in todo.model_fields_set and todo.status is not None:
        todo.completed = todo.status == "done"
    elif "completed" in todo.model_fields_set and todo.completed is not None:
        todo.status = "done" if todo.completed else "todo"


class TodoCreate(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    completed: bool = False
    status: TaskStatus = "todo"
    milestone_id: str | None = Field(default=None, max_length=64)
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
    description: str = Field(default="", max_length=4000)
    parent_id: str | None = Field(default=None, max_length=64)
    recurrence_rule: str | None = Field(default=None, max_length=64)
    depends_on: list[str] = Field(default_factory=list, max_length=30)
    actual_minutes: int = Field(default=0, ge=0, le=100_000)

    @model_validator(mode="after")
    def sync_completion(self):
        _sync_completion(self)
        return self


class TodoUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=300)
    completed: bool | None = None
    status: TaskStatus | None = None
    milestone_id: str | None = Field(default=None, max_length=64)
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
    description: str | None = Field(default=None, max_length=4000)
    parent_id: str | None = Field(default=None, max_length=64)
    recurrence_rule: str | None = Field(default=None, max_length=64)
    depends_on: list[str] | None = Field(default=None, max_length=30)
    actual_minutes: int | None = Field(default=None, ge=0, le=100_000)

    @model_validator(mode="after")
    def require_change(self):
        if not self.model_fields_set:
            raise ValueError("At least one todo field is required.")
        _sync_completion(self)
        return self


class TodoResponse(TodoCreate):
    id: str
    created_at: datetime | None = None
    updated_at: datetime | None = None
