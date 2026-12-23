"""WhatsApp repository — chats, messages, linked account and settings of one user."""

from app.repositories.whatsapp.account import (
    clear_whatsapp_session,
    delete_all_whatsapp_data,
    get_whatsapp_settings,
    get_whatsapp_status,
    save_whatsapp_session,
    save_whatsapp_settings,
)
from app.repositories.whatsapp.approvals import (
    add_whatsapp_approval,
    list_whatsapp_approvals,
    take_whatsapp_approval,
)
from app.repositories.whatsapp.chats import (
    InvalidCursorError,
    create_whatsapp_chat,
    delete_whatsapp_chat,
    get_whatsapp_chat,
    get_whatsapp_chat_names,
    list_whatsapp_chats,
    mark_chat_as_read,
    sync_whatsapp_chats,
    update_whatsapp_chat,
)
from app.repositories.whatsapp.messages import (
    add_message_reaction,
    delete_whatsapp_message,
    get_whatsapp_media_data,
    get_whatsapp_message,
    list_whatsapp_messages,
    save_whatsapp_message,
    save_whatsapp_messages,
    update_message_status,
    update_whatsapp_message,
    without_media_file,
)

__all__ = [
    "InvalidCursorError",
    "add_message_reaction",
    "add_whatsapp_approval",
    "clear_whatsapp_session",
    "create_whatsapp_chat",
    "delete_all_whatsapp_data",
    "delete_whatsapp_chat",
    "delete_whatsapp_message",
    "get_whatsapp_chat",
    "get_whatsapp_chat_names",
    "get_whatsapp_media_data",
    "get_whatsapp_message",
    "get_whatsapp_settings",
    "get_whatsapp_status",
    "list_whatsapp_approvals",
    "list_whatsapp_chats",
    "list_whatsapp_messages",
    "mark_chat_as_read",
    "save_whatsapp_message",
    "save_whatsapp_messages",
    "save_whatsapp_session",
    "save_whatsapp_settings",
    "sync_whatsapp_chats",
    "take_whatsapp_approval",
    "update_message_status",
    "update_whatsapp_chat",
    "update_whatsapp_message",
    "without_media_file",
]
