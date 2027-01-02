"""Chat sessions with Eve."""

from typing import Any

from app.core.rls import set_rls_user
from app.db import SqlClient
from app.db.sql.eve import EVE_SESSIONS, find_eve_sessions
from app.repositories.user_rows import UserRows

DEFAULT_TITLE = "New chat"
STARTER_MESSAGE = {
    "role": "assistant",
    "content": "Hi, I\u2019m Eve. I can read, create, update, delete, and restore your workspace records.",
}
MAX_TITLE_LENGTH = 48
MAX_PREVIEW_LENGTH = 60
EXCERPT_LEAD = 20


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


def _summary(session: dict[str, Any], preview: str | None = None) -> dict[str, Any]:
    return {
        **{name: session[name] for name in ("id", "title", "pinned", "updated_at")},
        "preview": preview or _preview(session["messages"]),
    }


def list_sessions(database: SqlClient, user_id: str, limit: int = 50) -> list[dict[str, Any]]:
    """Pinned chats first, then the newest."""
    with database.batch_transaction(user_id):
        rows = _rows(database, user_id)
        pinned = rows.list(order_by="updated_at", pinned=True)
        newest = rows.list(order_by="updated_at", pinned=False, limit=limit)
    return [_summary(session) for session in [*pinned, *newest]]


def _excerpt(session: dict[str, Any], text: str) -> str | None:
    """The words around the text in the newest message that has it."""
    wanted = text.casefold()
    for message in reversed(session["messages"]):
        content = " ".join(str(message.get("content") or "").split())
        position = content.casefold().find(wanted)
        if position >= 0:
            start = max(0, position - EXCERPT_LEAD)
            return ("\u2026" if start else "") + _clip(content[start:], MAX_PREVIEW_LENGTH + len(text))
    return None


def search_sessions(database: SqlClient, user_id: str, text: str, limit: int = 50) -> list[dict[str, Any]]:
    """Chats with the text in the title or a message. The preview shows the place."""
    results: list[dict[str, Any]] = []
    with database.transaction() as session:
        set_rls_user(session, user_id)
        for chat in find_eve_sessions(session, user_id, text):
            excerpt = _excerpt(chat, " ".join(text.split()))
            if excerpt or text.casefold() in chat["title"].casefold():
                results.append(_summary(chat, excerpt))
            if len(results) == limit:
                break
    return results


def change_session(database: SqlClient, user_id: str, session_id: str, changes: dict[str, Any]) -> dict[str, Any]:
    """Rename or pin a chat."""
    changed = _rows(database, user_id).update(session_id, changes)
    if changed is None:
        raise ValueError("Session not found.")
    return _summary(changed)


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
    with database.batch_transaction(user_id):
        title = get_session(database, user_id, session_id)["title"]
        if title == DEFAULT_TITLE:
            title = _derive_title(messages)
        saved = _rows(database, user_id).update(session_id, {"title": title, "messages": messages})
        if saved is None:
            raise ValueError("Session not found.")
        return saved


def delete_session(database: SqlClient, user_id: str, session_id: str) -> bool:
    return _rows(database, user_id).delete(session_id)
