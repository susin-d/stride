"""Extended WhatsApp actions backed by the Go WhatsMeow worker."""

import asyncio
from datetime import datetime, timezone
from typing import Any, Optional

from app.core.whatsapp_ws_manager import whatsapp_ws_manager
from app.db import SqlClient
from app.repositories import whatsapp as whatsapp_repo
from app.schemas.whatsapp import WhatsAppMediaAttachment, WhatsAppMessageResponse
from app.services.whatsapp import worker_client
from app.services.whatsapp.outbound import new_message_id


async def _store_outgoing(
    database: SqlClient,
    user_id: str,
    chat_id: str,
    message_id: str,
    content: str,
    *,
    is_forwarded: bool = False,
    media: Optional[WhatsAppMediaAttachment] = None,
) -> WhatsAppMessageResponse:
    msg = WhatsAppMessageResponse(
        id=message_id,
        chat_id=chat_id,
        sender_id="me",
        is_from_me=True,
        content=content,
        timestamp=datetime.now(timezone.utc),
        status="sent",
        is_forwarded=is_forwarded,
        media=media,
    )
    await asyncio.to_thread(whatsapp_repo.save_whatsapp_message, database, user_id, chat_id, msg)
    clean = whatsapp_repo.without_media_file(msg)
    await whatsapp_ws_manager.broadcast_to_user(
        user_id, {"type": "new_message", "message": clean.model_dump(mode="json")}
    )
    return clean


async def check_and_start_chat(database: SqlClient, user_id: str, phone_number: str) -> dict[str, Any]:
    res = await worker_client.post_action("check-number", {"userId": user_id, "phoneNumber": phone_number})
    if not res.get("exists") or not res.get("jid"):
        return {"exists": False, "phone_number": res.get("phoneNumber") or phone_number}
    jid = res["jid"]
    phone = res.get("phoneNumber") or phone_number
    await asyncio.to_thread(
        whatsapp_repo.create_whatsapp_chat, database, user_id, jid, name=f"+{phone}", phone_number=phone
    )
    await whatsapp_ws_manager.broadcast_to_user(user_id, {"type": "chats_synced", "count": 1})
    return {"exists": True, "chat_id": jid, "phone_number": phone}


async def edit_message(
    database: SqlClient, user_id: str, chat_id: str, message_id: str, content: str
) -> bool:
    existing = await asyncio.to_thread(whatsapp_repo.get_whatsapp_message, database, user_id, chat_id, message_id)
    if not existing:
        return False
    await worker_client.post_action(
        "edit", {"userId": user_id, "chatId": chat_id, "messageId": message_id, "content": content}
    )
    await asyncio.to_thread(
        whatsapp_repo.update_whatsapp_message, database, user_id, chat_id, message_id, {"content": content}
    )
    await whatsapp_ws_manager.broadcast_to_user(
        user_id, {"type": "message_updated", "chat_id": chat_id, "message_id": message_id, "content": content}
    )
    return True


async def forward_message(
    database: SqlClient, user_id: str, chat_id: str, message_id: str, target_chat_id: str
) -> Optional[WhatsAppMessageResponse]:
    source = await asyncio.to_thread(whatsapp_repo.get_whatsapp_message, database, user_id, chat_id, message_id)
    if not source or not source.content:
        return None
    new_id = new_message_id()
    await worker_client.post_action(
        "forward",
        {"userId": user_id, "targetChatId": target_chat_id, "messageId": new_id, "content": source.content},
    )
    return await _store_outgoing(database, user_id, target_chat_id, new_id, source.content, is_forwarded=True)


async def send_poll(
    database: SqlClient, user_id: str, chat_id: str, question: str, options: list[str], selectable_count: int = 1
) -> WhatsAppMessageResponse:
    msg_id = new_message_id()
    await worker_client.post_action(
        "poll",
        {
            "userId": user_id,
            "chatId": chat_id,
            "messageId": msg_id,
            "question": question,
            "options": options,
            "selectableCount": selectable_count,
        },
    )
    summary = f"Poll: {question}\n" + "\n".join(f"• {opt}" for opt in options)
    return await _store_outgoing(database, user_id, chat_id, msg_id, summary)


async def send_location(
    database: SqlClient,
    user_id: str,
    chat_id: str,
    latitude: float,
    longitude: float,
    name: str = "",
    address: str = "",
) -> WhatsAppMessageResponse:
    msg_id = new_message_id()
    await worker_client.post_action(
        "location",
        {
            "userId": user_id,
            "chatId": chat_id,
            "messageId": msg_id,
            "latitude": latitude,
            "longitude": longitude,
            "name": name,
            "address": address,
        },
    )
    label = name or address or f"{latitude:.5f}, {longitude:.5f}"
    return await _store_outgoing(database, user_id, chat_id, msg_id, f"Location: {label}")


