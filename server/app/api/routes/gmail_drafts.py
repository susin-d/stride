"""Gmail drafts, forwarding, and attachment download routes."""

from __future__ import annotations

from fastapi import APIRouter, Query, Response

from app.api.routes.gmail import _call_gmail_with_refresh
from app.core.dependencies import CurrentUserId, DbClient
from app.schemas.gmail import GmailDraftRequest, GmailForwardRequest
from app.services.google_gmail import get_gmail_message_body, send_gmail_message
from app.services.google_gmail_compose import (
    build_raw_email,
    create_gmail_draft,
    delete_gmail_draft,
    get_gmail_attachment,
    list_gmail_drafts,
    send_gmail_draft,
    update_gmail_draft,
)

router = APIRouter(prefix="/integrations/gmail")


@router.get("/messages/{message_id}/attachments/{attachment_id}")
async def download_attachment(
    message_id: str,
    attachment_id: str,
    database: DbClient,
    user_id: CurrentUserId,
    account_id: str | None = Query(default=None),
):
    return await _call_gmail_with_refresh(
        lambda token: get_gmail_attachment(token, message_id, attachment_id),
        database,
        user_id,
        account_id,
    )


@router.post("/messages/{message_id}/forward")
async def forward_message(
    message_id: str,
    payload: GmailForwardRequest,
    database: DbClient,
    user_id: CurrentUserId,
    account_id: str | None = Query(default=None),
):
    """Forward an existing Gmail message with an optional note."""

    async def _forward(token: str):
        original = await get_gmail_message_body(token, message_id)
        subject = original.get("subject", "(No Subject)")
        if not subject.lower().startswith("fwd:"):
            subject = f"Fwd: {subject}"
        header_block = (
            f"---------- Forwarded message ---------\n"
            f"From: {original.get('from', '')}\n"
            f"Date: {original.get('date', '')}\n"
            f"Subject: {original.get('subject', '')}\n"
            f"To: {original.get('to', '')}\n\n"
        )
        plain_body = f"{payload.note}\n\n{header_block}{original.get('bodyText', '')}".strip()
        html_body = None
        if payload.note_html or original.get("bodyHtml"):
            prefix = payload.note_html or f"<p>{payload.note}</p>" if payload.note else ""
            orig_html = original.get("bodyHtml") or f"<pre>{original.get('bodyText', '')}</pre>"
            html_body = f"{prefix}<hr/><p><strong>Forwarded message</strong></p>{orig_html}"
        return await send_gmail_message(
            token,
            to=payload.to,
            subject=subject,
            body=plain_body,
            body_html=html_body,
            cc=payload.cc,
            bcc=payload.bcc,
        )

    return await _call_gmail_with_refresh(_forward, database, user_id, account_id)


@router.get("/drafts")
async def list_drafts(
    database: DbClient,
    user_id: CurrentUserId,
    max_results: int = Query(default=25, ge=1, le=100),
    account_id: str | None = Query(default=None),
):
    drafts = await _call_gmail_with_refresh(
        lambda token: list_gmail_drafts(token, max_results=max_results),
        database,
        user_id,
        account_id,
    )
    return {"drafts": drafts}


@router.post("/drafts", status_code=201)
async def create_draft(
    payload: GmailDraftRequest,
    database: DbClient,
    user_id: CurrentUserId,
    account_id: str | None = Query(default=None),
):
    raw = build_raw_email(
        to=payload.to,
        subject=payload.subject,
        body=payload.body,
        body_html=payload.body_html,
        cc=payload.cc,
        bcc=payload.bcc,
        attachments=[a.model_dump() for a in payload.attachments],
        reply_to_message_id=payload.reply_to_message_id,
    )
    return await _call_gmail_with_refresh(
        lambda token: create_gmail_draft(token, raw=raw, thread_id=payload.thread_id),
        database,
        user_id,
        account_id,
    )


@router.put("/drafts/{draft_id}")
async def update_draft(
    draft_id: str,
    payload: GmailDraftRequest,
    database: DbClient,
    user_id: CurrentUserId,
    account_id: str | None = Query(default=None),
):
    raw = build_raw_email(
        to=payload.to,
        subject=payload.subject,
        body=payload.body,
        body_html=payload.body_html,
        cc=payload.cc,
        bcc=payload.bcc,
        attachments=[a.model_dump() for a in payload.attachments],
        reply_to_message_id=payload.reply_to_message_id,
    )
    return await _call_gmail_with_refresh(
        lambda token: update_gmail_draft(token, draft_id, raw=raw, thread_id=payload.thread_id),
        database,
        user_id,
        account_id,
    )


@router.delete("/drafts/{draft_id}", status_code=204)
async def remove_draft(
    draft_id: str,
    database: DbClient,
    user_id: CurrentUserId,
    account_id: str | None = Query(default=None),
):
    await _call_gmail_with_refresh(
        lambda token: delete_gmail_draft(token, draft_id),
        database,
        user_id,
        account_id,
    )
    return Response(status_code=204)


@router.post("/drafts/{draft_id}/send")
async def send_draft(
    draft_id: str,
    database: DbClient,
    user_id: CurrentUserId,
    account_id: str | None = Query(default=None),
):
    return await _call_gmail_with_refresh(
        lambda token: send_gmail_draft(token, draft_id),
        database,
        user_id,
        account_id,
    )
