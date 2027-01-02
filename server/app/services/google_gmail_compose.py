"""Gmail rich-text MIME builder, attachments, forwarding, and drafts helpers."""

from __future__ import annotations

import base64
from email.mime.base import MIMEBase
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email import encoders
from typing import Any

from app.core.http import create_async_client

_GMAIL_API_BASE = "https://gmail.googleapis.com/gmail/v1/users/me"


def _auth_headers(access_token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {access_token}"}


def extract_attachments(payload: dict[str, Any]) -> list[dict[str, Any]]:
    """Collect attachment metadata recursively from a Gmail message payload."""
    found: list[dict[str, Any]] = []

    def _walk(part: dict[str, Any]) -> None:
        filename = part.get("filename") or ""
        att_id = part.get("body", {}).get("attachmentId")
        if filename and att_id:
            found.append(
                {
                    "attachmentId": att_id,
                    "filename": filename,
                    "mimeType": part.get("mimeType") or "application/octet-stream",
                    "size": int(part.get("body", {}).get("size") or 0),
                }
            )
        for sub in part.get("parts", []):
            _walk(sub)

    _walk(payload)
    return found


def build_raw_email(
    *,
    to: str,
    subject: str,
    body: str = "",
    body_html: str | None = None,
    cc: str | None = None,
    bcc: str | None = None,
    attachments: list[dict[str, Any]] | None = None,
    reply_to_message_id: str | None = None,
) -> str:
    """Build a base64url-encoded RFC 2822 message supporting plain, HTML, and attachments."""
    has_attachments = bool(attachments)
    root = MIMEMultipart("mixed") if has_attachments else MIMEMultipart("alternative")
    if to:
        root["To"] = to
    if cc:
        root["Cc"] = cc
    if bcc:
        root["Bcc"] = bcc
    if subject:
        root["Subject"] = subject
    if reply_to_message_id:
        root["In-Reply-To"] = reply_to_message_id
        root["References"] = reply_to_message_id

    if has_attachments:
        alt = MIMEMultipart("alternative")
        alt.attach(MIMEText(body or "", "plain", "utf-8"))
        if body_html:
            alt.attach(MIMEText(body_html, "html", "utf-8"))
        root.attach(alt)
        for att in attachments or []:
            mime_type = att.get("mime_type") or "application/octet-stream"
            maintype, _, subtype = mime_type.partition("/")
            part = MIMEBase(maintype or "application", subtype or "octet-stream")
            raw_bytes = base64.b64decode(att["data_base64"])
            part.set_payload(raw_bytes)
            encoders.encode_base64(part)
            part.add_header("Content-Disposition", "attachment", filename=att["filename"])
            root.attach(part)
    else:
        root.attach(MIMEText(body or "", "plain", "utf-8"))
        if body_html:
            root.attach(MIMEText(body_html, "html", "utf-8"))

    return base64.urlsafe_b64encode(root.as_bytes()).decode("utf-8")


async def get_gmail_attachment(
    access_token: str, message_id: str, attachment_id: str
) -> dict[str, Any]:
    """Download an attachment's base64url data from Gmail."""
    async with create_async_client(timeout=30) as client:
        resp = await client.get(
            f"{_GMAIL_API_BASE}/messages/{message_id}/attachments/{attachment_id}",
            headers=_auth_headers(access_token),
        )
        resp.raise_for_status()
        data = resp.json()
    return {"data": data.get("data", ""), "size": int(data.get("size") or 0)}


async def list_gmail_drafts(access_token: str, max_results: int = 25) -> list[dict[str, Any]]:
    """List drafts with summary metadata."""
    headers = _auth_headers(access_token)
    async with create_async_client(timeout=30) as client:
        resp = await client.get(
            f"{_GMAIL_API_BASE}/drafts",
            headers=headers,
            params={"maxResults": min(max_results, 100)},
        )
        resp.raise_for_status()
        stubs = resp.json().get("drafts", [])
        drafts: list[dict[str, Any]] = []
        for stub in stubs:
            detail_resp = await client.get(
                f"{_GMAIL_API_BASE}/drafts/{stub['id']}",
                headers=headers,
                params={"format": "full"},
            )
            detail_resp.raise_for_status()
            item = detail_resp.json()
            msg = item.get("message", {})
            hdrs = {
                h["name"].lower(): h["value"]
                for h in msg.get("payload", {}).get("headers", [])
            }
            drafts.append(
                {
                    "id": item["id"],
                    "messageId": msg.get("id", ""),
                    "threadId": msg.get("threadId"),
                    "to": hdrs.get("to", ""),
                    "cc": hdrs.get("cc", ""),
                    "subject": hdrs.get("subject", "(No Subject)"),
                    "snippet": msg.get("snippet", ""),
                }
            )
    return drafts


async def create_gmail_draft(
    access_token: str, *, raw: str, thread_id: str | None = None
) -> dict[str, Any]:
    message: dict[str, Any] = {"raw": raw}
    if thread_id:
        message["threadId"] = thread_id
    async with create_async_client(timeout=30) as client:
        resp = await client.post(
            f"{_GMAIL_API_BASE}/drafts",
            headers=_auth_headers(access_token),
            json={"message": message},
        )
        resp.raise_for_status()
        return resp.json()


async def update_gmail_draft(
    access_token: str, draft_id: str, *, raw: str, thread_id: str | None = None
) -> dict[str, Any]:
    message: dict[str, Any] = {"raw": raw}
    if thread_id:
        message["threadId"] = thread_id
    async with create_async_client(timeout=30) as client:
        resp = await client.put(
            f"{_GMAIL_API_BASE}/drafts/{draft_id}",
            headers=_auth_headers(access_token),
            json={"message": message},
        )
        resp.raise_for_status()
        return resp.json()


async def delete_gmail_draft(access_token: str, draft_id: str) -> None:
    async with create_async_client(timeout=20) as client:
        resp = await client.delete(
            f"{_GMAIL_API_BASE}/drafts/{draft_id}",
            headers=_auth_headers(access_token),
        )
        if resp.status_code != 404:
            resp.raise_for_status()


async def send_gmail_draft(access_token: str, draft_id: str) -> dict[str, Any]:
    async with create_async_client(timeout=30) as client:
        resp = await client.post(
            f"{_GMAIL_API_BASE}/drafts/send",
            headers=_auth_headers(access_token),
            json={"id": draft_id},
        )
        resp.raise_for_status()
        return resp.json()
