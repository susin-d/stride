"""Chat sessions with Eve."""

from typing import Any

from app.db import SqlClient
from app.db.sql.eve import EVE_SESSIONS
from app.repositories.user_rows import UserRows

DEFAULT_TITLE = "New chat"
STARTER_MESSAGE = {
    "role": "assistant",
    "content": "Hi, I\u2019m Eve. I can read, create, update, delete, and restore your workspace records.",
}
MAX_TITLE_LENGTH = 48
MAX_PREVIEW_LENGTH = 60


def _rows(database: SqlClient, user_id: str) -> UserRows:
    return UserRows(database, EVE_SESSIONS, user_id)


def _clip(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    return f"{text[: limit - 1].rstrip()}\u2026"


def _first_user_message(messages: list[dict[str, Any]]) -> str | None:
    for message in messages:
        if message.get("role") == "user" and message.get("content"):
            return message["content"]
    return None


def _derive_title(messages: list[dict[str, Any]]) -> str:
    first = _first_user_message(messages)
    return _clip(first, MAX_TITLE_LENGTH) if first else DEFAULT_TITLE


def _preview(messages: list[dict[str, Any]]) -> str:
    for message in reversed(messages):
        if message.get("content"):
            return _clip(message["content"], MAX_PREVIEW_LENGTH)
    return DEFAULT_TITLE


def list_sessions(database: SqlClient, user_id: str, limit: int = 50) -> list[dict[str, Any]]:
    return [
        {
            "id": session["id"],
            "title": session["title"],
            "updated_at": session["updated_at"],
            "preview": _preview(session["messages"]),
        }
        for session in _rows(database, user_id).list(order_by="updated_at", limit=limit)
    ]


def create_session(
    database: SqlClient, user_id: str, messages: list[dict[str, Any]] | None = None
) -> dict[str, Any]:
    messages = messages or [STARTER_MESSAGE]
    return _rows(database, user_id).create({"title": _derive_title(messages), "messages": messages})


def get_session(database: SqlClient, user_id: str, session_id: str) -> dict[str, Any]:
    session = _rows(database, user_id).get(session_id)
    if session is None:
        raise ValueError("Session not found.")
    return session


def save_messages(
    database: SqlClient, user_id: str, session_id: str, messages: list[dict[str, Any]]
) -> dict[str, Any]:
    title = get_session(database, user_id, session_id)["title"]
    if title == DEFAULT_TITLE:
        title = _derive_title(messages)
    saved = _rows(database, user_id).update(session_id, {"title": title, "messages": messages})
    if saved is None:
        raise ValueError("Session not found.")
    return saved


def delete_session(database: SqlClient, user_id: str, session_id: str) -> bool:
    return _rows(database, user_id).delete(session_id)
