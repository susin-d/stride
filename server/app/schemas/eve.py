from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints


MAX_MESSAGE_CHARS = 100_000
MAX_MESSAGES = 500
MAX_ATTACHMENTS = 10
MAX_ATTACHMENT_CHARS = 60_000
MAX_INSTRUCTION_CHARS = 1_500
MAX_IMAGE_URL_CHARS = 7_000_000


class EveAttachment(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    mime_type: str = Field(default="", max_length=127)
    size: int = Field(default=0, ge=0)
    text: str | None = Field(default=None, max_length=MAX_ATTACHMENT_CHARS)
    data_url: str | None = Field(
        default=None, max_length=MAX_IMAGE_URL_CHARS, pattern=r"^data:image/(png|jpeg|webp|gif);base64,"
    )


class EveMessage(BaseModel):
    role: str = Field(pattern="^(user|assistant)$")
    content: str = Field(min_length=1, max_length=MAX_MESSAGE_CHARS)
    attachments: list[EveAttachment] = Field(default_factory=list, max_length=MAX_ATTACHMENTS)


class EvePageContext(BaseModel):
    page: str = Field(min_length=1, max_length=64)
    title: str | None = Field(default=None, max_length=160)
    record_type: str | None = Field(default=None, max_length=64)
    record_id: str | None = Field(default=None, max_length=200)
    summary: str | None = Field(default=None, max_length=600)


class EveChatRequest(BaseModel):
    messages: list[EveMessage] = Field(min_length=1, max_length=MAX_MESSAGES)
    session_id: str | None = Field(default=None, max_length=200)
    skill_id: str | None = Field(default=None, min_length=1, max_length=64)
    # Not saved, and nothing is remembered
    temporary: bool = False
    provider: str | None = Field(default=None, min_length=1, max_length=64)
    model: str | None = Field(default=None, min_length=1, max_length=128)
    page_context: EvePageContext | None = None


class EveChatResponse(BaseModel):
    message: str
    changed_resources: list[str] = Field(default_factory=list)
    actions: list[dict] = Field(default_factory=list)


class EveDeleteRequest(BaseModel):
    resource: str = Field(
        pattern="^(todos|projects|jobs|hackathons|documents|notifications)$",
    )
    record_id: str = Field(min_length=1, max_length=300)


class EveDeleteResponse(BaseModel):
    message: str
    changed_resources: list[str] = Field(default_factory=list)


class EveRestoreRequest(BaseModel):
    resource: str = Field(
        pattern="^(todos|projects|jobs|hackathons|documents|notifications)$",
    )
    record_id: str = Field(min_length=1, max_length=300)


class EveRestoreResponse(BaseModel):
    message: str
    changed_resources: list[str] = Field(default_factory=list)


class EveSessionCreateRequest(BaseModel):
    messages: list[EveMessage] = Field(default_factory=list, max_length=MAX_MESSAGES)


class EveSessionChange(BaseModel):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)] | None = None
    pinned: bool | None = None


class EveSessionSummary(BaseModel):
    id: str
    title: str
    pinned: bool
    updated_at: str
    preview: str


class EveInstructions(BaseModel):
    about_user: str = Field(default="", max_length=MAX_INSTRUCTION_CHARS)
    answer_style: str = Field(default="", max_length=MAX_INSTRUCTION_CHARS)


class EveSessionResponse(BaseModel):
    session: dict


class EveSessionListResponse(BaseModel):
    sessions: list[dict]


class EveMemory(BaseModel):
    id: str
    content: str
    created_at: datetime | None = None
    updated_at: datetime | None = None


class EveMemoryCreate(BaseModel):
    content: str = Field(min_length=1, max_length=2000)


class EveMemoriesResponse(BaseModel):
    memories: list[EveMemory]


class EveMemoryDeleteResponse(BaseModel):
    message: str


class EveMemorySettingsUpdate(BaseModel):
    auto_remember: bool


class EveMemorySettingsResponse(BaseModel):
    auto_remember: bool
