"""SQL for WhatsApp chats and messages. Functions never commit; the caller owns the transaction."""

from app.db.sql.whatsapp._shared import split_media
from app.db.sql.whatsapp.approvals import add_approval, delete_user_approvals, list_approvals, take_approval
from app.db.sql.whatsapp.chats import (
    clear_chat,
    delete_user_data,
    ensure_chat,
    get_chats,
    list_chats,
    set_unread,
    sync_chats,
    update_chat,
)
from app.db.sql.whatsapp.messages import (
    add_messages,
    get_message,
    list_messages,
    load_media_data,
    raise_status,
    remove_message,
    update_message,
)

__all__ = [
    "add_approval",
    "add_messages",
    "clear_chat",
    "delete_user_approvals",
    "delete_user_data",
    "ensure_chat",
    "get_chats",
    "get_message",
    "list_approvals",
    "list_chats",
    "list_messages",
    "load_media_data",
    "raise_status",
    "remove_message",
    "set_unread",
    "split_media",
    "sync_chats",
    "take_approval",
    "update_chat",
    "update_message",
]
