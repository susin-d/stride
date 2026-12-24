"""Per-user token & webhook adapters for Notion, Slack, Discord, and generic Webhooks."""

from __future__ import annotations

import asyncio
from typing import Any

from app.core.http import create_async_client
from app.core.threads import run_slow
from app.db import SqlClient
from app.repositories import sources as sources_repo
from app.services.connectors.ics_feed import sync_ics_url_source
from app.services.intake import extract_candidates, ingest_candidates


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

    lines: list[str] = []
    for page in pages:
        props = page.get("properties") or {}
        title = ""
        for prop in props.values():
            if prop.get("type") == "title":
                title = "".join(t.get("plain_text", "") for t in prop.get("title", []))
                break
        if title:
            lines.append(f"- Notion page: {title} (id: {page.get('id')})")
    if not lines:
        return []

    text = "\n".join(lines)
    candidates = await run_slow(
        extract_candidates,
        database,
        user_id,
        source="notion",
        source_label=source_doc.get("label") or "Notion",
        text=text,
        max_items=8,
    )
    return await asyncio.to_thread(
        ingest_candidates,
        database,
        user_id,
        source="notion",
        source_ref_id=f"notion:{source_doc['id']}:{hash(text)}",
        source_label=source_doc.get("label") or "Notion",
        raw_excerpt=text[:500],
        candidates=candidates,
        force_auto_apply=bool(source_doc.get("auto_apply")),
    )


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
        messages = payload.get("messages", [])

    text = "\n".join(m.get("text", "") for m in messages if m.get("text")).strip()
    if not text:
        return []
    candidates = await run_slow(
        extract_candidates,
        database,
        user_id,
        source="slack",
        source_label=source_doc.get("label") or "Slack",
        text=text,
        max_items=6,
    )
    return await asyncio.to_thread(
        ingest_candidates,
        database,
        user_id,
        source="slack",
        source_ref_id=f"slack:{channel_id}:{hash(text)}",
        source_label=source_doc.get("label") or "Slack",
        raw_excerpt=text[:500],
        candidates=candidates,
        force_auto_apply=bool(source_doc.get("auto_apply")),
    )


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
        messages = res.json()

    text = "\n".join(m.get("content", "") for m in messages if m.get("content")).strip()
    if not text:
        return []
    candidates = await run_slow(
        extract_candidates,
        database,
        user_id,
        source="discord",
        source_label=source_doc.get("label") or "Discord",
        text=text,
        max_items=6,
    )
    return await asyncio.to_thread(
        ingest_candidates,
        database,
        user_id,
        source="discord",
        source_ref_id=f"discord:{channel_id}:{hash(text)}",
        source_label=source_doc.get("label") or "Discord",
        raw_excerpt=text[:500],
        candidates=candidates,
        force_auto_apply=bool(source_doc.get("auto_apply")),
    )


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
