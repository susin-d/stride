"""Pydantic schemas for Gmail integration endpoints."""

from typing import Literal

from pydantic import BaseModel, Field


class GmailMessageSummary(BaseModel):
    id: str
    threadId: str | None = None
    snippet: str = ""
    labelIds: list[str] = []
    from_: str = Field("", alias="from")
    to: str = ""
    subject: str = "(No Subject)"
    date: str = ""
    internalDate: str | None = None
    isUnread: bool = False
    isStarred: bool = False

    model_config = {"populate_by_name": True}


class GmailAttachmentMeta(BaseModel):
    attachmentId: str
    filename: str
    mimeType: str = "application/octet-stream"
    size: int = 0


class GmailMessageDetail(GmailMessageSummary):
    bodyHtml: str = ""
    bodyText: str = ""
    attachments: list[GmailAttachmentMeta] = []


class GmailMessagesResponse(BaseModel):
    messages: list[GmailMessageSummary] = []
    nextPageToken: str | None = None
    resultSizeEstimate: int = 0


class GmailAttachmentUpload(BaseModel):
    filename: str = Field(..., min_length=1, max_length=255)
    mime_type: str = "application/octet-stream"
    data_base64: str = Field(..., min_length=1)


class GmailSendRequest(BaseModel):
    to: str = Field(..., min_length=1)
    subject: str = Field(..., min_length=1)
    body: str = ""
    body_html: str | None = None
    cc: str | None = None
    bcc: str | None = None
    attachments: list[GmailAttachmentUpload] = []
    reply_to_message_id: str | None = None
    thread_id: str | None = None


class GmailForwardRequest(BaseModel):
    to: str = Field(..., min_length=1)
    note: str = ""
    note_html: str | None = None
    cc: str | None = None
    bcc: str | None = None


class GmailDraftRequest(BaseModel):
    to: str = ""
    subject: str = ""
    body: str = ""
    body_html: str | None = None
    cc: str | None = None
    bcc: str | None = None
    attachments: list[GmailAttachmentUpload] = []
    reply_to_message_id: str | None = None
    thread_id: str | None = None


class GmailModifyRequest(BaseModel):
    add_label_ids: list[str] = []
    remove_label_ids: list[str] = []


class GmailLabelItem(BaseModel):
    id: str
    name: str
    type: str = "user"


class ScheduleTodoFromGmailRequest(BaseModel):
    gmail_message_id: str
    subject: str
    snippet: str = ""
    title: str | None = Field(default=None, min_length=1, max_length=300)
    due_date: str | None = None
    target: Literal["todo", "calendar"] = "todo"


class ScheduleEveFromGmailRequest(BaseModel):
    gmail_message_id: str
    subject: str
    snippet: str = ""
    sender: str = ""
    title: str | None = Field(default=None, min_length=1, max_length=120)
    prompt: str | None = Field(default=None, min_length=1, max_length=2000)
    schedule_type: Literal["one_time", "recurring"] = "one_time"
    action_type: Literal["chat_prompt", "voice_call"] = "chat_prompt"
    execute_at: str | None = None
    cron_expression: str | None = None
