from typing import Literal

from pydantic import BaseModel, Field, model_validator

LinkableKind = Literal[
    "todos", "projects", "milestones", "contacts", "documents", "jobs", "hackathons", "payments", "calendar_events"
]
# These are found through a contact's phone number or email, and cannot be linked by hand
FoundKind = Literal["whatsapp_chats", "calls"]


class RecordRef(BaseModel):
    kind: LinkableKind
    id: str = Field(min_length=1, max_length=64)


class RecordLinkCreate(BaseModel):
    first: RecordRef
    second: RecordRef

    @model_validator(mode="after")
    def require_two_records(self):
        if self.first == self.second:
            raise ValueError("A record cannot be linked to itself.")
        return self


class RecordSummary(BaseModel):
    kind: LinkableKind | FoundKind
    id: str
    title: str
    detail: str = ""
    # A day such as 2026-12-31, or a time with its zone
    date: str | None = None
    done: bool = False


class LinkedRecord(RecordSummary):
    # Empty for a link that Stride found itself; ``reason`` then says why the records belong together
    link_id: str | None = None
    reason: str | None = None
