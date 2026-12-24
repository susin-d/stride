"""Source scanners: extract schedulable items from Gmail, Google Chat, and Call transcripts."""

from __future__ import annotations

import asyncio
from typing import Any

import httpx

from app.core.http import create_async_client
from app.core.threads import run_slow
from app.db import SqlClient
from app.repositories import intake as intake_repo
from app.repositories.calls import CallRepository
from app.services.google_gmail import fetch_gmail_messages, get_gmail_message_body
from app.services.intake.extractor import extract_candidates
from app.services.intake.triage import ingest_candidates
from app.services.oauth import decrypt_google_token, integration_accounts_reference, refresh_google_token


async def scan_gmail_for_intake(
    database: SqlClient,
    user_id: str,
    *,
    account_id: str | None = None,
    max_messages: int = 8,
) -> list[dict[str, Any]]:
    coll = integration_accounts_reference(database, user_id, "gmail")
    if account_id:
        doc = await asyncio.to_thread(lambda: coll.document(account_id).get())
    else:
        docs = await asyncio.to_thread(lambda: list(coll.limit(1).stream()))
        doc = docs[0] if docs else None
    if not doc or not doc.exists:
        return []
    data = doc.to_dict() or {}
    enc_access = data.get("access_token")
    enc_refresh = data.get("refresh_token")
    if not enc_access:
        return []

    token = decrypt_google_token(enc_access)
    try:
        listing = await fetch_gmail_messages(token, max_results=max_messages, query="in:inbox newer_than:7d")
    except httpx.HTTPStatusError as exc:
        if exc.response.status_code == 401 and enc_refresh:
            token = await refresh_google_token(decrypt_google_token(enc_refresh))
            listing = await fetch_gmail_messages(token, max_results=max_messages, query="in:inbox newer_than:7d")
        else:
            return []

    staged: list[dict[str, Any]] = []
    for msg in listing.messages[:max_messages]:
        msg_id = msg.id
        if await asyncio.to_thread(intake_repo.find_by_source_ref, database, user_id, "gmail", msg_id):
            continue
        detail = await get_gmail_message_body(token, msg_id)
        body_text = detail.bodyText or msg.snippet or ""
        combined = f"From: {detail.from_}\nSubject: {detail.subject}\nDate: {detail.date}\n\n{body_text}"
        candidates = await run_slow(
            extract_candidates,
            database,
            user_id,
            source="gmail",
            source_label=detail.from_ or "Gmail",
            text=combined,
            max_items=3,
        )
        created = await asyncio.to_thread(
            ingest_candidates,
            database,
            user_id,
            source="gmail",
            source_ref_id=msg_id,
            source_label=f"Gmail: {detail.subject[:60]}",
            raw_excerpt=combined[:500],
            candidates=candidates,
        )
        staged.extend(created)
    return staged


async def scan_google_chat_for_intake(
    database: SqlClient,
    user_id: str,
    *,
    max_spaces: int = 5,
) -> list[dict[str, Any]]:
    coll = integration_accounts_reference(database, user_id, "google_chat")
    docs = await asyncio.to_thread(lambda: list(coll.limit(1).stream()))
    if not docs:
        return []
    account = docs[0].to_dict() or {}
    enc_refresh = account.get("refresh_token")
    token = await refresh_google_token(decrypt_google_token(enc_refresh)) if enc_refresh else account.get("access_token")
    if not token:
        return []

    staged: list[dict[str, Any]] = []
    async with create_async_client(timeout=15) as client:
        spaces_res = await client.get(
            "https://chat.googleapis.com/v1/spaces",
            headers={"Authorization": f"Bearer {token}"},
            params={"pageSize": max_spaces},
        )
        if not spaces_res.is_success:
            return []
        spaces = spaces_res.json().get("spaces", [])[:max_spaces]
        for sp in spaces:
            space_name = sp.get("name")
            if not space_name:
                continue
            msgs_res = await client.get(
                f"https://chat.googleapis.com/v1/{space_name}/messages",
                headers={"Authorization": f"Bearer {token}"},
                params={"pageSize": 10},
            )
            if not msgs_res.is_success:
                continue
            for m in msgs_res.json().get("messages", []):
                msg_id = m.get("name") or ""
                text = (m.get("text") or "").strip()
                if len(text) < 8:
                    continue
                if await asyncio.to_thread(intake_repo.find_by_source_ref, database, user_id, "google_chat", msg_id):
                    continue
                label = sp.get("displayName") or "Google Chat"
                candidates = await run_slow(
                    extract_candidates,
                    database,
                    user_id,
                    source="google_chat",
                    source_label=label,
                    text=text,
                    max_items=2,
                )
                created = await asyncio.to_thread(
                    ingest_candidates,
                    database,
                    user_id,
                    source="google_chat",
                    source_ref_id=msg_id,
                    source_label=f"Chat: {label}",
                    raw_excerpt=text[:500],
                    candidates=candidates,
                )
                staged.extend(created)
    return staged


def extract_call_for_intake(database: SqlClient, user_id: str, call_id: str) -> list[dict[str, Any]]:
    call = CallRepository(database).get(call_id)
    if not call:
        return []
    messages = call.get("messages") or []
    transcript = "\n".join(
        f"{m.get('sender', 'Speaker')}: {m.get('text', '')}"
        for m in messages
        if isinstance(m, dict) and m.get("text")
    ).strip()
    if not transcript:
        return []
    candidates = extract_candidates(
        database,
        user_id,
        source="call",
        source_label=f"Call {call_id[:8]}",
        text=transcript,
        max_items=5,
    )
    return ingest_candidates(
        database,
        user_id,
        source="call",
        source_ref_id=f"call:{call_id}",
        source_label="Call Transcript",
        raw_excerpt=transcript[:500],
        candidates=candidates,
    )
