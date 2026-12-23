"""WhatsApp service facade — preserves the public WhatsAppService API."""

from app.services.whatsapp import eve_ai, incoming, messaging, session
from app.services.whatsapp.worker_client import WorkerError


class WhatsAppService:
    get_status = staticmethod(session.get_status)
    initiate_pairing = staticmethod(session.initiate_pairing)
    disconnect = staticmethod(session.disconnect)
    sync_contacts = staticmethod(session.sync_contacts)
    list_chats = staticmethod(messaging.list_chats)
    update_chat = staticmethod(messaging.update_chat)
    get_messages = staticmethod(messaging.get_messages)
    get_media = staticmethod(messaging.get_media)
    send_message = staticmethod(messaging.send_message)
    retry_message = staticmethod(messaging.retry_message)
    react_to_message = staticmethod(messaging.react_to_message)
    answer_with_eve = staticmethod(messaging.answer_with_eve)
    handle_event = staticmethod(incoming.handle_event)
    follow_up = staticmethod(incoming.follow_up)
    _handle_eve_response = staticmethod(eve_ai.handle_eve_response)
    generate_draft = staticmethod(eve_ai.generate_draft)
    summarize_chat = staticmethod(eve_ai.summarize_chat)
    chat_about_summary = staticmethod(eve_ai.chat_about_summary)


__all__ = ["WhatsAppService", "WorkerError"]
