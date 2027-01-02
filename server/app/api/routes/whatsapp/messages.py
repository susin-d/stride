"""WhatsApp send / retry / media / reaction / star / pin / delete routes."""

import asyncio

from fastapi import APIRouter, BackgroundTasks, Depends, Response, status
from pydantic import BaseModel, Field
from app.db import SqlClient
from app.core.dependencies import resolve_db_client

from app.core.auth import get_current_user
from app.core.errors import not_found
from app.core.whatsapp_ws_manager import whatsapp_ws_manager
from app.repositories import whatsapp as whatsapp_repo
from app.schemas.whatsapp import WhatsAppMessageCreate, WhatsAppMessageResponse
from app.services.whatsapp import WhatsAppService

_MESSAGE_PATH = "/chats/{chat_id}/messages/{message_id}"
_MESSAGE_MISSING = "Message not found."


class ReactPayload(BaseModel):
    emoji: str = Field(default="", max_length=8)


class StarPayload(BaseModel):
    is_starred: bool = True


class PinPayload(BaseModel):
    is_pinned: bool = True


router = APIRouter()


@router.post("/send", response_model=WhatsAppMessageResponse, status_code=status.HTTP_201_CREATED)
async def send_whatsapp_message(payload: WhatsAppMessageCreate, background_tasks: BackgroundTasks, current_user: dict = Depends(get_current_user), database: SqlClient = Depends(resolve_db_client)):
    message = await WhatsAppService.send_message(database=database, user_id=current_user["uid"], chat_id=payload.chat_id, content=payload.content, media=payload.media, reply_to_message_id=payload.reply_to_message_id)
    # Eve thinks for a while; the sent message must not wait for her.
    background_tasks.add_task(WhatsAppService.answer_with_eve, database, current_user["uid"], message)
    return message


@router.post(_MESSAGE_PATH + "/retry", response_model=WhatsAppMessageResponse)
async def retry_whatsapp_message(chat_id: str, message_id: str, current_user: dict = Depends(get_current_user), database: SqlClient = Depends(resolve_db_client)):
    message = await WhatsAppService.retry_message(database, current_user["uid"], chat_id, message_id)
    if not message:
        raise not_found("There is no failed message to send again.")
    return message


@router.get(_MESSAGE_PATH + "/media")
async def get_message_media(chat_id: str, message_id: str, current_user: dict = Depends(get_current_user), database: SqlClient = Depends(resolve_db_client)):
    media = await WhatsAppService.get_media(database, current_user["uid"], chat_id, message_id)
    if not media:
        raise not_found("This attachment is not available.")
    content, media_type = media
    # The sender chose the file type, so a browser must never open the file as a page.
    headers = {"Cache-Control": "private, max-age=86400", "Content-Disposition": "attachment", "X-Content-Type-Options": "nosniff"}
    return Response(content=content, media_type=media_type, headers=headers)


@router.post(_MESSAGE_PATH + "/react")
async def react_to_message(chat_id: str, message_id: str, payload: ReactPayload, current_user: dict = Depends(get_current_user), database: SqlClient = Depends(resolve_db_client)):
    if not await WhatsAppService.react_to_message(database, current_user["uid"], chat_id, message_id, payload.emoji):
        raise not_found(_MESSAGE_MISSING)
    return {"status": "ok"}


@router.post(_MESSAGE_PATH + "/star")
def star_message_endpoint(chat_id: str, message_id: str, payload: StarPayload, current_user: dict = Depends(get_current_user), database: SqlClient = Depends(resolve_db_client)):
    if not whatsapp_repo.update_whatsapp_message(database, current_user["uid"], chat_id, message_id, {"is_starred": payload.is_starred}):
        raise not_found(_MESSAGE_MISSING)
    return {"status": "ok", "is_starred": payload.is_starred}


@router.post(_MESSAGE_PATH + "/pin")
def pin_message_endpoint(chat_id: str, message_id: str, payload: PinPayload, current_user: dict = Depends(get_current_user), database: SqlClient = Depends(resolve_db_client)):
    if not whatsapp_repo.update_whatsapp_message(database, current_user["uid"], chat_id, message_id, {"is_pinned": payload.is_pinned}):
        raise not_found(_MESSAGE_MISSING)
    return {"status": "ok", "is_pinned": payload.is_pinned}


@router.delete(_MESSAGE_PATH)
async def delete_message_endpoint(chat_id: str, message_id: str, current_user: dict = Depends(get_current_user), database: SqlClient = Depends(resolve_db_client)):
    await asyncio.to_thread(
        whatsapp_repo.delete_whatsapp_message, database, current_user["uid"], chat_id, message_id
    )
    await whatsapp_ws_manager.broadcast_to_user(current_user["uid"], {"type": "message_deleted", "chat_id": chat_id, "message_id": message_id})
    return {"status": "ok"}
