from datetime import date, datetime

from pydantic import BaseModel, Field, model_validator


class MilestoneCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    due_date: date | None = None


class MilestoneUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    due_date: date | None = None

    @model_validator(mode="after")
    def require_change(self):
        if not self.model_fields_set:
            raise ValueError("At least one milestone field is required.")
        if "title" in self.model_fields_set and self.title is None:
            raise ValueError("A milestone needs a title.")
        return self


class MilestoneResponse(MilestoneCreate):
    id: str
    created_at: datetime | None = None
    updated_at: datetime | None = None
