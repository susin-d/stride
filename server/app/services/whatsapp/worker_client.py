"""HTTP client for the Go worker that holds the WhatsApp connections."""

from typing import Any, Optional

import httpx

from app.core.config import settings
from app.core.http import get_shared_async_client

_QUICK = httpx.Timeout(1.5, connect=0.8)
_PAIR = httpx.Timeout(12.0, connect=2.0)
# The worker uploads attachments to WhatsApp before it answers. Giving up earlier than the
# worker does would show "failed" for a message that still goes out.
_SEND = httpx.Timeout(70.0, connect=2.0)


class WorkerError(RuntimeError):
    """The worker could not be reached or refused the request."""


async def _call(method: str, path: str, timeout: httpx.Timeout, json: Optional[dict] = None) -> dict[str, Any]:
    secret = settings.whatsapp_worker_secret
    headers = {"Authorization": f"Bearer {secret}"} if secret else None
    try:
        response = await get_shared_async_client().request(
            method, f"{settings.whatsapp_gateway_url}/session/{path}", json=json, headers=headers, timeout=timeout
        )
        response.raise_for_status()
        return response.json()
    except httpx.HTTPStatusError as error:
        raise WorkerError(f"WhatsApp worker answered {error.response.status_code}: {error.response.text[:200]}") from error
    except (httpx.HTTPError, ValueError) as error:
        raise WorkerError(f"WhatsApp worker is unreachable: {error}") from error


async def fetch_status(user_id: str) -> dict[str, Any]:
    return await _call("GET", f"status/{user_id}", _QUICK)


async def fetch_chats(user_id: str) -> list[dict[str, Any]]:
    return (await _call("GET", f"chats/{user_id}", _QUICK)).get("chats") or []


async def fetch_messages(user_id: str, chat_id: str) -> list[dict[str, Any]]:
    return (await _call("GET", f"messages/{user_id}/{chat_id}", _QUICK)).get("messages") or []


async def request_pairing(user_id: str, phone_number: Optional[str]) -> dict[str, Any]:
    payload = {"userId": user_id, **({"phoneNumber": phone_number} if phone_number else {})}
    return await _call("POST", "pair", _PAIR, payload)


async def disconnect(user_id: str) -> None:
    await _call("POST", "disconnect", _PAIR, {"userId": user_id})


async def send_message(user_id: str, chat_id: str, message: dict[str, Any]) -> None:
    await _call("POST", "send", _SEND, {"userId": user_id, "chatId": chat_id, **message})


async def react(user_id: str, chat_id: str, message_id: str, sender_id: str, emoji: str) -> None:
    payload = {"userId": user_id, "chatId": chat_id, "messageId": message_id, "senderId": sender_id, "reaction": emoji}
    await _call("POST", "react", _PAIR, payload)


async def post_action(path: str, payload: dict[str, Any], *, timeout: httpx.Timeout = _PAIR) -> dict[str, Any]:
    return await _call("POST", path, timeout, payload)


async def get_action(path: str, *, timeout: httpx.Timeout = _PAIR) -> dict[str, Any]:
    return await _call("GET", path, timeout)