async def send_contact(
    database: SqlClient, user_id: str, chat_id: str, display_name: str, phone_number: str
) -> WhatsAppMessageResponse:
    msg_id = new_message_id()
    await worker_client.post_action(
        "contact",
        {
            "userId": user_id,
            "chatId": chat_id,
            "messageId": msg_id,
            "displayName": display_name,
            "phoneNumber": phone_number,
        },
    )
    return await _store_outgoing(database, user_id, chat_id, msg_id, f"Contact: {display_name} ({phone_number})")


async def send_sticker(
    database: SqlClient, user_id: str, chat_id: str, data_uri: str, mime_type: str = "image/webp"
) -> WhatsAppMessageResponse:
    msg_id = new_message_id()
    await worker_client.post_action(
        "sticker",
        {"userId": user_id, "chatId": chat_id, "messageId": msg_id, "dataUri": data_uri, "mimeType": mime_type},
    )
    media = WhatsAppMediaAttachment(type="image", url=data_uri, mimetype=mime_type, filename="sticker.webp")
    return await _store_outgoing(database, user_id, chat_id, msg_id, "[Sticker]", media=media)


async def create_group(database: SqlClient, user_id: str, name: str, participants: list[str]) -> dict[str, Any]:
    res = await worker_client.post_action(
        "groups", {"userId": user_id, "name": name, "participants": participants}
    )
    group_id = res.get("id")
    if group_id:
        await asyncio.to_thread(
            whatsapp_repo.create_whatsapp_chat, database, user_id, group_id, name=res.get("name") or name
        )
        await whatsapp_ws_manager.broadcast_to_user(user_id, {"type": "chats_synced", "count": 1})
    return res


async def update_group_name(database: SqlClient, user_id: str, group_id: str, name: str) -> dict[str, Any]:
    res = await worker_client.post_action("groups/name", {"userId": user_id, "groupId": group_id, "name": name})
    await asyncio.to_thread(whatsapp_repo.update_whatsapp_chat, database, user_id, group_id, {"name": name})
    await whatsapp_ws_manager.broadcast_to_user(
        user_id, {"type": "chat_updated", "chat_id": group_id, "changes": {"name": name}}
    )
    return res


async def update_group_topic(database: SqlClient, user_id: str, group_id: str, topic: str) -> dict[str, Any]:
    res = await worker_client.post_action("groups/topic", {"userId": user_id, "groupId": group_id, "topic": topic})
    await asyncio.to_thread(whatsapp_repo.update_whatsapp_chat, database, user_id, group_id, {"description": topic})
    await whatsapp_ws_manager.broadcast_to_user(
        user_id, {"type": "chat_updated", "chat_id": group_id, "changes": {"description": topic}}
    )
    return res


async def update_group_photo(user_id: str, group_id: str, data_uri: str) -> dict[str, Any]:
    return await worker_client.post_action("groups/photo", {"userId": user_id, "groupId": group_id, "dataUri": data_uri})


async def update_group_participants(
    user_id: str, group_id: str, participants: list[str], action: str
) -> dict[str, Any]:
    return await worker_client.post_action(
        "groups/participants",
        {"userId": user_id, "groupId": group_id, "participants": participants, "action": action},
    )


async def set_disappearing(user_id: str, chat_id: str, timer_seconds: int) -> dict[str, Any]:
    return await worker_client.post_action(
        "disappearing", {"userId": user_id, "chatId": chat_id, "timerSeconds": timer_seconds}
    )


async def get_blocklist(user_id: str) -> dict[str, Any]:
    return await worker_client.get_action(f"blocklist/{user_id}")


async def update_blocklist(user_id: str, chat_id: str, action: str) -> dict[str, Any]:
    return await worker_client.post_action("blocklist", {"userId": user_id, "chatId": chat_id, "action": action})


async def get_privacy_settings(user_id: str) -> dict[str, Any]:
    return await worker_client.get_action(f"privacy/{user_id}")


async def set_privacy_setting(user_id: str, setting: str, value: str) -> dict[str, Any]:
    return await worker_client.post_action("privacy", {"userId": user_id, "setting": setting, "value": value})


async def get_newsletters(user_id: str) -> dict[str, Any]:
    return await worker_client.get_action(f"newsletters/{user_id}")


async def get_subgroups(user_id: str, community_id: str) -> dict[str, Any]:
    return await worker_client.get_action(f"communities/{user_id}/{community_id}/subgroups")


async def link_group(user_id: str, community_id: str, group_id: str) -> dict[str, Any]:
    return await worker_client.post_action(
        "communities/link", {"userId": user_id, "communityId": community_id, "groupId": group_id}
    )
