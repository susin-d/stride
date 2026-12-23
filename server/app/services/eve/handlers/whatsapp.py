"""WhatsApp handlers — single responsibility: WhatsApp chat and message tools."""

from app.db import SqlClient


def handle_list_whatsapp_chats(database: SqlClient, user_id: str, arguments: dict) -> tuple[dict, None, None]:
    from app.repositories import whatsapp as wa_repo

    chats, _, _ = wa_repo.list_whatsapp_chats(database, user_id)
    return {"chats": [c.model_dump(mode="json") for c in chats]}, None, None



def handle_read_whatsapp_messages(database: SqlClient, user_id: str, arguments: dict) -> tuple[dict, None, None]:
    from app.repositories import whatsapp as wa_repo

    chat_id = arguments["chat_id"]
    limit = arguments.get("limit", 20)
    messages = wa_repo.list_whatsapp_messages(database, user_id, chat_id, limit=limit)
    return {"chat_id": chat_id, "messages": [m.model_dump(mode="json") for m in messages]}, None, None


def handle_send_whatsapp_message(database: SqlClient, user_id: str, arguments: dict) -> tuple[dict, str | None, None]:
    """Only asks the user; the message is sent when they approve it (see services/whatsapp/approvals.py)."""
    from app.services.approval_events import APPROVALS_RESOURCE
    from app.services.whatsapp.approvals import InvalidRequestError, request_message

    try:
        approval = request_message(database, user_id, arguments["chat_id"], arguments["content"])
    except InvalidRequestError as error:
        return {"sent": False, "error": str(error)}, None, None
    result = {
        "sent": False,
        "status": "waiting_for_approval",
        "chat_id": approval.chat_id,
        "content": approval.content,
        "note": "Not sent yet. Tell the user to approve or discard it on the card shown in Stride.",
    }
    return result, APPROVALS_RESOURCE, None


def handle_summarize_whatsapp_chat(database: SqlClient, user_id: str, arguments: dict) -> tuple[dict, None, None]:
    from app.repositories import whatsapp as wa_repo

    chat_id = arguments["chat_id"]
    messages = wa_repo.list_whatsapp_messages(database, user_id, chat_id, limit=20)
    formatted = "\n".join(f"{'Me' if m.is_from_me else (m.sender_name or 'Them')}: {m.content}" for m in messages)
    return {"chat_id": chat_id, "transcript": formatted}, None, None
