"""Google Gmail API service helpers: scopes, state serializer, and API calls."""

import asyncio
import base64
import logging
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Any

from app.core.http import create_async_client
from app.services.google_gmail_compose import build_raw_email, extract_attachments
from app.services.oauth import google_oauth_state_serializer

logger = logging.getLogger(__name__)

_GMAIL_FETCH_CONCURRENCY = 12

GOOGLE_GMAIL_SCOPES = (
    "openid email profile "
    "https://www.googleapis.com/auth/gmail.modify"
)

_GMAIL_API_BASE = "https://gmail.googleapis.com/gmail/v1/users/me"


def google_gmail_state_serializer():
    return google_oauth_state_serializer("stride-google-gmail-oauth-state")


def _auth_headers(access_token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {access_token}"}


def _decode_body_part(part: dict[str, Any]) -> str:
    """Recursively decode the best text/* body part from a Gmail payload."""
    mime = part.get("mimeType", "")
    if mime == "text/html":
        raw = part.get("body", {}).get("data", "")
        if raw:
            return base64.urlsafe_b64decode(raw + "==").decode("utf-8", errors="replace")
    if mime == "text/plain":
        raw = part.get("body", {}).get("data", "")
        if raw:
            return base64.urlsafe_b64decode(raw + "==").decode("utf-8", errors="replace")
    for sub in part.get("parts", []):
        result = _decode_body_part(sub)
        if result:
            return result
    return ""


def _extract_body(payload: dict[str, Any]) -> tuple[str, str]:
    """Return (html_body, text_body) from a Gmail message payload."""
    html = ""
    text = ""
    mime = payload.get("mimeType", "")
    if mime == "text/html":
        raw = payload.get("body", {}).get("data", "")
        html = base64.urlsafe_b64decode(raw + "==").decode("utf-8", errors="replace") if raw else ""
    elif mime == "text/plain":
        raw = payload.get("body", {}).get("data", "")
        text = base64.urlsafe_b64decode(raw + "==").decode("utf-8", errors="replace") if raw else ""
    else:
        for part in payload.get("parts", []):
            if part.get("mimeType") == "text/html" and not html:
                raw = part.get("body", {}).get("data", "")
                html = base64.urlsafe_b64decode(raw + "==").decode("utf-8", errors="replace") if raw else ""
            elif part.get("mimeType") == "text/plain" and not text:
                raw = part.get("body", {}).get("data", "")
                text = base64.urlsafe_b64decode(raw + "==").decode("utf-8", errors="replace") if raw else ""
            elif part.get("parts"):
                # Nested multipart
                h, t = _extract_body(part)
                if h and not html:
                    html = h
                if t and not text:
                    text = t
    return html, text


def parse_gmail_message_summary(msg: dict[str, Any]) -> dict[str, Any]:
    """Extract summary fields from a Gmail API message resource (metadata format)."""
    headers = {
        h["name"].lower(): h["value"]
        for h in msg.get("payload", {}).get("headers", [])
    }
    return {
        "id": msg["id"],
        "threadId": msg.get("threadId"),
        "snippet": msg.get("snippet", ""),
        "labelIds": msg.get("labelIds", []),
        "from": headers.get("from", ""),
        "to": headers.get("to", ""),
        "subject": headers.get("subject", "(No Subject)"),
        "date": headers.get("date", ""),
        "internalDate": msg.get("internalDate"),
        "isUnread": "UNREAD" in msg.get("labelIds", []),
        "isStarred": "STARRED" in msg.get("labelIds", []),
    }


def parse_gmail_message_detail(msg: dict[str, Any]) -> dict[str, Any]:
    """Extract full message including decoded body and attachments from Gmail API full format."""
    summary = parse_gmail_message_summary(msg)
    payload = msg.get("payload", {})
    html_body, text_body = _extract_body(payload)
    return {
        **summary,
        "bodyHtml": html_body,
        "bodyText": text_body,
        "attachments": extract_attachments(payload),
    }


async def fetch_gmail_messages(
    access_token: str,
    *,
    max_results: int = 50,
    page_token: str | None = None,
    label_ids: list[str] | None = None,
    query: str | None = None,
) -> dict[str, Any]:
    """Fetch paginated message summaries from Gmail API."""
    params: dict[str, Any] = {
        "maxResults": min(max_results, 100),
        "format": "metadata",
    }
    metadata_headers = ["From", "To", "Subject", "Date"]
    for h in metadata_headers:
        params.setdefault("metadataHeaders", [])
        if isinstance(params["metadataHeaders"], list):
            params["metadataHeaders"].append(h)

    if page_token:
        params["pageToken"] = page_token
    if label_ids:
        params["labelIds"] = label_ids
    if query:
        params["q"] = query

    headers = _auth_headers(access_token)

    async with create_async_client(timeout=30) as client:
        list_resp = await client.get(
            f"{_GMAIL_API_BASE}/messages",
            headers=headers,
            params={"maxResults": min(max_results, 100), **({"pageToken": page_token} if page_token else {}), **({"q": query} if query else {})},
        )
        list_resp.raise_for_status()
        list_data = list_resp.json()

        stubs = list_data.get("messages", [])
        if stubs:
            sem = asyncio.Semaphore(_GMAIL_FETCH_CONCURRENCY)

            async def _fetch_summary(msg_id: str) -> dict[str, Any]:
                async with sem:
                    detail_resp = await client.get(
                        f"{_GMAIL_API_BASE}/messages/{msg_id}",
                        headers=headers,
                        params={
                            "format": "metadata",
                            "metadataHeaders": ["From", "To", "Subject", "Date"],
                        },
                    )
                    detail_resp.raise_for_status()
                    return parse_gmail_message_summary(detail_resp.json())

            messages = list(await asyncio.gather(*(_fetch_summary(stub["id"]) for stub in stubs)))
        else:
            messages = []

    return {
        "messages": messages,
        "nextPageToken": list_data.get("nextPageToken"),
        "resultSizeEstimate": list_data.get("resultSizeEstimate", 0),
    }


async def get_gmail_message_body(access_token: str, message_id: str) -> dict[str, Any]:
    """Fetch the full message body for a single Gmail message."""
    async with create_async_client(timeout=30) as client:
        resp = await client.get(
            f"{_GMAIL_API_BASE}/messages/{message_id}",
            headers=_auth_headers(access_token),
            params={"format": "full"},
        )
        resp.raise_for_status()
        return parse_gmail_message_detail(resp.json())


async def send_gmail_message(
    access_token: str,
    to: str,
    subject: str,
    body: str,
    *,
    body_html: str | None = None,
    cc: str | None = None,
    bcc: str | None = None,
    attachments: list[dict[str, Any]] | None = None,
    reply_to_message_id: str | None = None,
    thread_id: str | None = None,
) -> dict[str, Any]:
    """Send an email (or reply) via Gmail API with optional HTML body and attachments."""
    raw = build_raw_email(
        to=to,
        subject=subject,
        body=body,
        body_html=body_html,
        cc=cc,
        bcc=bcc,
        attachments=attachments,
        reply_to_message_id=reply_to_message_id,
    )
    payload: dict[str, Any] = {"raw": raw}
    if thread_id:
        payload["threadId"] = thread_id

    async with create_async_client(timeout=30) as client:
        resp = await client.post(
            f"{_GMAIL_API_BASE}/messages/send",
            headers=_auth_headers(access_token),
            json=payload,
        )
        resp.raise_for_status()
        return resp.json()


async def modify_gmail_message(
    access_token: str,
    message_id: str,
    add_label_ids: list[str] | None = None,
    remove_label_ids: list[str] | None = None,
) -> dict[str, Any]:
    """Modify labels on a Gmail message (archive = remove INBOX, etc.)."""
    payload: dict[str, Any] = {
        "addLabelIds": add_label_ids or [],
        "removeLabelIds": remove_label_ids or [],
    }
    async with create_async_client(timeout=20) as client:
        resp = await client.post(
            f"{_GMAIL_API_BASE}/messages/{message_id}/modify",
            headers=_auth_headers(access_token),
            json=payload,
        )
        resp.raise_for_status()
        return parse_gmail_message_summary(resp.json())


async def trash_gmail_message(access_token: str, message_id: str) -> dict[str, Any]:
    """Move a Gmail message to Trash."""
    return await _change_gmail_trash(access_token, message_id, "trash")


async def untrash_gmail_message(access_token: str, message_id: str) -> dict[str, Any]:
    """Restore a Gmail message from Trash."""
    return await _change_gmail_trash(access_token, message_id, "untrash")


async def _change_gmail_trash(access_token: str, message_id: str, action: str) -> dict[str, Any]:
    async with create_async_client(timeout=20) as client:
        resp = await client.post(
            f"{_GMAIL_API_BASE}/messages/{message_id}/{action}",
            headers=_auth_headers(access_token),
        )
        resp.raise_for_status()
        return parse_gmail_message_summary(resp.json())


async def fetch_gmail_labels(access_token: str) -> list[dict[str, Any]]:
    """List all labels for the authenticated user's mailbox."""
    async with create_async_client(timeout=20) as client:
        resp = await client.get(
            f"{_GMAIL_API_BASE}/labels",
            headers=_auth_headers(access_token),
        )
        resp.raise_for_status()
        data = resp.json()
    return [
        {"id": lbl["id"], "name": lbl["name"], "type": lbl.get("type", "user")}
        for lbl in data.get("labels", [])
    ]
