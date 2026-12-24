"""Chat and page sources return their latest entries on every sync; this picks the ones not read before."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any

from app.services.scheduler import parse_dt

_KEPT_IDS = 200  # several times what one sync returns


@dataclass(frozen=True)
class Message:
    id: str
    created_at: datetime | None
    text: str


def unread_messages(messages: list[Message], source: dict[str, Any]) -> list[Message]:
    seen = source["config"].get("seen_ids")
    if seen is not None:
        return [message for message in messages if message.id not in seen]
    # Synced before ids were kept: whatever is older than the last successful sync was read by it
    last_sync = parse_dt(source.get("last_synced_at"))
    if not last_sync or source.get("last_error"):
        return messages
    return [message for message in messages if not message.created_at or message.created_at > last_sync]


def remember_ids(messages: list[Message], source: dict[str, Any]) -> list[str]:
    current = [message.id for message in messages]
    earlier = [known for known in source["config"].get("seen_ids") or [] if known not in current]
    return [*current, *earlier][:_KEPT_IDS]
