"""AI extraction engine for all incoming sources (text, emails, chats, calls, images)."""

from __future__ import annotations

import json
import re
from typing import Any

from app.db import SqlClient
from app.services.ai_models import PROVIDER_CLIENTS, any_provider_available, resolve_ai_config
from app.services.prompts import unified_schedule_intake_prompt
from app.services.user_time import describe_now, user_zone, with_readable_utc_times

_TIME_FIELDS = ("start_at", "end_at")


def parse_extracted_json(raw: str | None, max_items: int = 8) -> list[dict[str, Any]]:
    if not raw:
        return []
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw.strip(), flags=re.IGNORECASE).strip()
    try:
        parsed = json.loads(text)
    except Exception:
        match = re.search(r"\{.*\}", text, flags=re.DOTALL)
        if not match:
            return []
        try:
            parsed = json.loads(match.group(0))
        except Exception:
            return []

    items = parsed.get("items") if isinstance(parsed, dict) else parsed
    if not isinstance(items, list):
        return []
    return [item for item in items if isinstance(item, dict)][:max_items]


def extract_candidates(
    database: SqlClient,
    user_id: str,
    *,
    source: str,
    source_label: str,
    text: str,
    attachments: list[dict[str, Any]] | None = None,
    max_items: int = 8,
) -> list[dict[str, Any]]:
    """Run the user's configured AI provider to extract structured schedule candidates."""
    cleaned = (text or "").strip()
    if not cleaned and not attachments:
        return []
    if not any_provider_available():
        return []

    config = resolve_ai_config(database, user_id)
    client = PROVIDER_CLIENTS[config.provider](config.client_options)
    zone = user_zone(database, user_id)
    instructions = unified_schedule_intake_prompt(
        source=source,
        source_label=source_label,
        local_now=describe_now(zone),
        max_items=max_items,
    )
    user_msg: dict[str, Any] = {
        "role": "user",
        "content": cleaned[:16000] if cleaned else "Extract all schedule events, classes, and tasks from the attached image.",
    }
    if attachments:
        user_msg["attachments"] = attachments

    conversation = client.normalize_messages([user_msg])
    response = client.call(
        model=config.model,
        instructions=instructions,
        conversation=conversation,
        tools=[],
    )
    items = parse_extracted_json(getattr(response, "text", None), max_items=max_items)
    return [with_readable_utc_times(item, _TIME_FIELDS, zone) for item in items]
