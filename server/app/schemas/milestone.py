from datetime import date, datetime

from pydantic import BaseModel, Field, model_validator

MAX_PROGRESS = 1_000_000_000


class MilestoneProgress(BaseModel):
    """Optional count such as 300/900 problems or 24/100 %."""

    progress_target: float | None = Field(default=None, gt=0, le=MAX_PROGRESS, allow_inf_nan=False)
    progress_unit: str | None = Field(default=None, max_length=24)


class MilestoneCreate(MilestoneProgress):
    title: str = Field(min_length=1, max_length=200)
    due_date: date | None = None
    progress_current: float = Field(default=0, ge=0, le=MAX_PROGRESS, allow_inf_nan=False)


class MilestoneUpdate(MilestoneProgress):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    due_date: date | None = None
    progress_current: float | None = Field(default=None, ge=0, le=MAX_PROGRESS, allow_inf_nan=False)

    @model_validator(mode="after")
    def require_change(self):
        if not self.model_fields_set:
            raise ValueError("At least one milestone field is required.")
        if "title" in self.model_fields_set and self.title is None:
            raise ValueError("A milestone needs a title.")
        if "progress_current" in self.model_fields_set and self.progress_current is None:
            raise ValueError("Current progress must be a number.")
        return self


class MilestoneResponse(MilestoneCreate):
    id: str
    created_at: datetime | None = None
    updated_at: datetime | None = None
