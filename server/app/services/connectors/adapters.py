"""Per-user token & webhook adapters for Notion, Slack, Discord, and generic Webhooks."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from typing import Any

from app.core.http import create_async_client
from app.core.threads import run_slow
from app.db import SqlClient
from app.repositories import sources as sources_repo
from app.services.ai_models import any_provider_available
from app.services.connectors.ics_feed import sync_ics_url_source
from app.services.connectors.seen_messages import Message, remember_ids, unread_messages
from app.services.intake import extract_candidates, ingest_candidates
from app.services.scheduler import parse_dt


async def _ingest_unread(
    database: SqlClient,
    user_id: str,
    source_doc: dict[str, Any],
    messages: list[Message],
    *,
    reference: str,
    max_items: int,
) -> list[dict[str, Any]]:
    """Extract tasks from the messages that no earlier sync has read."""
    provider = source_doc["provider"]
    label = source_doc.get("label") or provider.capitalize()
    unread = unread_messages(messages, source_doc)
    created: list[dict[str, Any]] = []
    if unread:
        if not any_provider_available():
            raise ValueError("Add an AI provider key in Settings to read messages from this source.")
        text = "\n".join(message.text for message in unread)
        candidates = await run_slow(
            extract_candidates,
            database,
            user_id,
            source=provider,
            source_label=label,
            text=text,
            max_items=max_items,
        )
        created = await asyncio.to_thread(
            ingest_candidates,
            database,
            user_id,
            source=provider,
            source_ref_id=f"{provider}:{reference}:{unread[0].id}",
            source_label=label,
            raw_excerpt=text[:500],
            candidates=candidates,
            force_auto_apply=bool(source_doc.get("auto_apply")),
        )
    await asyncio.to_thread(
        sources_repo.save_seen_ids, database, user_id, source_doc["id"], remember_ids(messages, source_doc)
    )
    return created


async def sync_notion_source(database: SqlClient, user_id: str, source_doc: dict[str, Any]) -> list[dict[str, Any]]:
    config = source_doc.get("config") or {}
    token = str(config.get("token") or "").strip()
    database_id = str(config.get("database_id") or "").strip()
    if not token:
        raise ValueError("Notion integration token is required.")

    headers = {
        "Authorization": f"Bearer {token}",
        "Notion-Version": "2022-06-28",
        "Content-Type": "application/json",
    }
    async with create_async_client(timeout=20) as client:
        if database_id:
            res = await client.post(
                f"https://api.notion.com/v1/databases/{database_id}/query",
                headers=headers,
                json={"page_size": 15},
            )
        else:
            res = await client.post(
                "https://api.notion.com/v1/search",
                headers=headers,
                json={"filter": {"value": "page", "property": "object"}, "page_size": 15},
            )
        res.raise_for_status()
        pages = res.json().get("results", [])

    messages = []
    for page in pages:
        props = page.get("properties") or {}
        title = ""
        for prop in props.values():
            if prop.get("type") == "title":
                title = "".join(t.get("plain_text", "") for t in prop.get("title", []))
                break
        if title:
            line = f"- Notion page: {title} (id: {page.get('id')})"
            messages.append(Message(str(page.get("id")), parse_dt(page.get("created_time")), line))
    return await _ingest_unread(database, user_id, source_doc, messages, reference=source_doc["id"], max_items=8)


async def sync_slack_source(database: SqlClient, user_id: str, source_doc: dict[str, Any]) -> list[dict[str, Any]]:
    config = source_doc.get("config") or {}
    token = str(config.get("token") or "").strip()
    channel_id = str(config.get("channel_id") or "").strip()
    if not token or not channel_id:
        raise ValueError("Slack bot token and channel_id are required.")

    async with create_async_client(timeout=20) as client:
        res = await client.get(
            "https://slack.com/api/conversations.history",
            headers={"Authorization": f"Bearer {token}"},
            params={"channel": channel_id, "limit": 15},
        )
        res.raise_for_status()
        payload = res.json()
        if not payload.get("ok"):
            raise ValueError(f"Slack error: {payload.get('error', 'unknown')}")

    messages = [
        Message(str(m["ts"]), datetime.fromtimestamp(float(m["ts"]), timezone.utc), m["text"])
        for m in payload.get("messages", [])
        if m.get("text", "").strip()
    ]
    return await _ingest_unread(database, user_id, source_doc, messages, reference=channel_id, max_items=6)


async def sync_discord_source(database: SqlClient, user_id: str, source_doc: dict[str, Any]) -> list[dict[str, Any]]:
    config = source_doc.get("config") or {}
    token = str(config.get("token") or "").strip()
    channel_id = str(config.get("channel_id") or "").strip()
    if not token or not channel_id:
        raise ValueError("Discord bot token and channel_id are required.")

    async with create_async_client(timeout=20) as client:
        res = await client.get(
            f"https://discord.com/api/v10/channels/{channel_id}/messages",
            headers={"Authorization": f"Bot {token}"},
            params={"limit": 15},
        )
        res.raise_for_status()

    messages = [
        Message(str(m["id"]), parse_dt(m.get("timestamp")), m["content"])
        for m in res.json()
        if m.get("content", "").strip()
    ]
    return await _ingest_unread(database, user_id, source_doc, messages, reference=channel_id, max_items=6)


async def sync_source(database: SqlClient, user_id: str, source_doc: dict[str, Any]) -> list[dict[str, Any]]:
    provider = source_doc.get("provider")
    try:
        if provider in ("ics_url", "outlook_ics"):
            items = await sync_ics_url_source(database, user_id, source_doc)
        elif provider == "notion":
            items = await sync_notion_source(database, user_id, source_doc)
        elif provider == "slack":
            items = await sync_slack_source(database, user_id, source_doc)
        elif provider == "discord":
            items = await sync_discord_source(database, user_id, source_doc)
        else:
            items = []
        await asyncio.to_thread(sources_repo.mark_sync_status, database, user_id, source_doc["id"], None)
        return items
    except Exception as exc:
        await asyncio.to_thread(sources_repo.mark_sync_status, database, user_id, source_doc["id"], str(exc)[:300])
        raise
