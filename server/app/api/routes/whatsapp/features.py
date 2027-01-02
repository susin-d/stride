"""Extended WhatsApp routes: new chat, edit, forward, rich messages, groups, privacy."""

from typing import List, Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.core.auth import get_current_user
from app.core.errors import bad_gateway, not_found
from app.db import SqlClient
from app.core.dependencies import resolve_db_client
from app.schemas.whatsapp import WhatsAppMessageResponse
from app.services.whatsapp import features, worker_client

router = APIRouter()


class StartChatPayload(BaseModel):
    phone_number: str = Field(min_length=5, max_length=32)


class EditMessagePayload(BaseModel):
    content: str = Field(min_length=1, max_length=4000)


class ForwardMessagePayload(BaseModel):
    target_chat_id: str = Field(min_length=1, max_length=128)


class PollPayload(BaseModel):
    chat_id: str = Field(min_length=1, max_length=128)
    question: str = Field(min_length=1, max_length=255)
    options: List[str] = Field(min_length=2, max_length=12)
    selectable_count: int = Field(default=1, ge=1, le=12)


class LocationPayload(BaseModel):
    chat_id: str = Field(min_length=1, max_length=128)
    latitude: float
    longitude: float
    name: str = Field(default="", max_length=128)
    address: str = Field(default="", max_length=255)


class ContactPayload(BaseModel):
    chat_id: str = Field(min_length=1, max_length=128)
    display_name: str = Field(min_length=1, max_length=128)
    phone_number: str = Field(min_length=5, max_length=32)


class StickerPayload(BaseModel):
    chat_id: str = Field(min_length=1, max_length=128)
    data_uri: str = Field(min_length=10)
    mime_type: str = Field(default="image/webp", max_length=64)


