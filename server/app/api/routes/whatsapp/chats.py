"""WhatsApp chat listing, message history, and AI summary routes."""

from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, BackgroundTasks, Depends, Query
from app.db import SqlClient
from app.core.dependencies import resolve_db_client

from app.core.auth import get_current_user
from app.core.errors import bad_request, not_found
from app.repositories import whatsapp as whatsapp_repo
from app.schemas.whatsapp import (
    WhatsAppChatListResponse,
    WhatsAppChatResponse,
    WhatsAppChatUpdate,
    WhatsAppEveDraftRequest,
    WhatsAppMessageResponse,
    WhatsAppSummaryChatRequest,
)
from app.services.whatsapp import WhatsAppService

router = APIRouter()


@router.get("/chats", response_model=WhatsAppChatListResponse)
async def list_whatsapp_chats(
    background_tasks: BackgroundTasks,
    limit: int = Query(default=30, ge=1, le=100, description="Max number of chats to return"),
    cursor: Optional[str] = Query(default=None, max_length=512, description="next_cursor of the previous page"),
    current_user: dict = Depends(get_current_user),
    database: SqlClient = Depends(resolve_db_client),
):
    try:
        page = await WhatsAppService.list_chats(database, current_user["uid"], limit=limit, cursor=cursor)
    except whatsapp_repo.InvalidCursorError as error:
        raise bad_request("Invalid pagination cursor.") from error
    if not cursor:
        background_tasks.add_task(WhatsAppService.sync_contacts, database, current_user["uid"])
    return page


@router.patch("/chats/{chat_id}", response_model=WhatsAppChatResponse)
async def update_whatsapp_chat(chat_id: str, payload: WhatsAppChatUpdate, current_user: dict = Depends(get_current_user), database: SqlClient = Depends(resolve_db_client)):
    changes = payload.model_dump(exclude_none=True)
    chat = await WhatsAppService.update_chat(database, current_user["uid"], chat_id, changes)
    if not chat:
        raise not_found("Chat not found.")
    return chat


@router.delete("/chats/{chat_id}")
def delete_whatsapp_chat(chat_id: str, current_user: dict = Depends(get_current_user), database: SqlClient = Depends(resolve_db_client)):
    whatsapp_repo.delete_whatsapp_chat(database, current_user["uid"], chat_id)
    return {"status": "ok"}


@router.get("/chats/{chat_id}/messages", response_model=List[WhatsAppMessageResponse])
async def get_whatsapp_messages(
    chat_id: str,
    limit: int = Query(default=50, ge=1, le=100),
    before: Optional[datetime] = Query(default=None, description="Timestamp of the oldest loaded message"),
    before_id: Optional[str] = Query(default=None, max_length=128, description="Id of the oldest loaded message"),
    current_user: dict = Depends(get_current_user),
    database: SqlClient = Depends(resolve_db_client),
):
    return await WhatsAppService.get_messages(database, current_user["uid"], chat_id, limit=limit, before=before, before_id=before_id)


@router.post("/chats/{chat_id}/read")
def mark_chat_read(chat_id: str, current_user: dict = Depends(get_current_user), database: SqlClient = Depends(resolve_db_client)):
    whatsapp_repo.mark_chat_as_read(database, current_user["uid"], chat_id)
    return {"status": "ok"}


@router.post("/chats/{chat_id}/summarize")
async def summarize_whatsapp_chat(chat_id: str, current_user: dict = Depends(get_current_user), database: SqlClient = Depends(resolve_db_client)):
    summary = await WhatsAppService.summarize_chat(database, current_user["uid"], chat_id)
    return {"summary": summary}


@router.post("/chats/{chat_id}/summary-chat")
async def chat_about_whatsapp_summary_endpoint(chat_id: str, payload: WhatsAppSummaryChatRequest, current_user: dict = Depends(get_current_user), database: SqlClient = Depends(resolve_db_client)):
    reply = await WhatsAppService.chat_about_summary(database=database, user_id=current_user["uid"], chat_id=chat_id, summary=payload.summary, messages=[m.model_dump() for m in payload.messages])
    return {"reply": reply}


@router.post("/eve-draft")
async def generate_eve_draft(payload: WhatsAppEveDraftRequest, current_user: dict = Depends(get_current_user), database: SqlClient = Depends(resolve_db_client)):
    draft = await WhatsAppService.generate_draft(database=database, user_id=current_user["uid"], chat_id=payload.chat_id, instruction=payload.instruction or "Draft a friendly reply")
    return {"draft": draft}
