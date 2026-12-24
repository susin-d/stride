"""Eve AI integration for WhatsApp: auto-replies, drafts, and summaries."""

import asyncio
from app.core.threads import run_slow
import logging
from datetime import datetime, timezone
from typing import List, Optional

from app.db import SqlClient
from app.repositories import whatsapp as whatsapp_repo
from app.schemas.whatsapp import WhatsAppMessageResponse
from app.services.approval_events import announce
from app.services.prompts import whatsapp_draft_prompt, whatsapp_summary_prompt
from app.services.whatsapp.approvals import request_message
from app.services.whatsapp.outbound import new_message_id, store_and_send

logger = logging.getLogger(__name__)


async def _ask_eve(database: SqlClient, user_id: str, messages: List[dict], **options) -> str:
    """Eve's answer. She can take many seconds, so she never runs on the event loop."""
    from app.services.eve import chat_with_eve

    text, _, _ = await run_slow(
        chat_with_eve, database=database, user={"uid": user_id}, messages=messages, **options
    )
    return (text or "").strip()


def _format_history(database: SqlClient, user_id: str, chat_id: str, limit: int) -> str:
    recent = whatsapp_repo.list_whatsapp_messages(database, user_id, chat_id, limit=limit)
    return "\n".join(
        f"[{'Me' if m.is_from_me else (m.sender_name or 'Them')}]: {m.content}" for m in recent
    )


async def handle_eve_response(
    database: SqlClient, user_id: str, chat_id: str, user_prompt: str, from_owner: bool = False
) -> None:
    """``from_owner`` is whether the user wrote the message; anybody else only gets Eve to look things up."""
    recent_messages = await asyncio.to_thread(
        whatsapp_repo.list_whatsapp_messages, database, user_id, chat_id, limit=10
    )
    # Only Eve's own replies are hers; what a contact wrote is something she is asked about.
    eve_conversation = [
        {"role": "assistant" if m.is_eve else "user", "content": m.content} for m in recent_messages if m.content
    ]
    if not eve_conversation or eve_conversation[-1]["content"] != user_prompt:
        eve_conversation.append({"role": "user", "content": user_prompt})

    is_error = False
    try:
        eve_reply_text = await _ask_eve(database, user_id, eve_conversation, read_only=not from_owner)
        if (
            not eve_reply_text
            or "could not generate a response" in eve_reply_text.lower()
            or "trouble processing" in eve_reply_text.lower()
        ):
            is_error = True
            logger.error(
                "[Eve WhatsApp Error] Eve produced empty or error response for user %s in chat %s: %s",
                user_id,
                chat_id,
                eve_reply_text,
            )
    except Exception as err:
        is_error = True
        logger.exception(
            "[Eve WhatsApp Error] Exception generating response for user %s in chat %s: %s",
            user_id,
            chat_id,
            err,
        )
        eve_reply_text = ""

    # She may have used her send tool while thinking, which leaves a request without telling open tabs.
    await announce(user_id)

    if is_error:
        logger.warning(
            "[Eve WhatsApp Blocked] Suppressing error message from being sent to external WhatsApp chat %s (user %s)",
            chat_id,
            user_id,
        )
        if chat_id != "eve":
            return
        eve_reply_text = "I could not generate a response. Please check the server logs for details."

    if chat_id != "eve":
        # Her answer would go to a contact, so the user has to approve it first.
        await asyncio.to_thread(request_message, database, user_id, chat_id, eve_reply_text, as_eve=True)
        await announce(user_id)
        return

    eve_msg = WhatsAppMessageResponse(
        id=new_message_id(),
        chat_id=chat_id,
        sender_id="eve",
        sender_name="Eve AI",
        is_from_me=False,
        is_eve=True,
        content=eve_reply_text,
        timestamp=datetime.now(timezone.utc),
        status="delivered",
    )
    await store_and_send(database, user_id, eve_msg)


async def generate_draft(
    database: SqlClient, user_id: str, chat_id: str, instruction: str
) -> str:
    history = await asyncio.to_thread(_format_history, database, user_id, chat_id, limit=10)
    prompt = whatsapp_draft_prompt(history, instruction)
    try:
        draft = await _ask_eve(database, user_id, [{"role": "user", "content": prompt}], read_only=True)
        if not draft or "could not generate a response" in draft.lower():
            logger.error("[Eve Draft Error] Could not generate draft reply for user %s in chat %s: %s", user_id, chat_id, draft)
            return ""
        return draft
    except Exception as err:
        logger.exception("[Eve Draft Error] Failed generating draft for chat %s: %s", chat_id, err)
        return ""


async def summarize_chat(database: SqlClient, user_id: str, chat_id: str) -> str:
    history = await asyncio.to_thread(_format_history, database, user_id, chat_id, limit=30)
    prompt = whatsapp_summary_prompt(history)
    try:
        summary = await _ask_eve(database, user_id, [{"role": "user", "content": prompt}], read_only=True)
        if not summary or "could not generate a response" in summary.lower():
            logger.error("[Eve Summary Error] Could not generate summary for user %s in chat %s: %s", user_id, chat_id, summary)
            return ""
        return summary
    except Exception as err:
        logger.exception("[Eve Summary Error] Failed summarizing chat %s: %s", chat_id, err)
        return ""


async def chat_about_summary(
    database: SqlClient,
    user_id: str,
    chat_id: str,
    summary: Optional[str],
    messages: List[dict],
) -> str:
    history_text = await asyncio.to_thread(_format_history, database, user_id, chat_id, limit=35)
    chat_obj = await asyncio.to_thread(whatsapp_repo.get_whatsapp_chat, database, user_id, chat_id)
    chat_name = chat_obj.name if chat_obj else chat_id

    system_context = (
        "You are Eve, an intelligent personal AI assistant helping the user review and interact with a WhatsApp conversation.\n"
        f"Target Chat: '{chat_name}' (ID: {chat_id})\n\n"
        f"=== Recent WhatsApp Messages History ===\n{history_text or 'No prior messages.'}\n\n"
    )
    if summary:
        system_context += f"=== AI Generated Conversation Summary ===\n{summary}\n\n"
    system_context += (
        "The user is asking questions, requesting deeper explanations, asking to draft replies, "
        "inquiring about specific participants, checking action items, or seeking scheduling guidance. "
        "Answer directly, helpfully, accurately, and concisely based on the conversation context."
    )

    eve_messages = [{"role": "system", "content": system_context}]
    for m in messages:
        role = m.get("role", "user")
        content = m.get("content", "")
        if role in ("user", "assistant") and content:
            eve_messages.append({"role": role, "content": content})

    if len(eve_messages) <= 1:
        return "How can I help you with this conversation?"

    try:
        return await _ask_eve(database, user_id, eve_messages)
    except Exception as err:
        logger.exception("[Eve Summary Chat Error] Failed for user %s on chat %s: %s", user_id, chat_id, err)
        return "I ran into an issue answering your question. Please try again."