class CreateGroupPayload(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    participants: List[str] = Field(default_factory=list)


class GroupNamePayload(BaseModel):
    name: str = Field(min_length=1, max_length=100)


class GroupTopicPayload(BaseModel):
    topic: str = Field(default="", max_length=512)


class GroupPhotoPayload(BaseModel):
    data_uri: str = Field(min_length=10)


class GroupParticipantsPayload(BaseModel):
    participants: List[str] = Field(min_length=1)
    action: Literal["add", "remove", "promote", "demote"]


class DisappearingPayload(BaseModel):
    timer_seconds: int = Field(ge=0)


class BlocklistPayload(BaseModel):
    chat_id: str = Field(min_length=1, max_length=128)
    action: Literal["block", "unblock"]


class PrivacySettingPayload(BaseModel):
    setting: str = Field(min_length=1, max_length=32)
    value: str = Field(min_length=1, max_length=32)


class LinkGroupPayload(BaseModel):
    community_id: str = Field(min_length=1, max_length=128)
    group_id: str = Field(min_length=1, max_length=128)


@router.post("/chats/start")
async def start_chat(payload: StartChatPayload, current_user: dict = Depends(get_current_user), db: SqlClient = Depends(resolve_db_client)):
    try:
        return await features.check_and_start_chat(db, current_user["uid"], payload.phone_number)
    except worker_client.WorkerError as error:
        raise bad_gateway(str(error)) from error


@router.patch("/chats/{chat_id}/messages/{message_id}")
async def edit_message(chat_id: str, message_id: str, payload: EditMessagePayload, current_user: dict = Depends(get_current_user), db: SqlClient = Depends(resolve_db_client)):
    try:
        ok = await features.edit_message(db, current_user["uid"], chat_id, message_id, payload.content)
    except worker_client.WorkerError as error:
        raise bad_gateway(str(error)) from error
    if not ok:
        raise not_found("Message not found.")
    return {"status": "ok", "content": payload.content}


@router.post("/chats/{chat_id}/messages/{message_id}/forward", response_model=WhatsAppMessageResponse)
async def forward_message(chat_id: str, message_id: str, payload: ForwardMessagePayload, current_user: dict = Depends(get_current_user), db: SqlClient = Depends(resolve_db_client)):
    try:
        msg = await features.forward_message(db, current_user["uid"], chat_id, message_id, payload.target_chat_id)
    except worker_client.WorkerError as error:
        raise bad_gateway(str(error)) from error
    if not msg:
        raise not_found("Message not found or has no forwardable text.")
    return msg


@router.post("/send/poll", response_model=WhatsAppMessageResponse)
async def send_poll(payload: PollPayload, current_user: dict = Depends(get_current_user), db: SqlClient = Depends(resolve_db_client)):
    try:
        return await features.send_poll(db, current_user["uid"], payload.chat_id, payload.question, payload.options, payload.selectable_count)
    except worker_client.WorkerError as error:
        raise bad_gateway(str(error)) from error


@router.post("/send/location", response_model=WhatsAppMessageResponse)
async def send_location(payload: LocationPayload, current_user: dict = Depends(get_current_user), db: SqlClient = Depends(resolve_db_client)):
    try:
        return await features.send_location(db, current_user["uid"], payload.chat_id, payload.latitude, payload.longitude, payload.name, payload.address)
    except worker_client.WorkerError as error:
        raise bad_gateway(str(error)) from error


@router.post("/send/contact", response_model=WhatsAppMessageResponse)
async def send_contact(payload: ContactPayload, current_user: dict = Depends(get_current_user), db: SqlClient = Depends(resolve_db_client)):
    try:
        return await features.send_contact(db, current_user["uid"], payload.chat_id, payload.display_name, payload.phone_number)
    except worker_client.WorkerError as error:
        raise bad_gateway(str(error)) from error


@router.post("/send/sticker", response_model=WhatsAppMessageResponse)
async def send_sticker(payload: StickerPayload, current_user: dict = Depends(get_current_user), db: SqlClient = Depends(resolve_db_client)):
    try:
        return await features.send_sticker(db, current_user["uid"], payload.chat_id, payload.data_uri, payload.mime_type)
    except worker_client.WorkerError as error:
        raise bad_gateway(str(error)) from error


@router.post("/groups")
async def create_group(payload: CreateGroupPayload, current_user: dict = Depends(get_current_user), db: SqlClient = Depends(resolve_db_client)):
    try:
        return await features.create_group(db, current_user["uid"], payload.name, payload.participants)
    except worker_client.WorkerError as error:
        raise bad_gateway(str(error)) from error


@router.patch("/groups/{group_id}/name")
async def update_group_name(group_id: str, payload: GroupNamePayload, current_user: dict = Depends(get_current_user), db: SqlClient = Depends(resolve_db_client)):
    try:
        return await features.update_group_name(db, current_user["uid"], group_id, payload.name)
    except worker_client.WorkerError as error:
        raise bad_gateway(str(error)) from error


@router.patch("/groups/{group_id}/topic")
async def update_group_topic(group_id: str, payload: GroupTopicPayload, current_user: dict = Depends(get_current_user), db: SqlClient = Depends(resolve_db_client)):
    try:
        return await features.update_group_topic(db, current_user["uid"], group_id, payload.topic)
    except worker_client.WorkerError as error:
        raise bad_gateway(str(error)) from error


@router.put("/groups/{group_id}/photo")
async def update_group_photo(group_id: str, payload: GroupPhotoPayload, current_user: dict = Depends(get_current_user)):
    try:
        return await features.update_group_photo(current_user["uid"], group_id, payload.data_uri)
    except worker_client.WorkerError as error:
        raise bad_gateway(str(error)) from error


@router.post("/groups/{group_id}/participants")
async def update_group_participants(group_id: str, payload: GroupParticipantsPayload, current_user: dict = Depends(get_current_user)):
    try:
        return await features.update_group_participants(current_user["uid"], group_id, payload.participants, payload.action)
    except worker_client.WorkerError as error:
        raise bad_gateway(str(error)) from error


@router.post("/chats/{chat_id}/disappearing")
async def set_disappearing(chat_id: str, payload: DisappearingPayload, current_user: dict = Depends(get_current_user)):
    try:
        return await features.set_disappearing(current_user["uid"], chat_id, payload.timer_seconds)
    except worker_client.WorkerError as error:
        raise bad_gateway(str(error)) from error


@router.get("/blocklist")
async def get_blocklist(current_user: dict = Depends(get_current_user)):
    try:
        return await features.get_blocklist(current_user["uid"])
    except worker_client.WorkerError as error:
        raise bad_gateway(str(error)) from error


@router.post("/blocklist")
async def update_blocklist(payload: BlocklistPayload, current_user: dict = Depends(get_current_user)):
    try:
        return await features.update_blocklist(current_user["uid"], payload.chat_id, payload.action)
    except worker_client.WorkerError as error:
        raise bad_gateway(str(error)) from error


@router.get("/privacy")
async def get_privacy_settings(current_user: dict = Depends(get_current_user)):
    try:
        return await features.get_privacy_settings(current_user["uid"])
    except worker_client.WorkerError as error:
        raise bad_gateway(str(error)) from error


@router.put("/privacy")
async def set_privacy_setting(payload: PrivacySettingPayload, current_user: dict = Depends(get_current_user)):
    try:
        return await features.set_privacy_setting(current_user["uid"], payload.setting, payload.value)
    except worker_client.WorkerError as error:
        raise bad_gateway(str(error)) from error


@router.get("/newsletters")
async def get_newsletters(current_user: dict = Depends(get_current_user)):
    try:
        return await features.get_newsletters(current_user["uid"])
    except worker_client.WorkerError as error:
        raise bad_gateway(str(error)) from error


@router.get("/communities/{community_id}/subgroups")
async def get_subgroups(community_id: str, current_user: dict = Depends(get_current_user)):
    try:
        return await features.get_subgroups(current_user["uid"], community_id)
    except worker_client.WorkerError as error:
        raise bad_gateway(str(error)) from error


@router.post("/communities/link")
async def link_group(payload: LinkGroupPayload, current_user: dict = Depends(get_current_user)):
    try:
        return await features.link_group(current_user["uid"], payload.community_id, payload.group_id)
    except worker_client.WorkerError as error:
        raise bad_gateway(str(error)) from error
