"""SSRF-guarded live ICS / Outlook / Canvas calendar URL connector."""

from __future__ import annotations

import asyncio
import ipaddress
import socket
from typing import Any
from urllib.parse import urlparse

import httpx

from app.core.http import create_async_client
from app.db import SqlClient
from app.repositories import timetable as timetable_repo
from app.services.http_requests import check_request, check_response_size
from app.services.intake import ingest_feed_events, parse_ics_events


def validate_public_url(url: str) -> str:
    parsed = urlparse((url or "").strip())
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise ValueError("Feed URL must be a valid http(s) URL.")
    host = parsed.hostname.lower()
    if host in ("localhost", "127.0.0.1", "::1") or host.endswith(".local"):
        raise ValueError("Private or localhost URLs are not allowed.")
    try:
        ip = ipaddress.ip_address(socket.gethostbyname(host))
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved:
            raise ValueError("Private network IP addresses are not allowed.")
    except socket.gaierror:
        pass
    return parsed.geturl()


async def _check_request(request: httpx.Request) -> None:
    await asyncio.to_thread(check_request, request)


async def _check_response(response: httpx.Response) -> None:
    check_response_size(response)


async def sync_ics_url_source(
    database: SqlClient,
    user_id: str,
    source_doc: dict[str, Any],
) -> list[dict[str, Any]]:
    config = source_doc.get("config") or {}
    feed_url = await asyncio.to_thread(validate_public_url, str(config.get("url") or ""))
    async with create_async_client(timeout=20) as client:
        # The feed may redirect to an address inside the server's own network.
        client.event_hooks = {"request": [_check_request], "response": [_check_response]}
        res = await client.get(feed_url)
        res.raise_for_status()
        raw_ics = res.text

    preferences = await asyncio.to_thread(timetable_repo.get_preferences, database, user_id)
    events = parse_ics_events(raw_ics, max_events=40, zone=preferences.zone)
    if not events:
        return []
    return await asyncio.to_thread(
        ingest_feed_events,
        database,
        user_id,
        source_id=source_doc["id"],
        source_label=source_doc.get("label") or "ICS Feed",
        events=events,
        auto_apply=bool(source_doc.get("auto_apply")),
    )
