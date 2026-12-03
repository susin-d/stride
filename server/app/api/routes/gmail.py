"""Gmail OAuth integration routes: authorize, callback, inbox, send, modify, trash, labels, schedule actions."""

import asyncio
import logging
from datetime import date
from typing import Any

import httpx
from fastapi import APIRouter, Depends, Query
from app.db import SERVER_TIMESTAMP, SqlClient, get_firestore

from app.core.auth import get_current_user
from app.core.cache import cache_invalidate_prefix
from app.core.config import settings
from app.core.dependencies import CurrentUserId, DbClient
from app.core.errors import bad_request, not_found, service_unavailable, unauthorized
from app.core.sync import broadcast_data_change
from app.repositories import todos as todos_repo
from app.repositories.eve_schedules import EveScheduleRepository
from app.schemas.eve_schedule import EveScheduleCreate
from app.schemas.gmail import (
    GmailLabelItem,
    GmailMessageDetail,
    GmailMessageSummary,
    GmailMessagesResponse,
    GmailModifyRequest,
    GmailSendRequest,
    ScheduleEveFromGmailRequest,
    ScheduleTodoFromGmailRequest,
)
from app.schemas.todo import TodoCreate
from app.services.google_gmail import (
    GOOGLE_GMAIL_SCOPES,
    fetch_gmail_labels,
    fetch_gmail_messages,
    get_gmail_message_body,
    google_gmail_state_serializer,
    modify_gmail_message,
    send_gmail_message,
    trash_gmail_message,
    untrash_gmail_message,
)
from app.services.oauth import (
    decrypt_google_token,
    encrypt_google_token,
    exchange_google_code,
    format_oauth_error,
    google_profile,
    integration_account_id,
    integration_accounts_reference,
    oauth_callback_html,
    refresh_google_token,
)
from app.services.oauth.google import build_google_authorize_url

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/integrations/gmail")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _accounts_collection(database: SqlClient, user_id: str):
    return integration_accounts_reference(database, user_id, "gmail")


async def _get_valid_access_token(database: SqlClient, user_id: str, account_id: str | None) -> tuple[str, Any]:
    """
    Resolve and return a valid access token for the given (or first) Gmail account.
    Auto-refreshes if the stored token is stale.  Returns (access_token, doc_ref).
    Raises HTTPException if no account is connected or token cannot be refreshed.
    """
    coll = _accounts_collection(database, user_id)

    if account_id:
        doc = await asyncio.to_thread(lambda: coll.document(account_id).get())
    else:
        docs = await asyncio.to_thread(lambda: list(coll.limit(1).stream()))
        doc = docs[0] if docs else None

    if not doc or not doc.exists:
        raise bad_request("No connected Gmail account found. Please connect Gmail first.")

    data = doc.to_dict() or {}
    enc_access = data.get("access_token")
    enc_refresh = data.get("refresh_token")

    if not enc_access:
        raise bad_request("Gmail account is missing access credentials. Please reconnect.")

    access_token = decrypt_google_token(enc_access)
    return access_token, enc_refresh, doc


async def _call_gmail_with_refresh(gmail_coro_factory, database: SqlClient, user_id: str, account_id: str | None):
    """
    Call a Gmail API coroutine; on 401 attempt refresh, retry once.
    Returns the API result.
    """
    access_token, enc_refresh, doc = await _get_valid_access_token(database, user_id, account_id)

    try:
        return await gmail_coro_factory(access_token)
    except httpx.HTTPStatusError as exc:
        if exc.response.status_code != 401 or not enc_refresh:
            raise
        try:
            refresh_token = decrypt_google_token(enc_refresh)
            new_access = await refresh_google_token(refresh_token)
            await asyncio.to_thread(
                doc.reference.update,
                {"access_token": encrypt_google_token(new_access), "updated_at": SERVER_TIMESTAMP},
            )
            return await gmail_coro_factory(new_access)
        except Exception as refresh_err:
            logger.warning("Gmail token refresh failed for user %s: %s", user_id, refresh_err)
            raise unauthorized("Gmail session expired. Please reconnect your Gmail account.") from None


# ---------------------------------------------------------------------------
# OAuth: authorize + callback
# ---------------------------------------------------------------------------


@router.get("/authorize")
def authorize_gmail(user: dict = Depends(get_current_user)):
    try:
        state = google_gmail_state_serializer().dumps({"uid": user["uid"]})
    except RuntimeError as error:
        raise service_unavailable(str(error)) from None
    url = build_google_authorize_url(
        settings.google_gmail_oauth_callback_url,
        GOOGLE_GMAIL_SCOPES,
        state,
    )
    return {"url": url}


@router.get("/callback")
async def gmail_callback(
    code: str = Query(None),
    state: str = Query(None),
    error: str = Query(None),
    database: SqlClient = Depends(get_firestore),
):
    if error or not code or not state:
        reason = error or "Authorization code or state was missing."
        return oauth_callback_html(settings.frontend_url, "gmail", reason)

    try:
        token_payload = google_gmail_state_serializer().loads(state, max_age=600)
    except Exception:
        return oauth_callback_html(settings.frontend_url, "gmail", "State token is invalid or expired.")

    user_uid = token_payload.get("uid")
    if not user_uid:
        return oauth_callback_html(settings.frontend_url, "gmail", "User state token was invalid.")

    try:
        token_data = await exchange_google_code(code, redirect_uri=settings.google_gmail_oauth_callback_url)
        access_token = token_data["access_token"]
        refresh_token = token_data.get("refresh_token")
        profile = await google_profile(access_token)
        account_email = profile.get("email") or ""
        doc_id = integration_account_id(account_email or user_uid)

        update_payload: dict[str, Any] = {
            "email": account_email,
            "name": profile.get("name") or "",
            "avatar_url": profile.get("picture"),
            "access_token": encrypt_google_token(access_token),
            "updated_at": SERVER_TIMESTAMP,
        }
        if refresh_token:
            update_payload["refresh_token"] = encrypt_google_token(refresh_token)

        await asyncio.to_thread(
            _accounts_collection(database, user_uid).document(doc_id).set,
            update_payload,
            True,  # merge=True
        )
        return oauth_callback_html(settings.frontend_url, "gmail")
    except Exception as exc:
        logger.warning("Gmail callback failed for user %s: %s", user_uid, exc)
        return oauth_callback_html(settings.frontend_url, "gmail", format_oauth_error(exc, "Gmail"))


# ---------------------------------------------------------------------------
# Account management
# ---------------------------------------------------------------------------


@router.get("/accounts")
async def get_gmail_accounts(
    database: SqlClient = Depends(get_firestore),
    user: dict = Depends(get_current_user),
):
    docs = await asyncio.to_thread(
        lambda: list(_accounts_collection(database, user["uid"]).stream())
    )
    accounts = []
    for doc in docs:
        data = doc.to_dict() or {}
        accounts.append({
            "id": doc.id,
            "email": data.get("email"),
            "name": data.get("name"),
            "avatar_url": data.get("avatar_url"),
        })
    return {"accounts": accounts}


@router.post("/disconnect")
async def disconnect_gmail(
    account_id: str | None = Query(None),
    database: SqlClient = Depends(get_firestore),
    user: dict = Depends(get_current_user),
):
    coll = _accounts_collection(database, user["uid"])
    if account_id:
        await asyncio.to_thread(coll.document(account_id).delete)
    else:
        docs = await asyncio.to_thread(lambda: list(coll.stream()))
        for doc in docs:
            await asyncio.to_thread(doc.reference.delete)
    return {"status": "disconnected"}


# ---------------------------------------------------------------------------
# Gmail inbox: messages
# ---------------------------------------------------------------------------


@router.get("/messages", response_model=GmailMessagesResponse)
async def list_gmail_messages(
    account_id: str | None = Query(None),
    max_results: int = Query(50, ge=1, le=100),
    page_token: str | None = Query(None),
    q: str | None = Query(None, description="Gmail search query string"),
    label_ids: list[str] = Query(default=[]),
    database: SqlClient = Depends(get_firestore),
    user: dict = Depends(get_current_user),
):
    """Fetch a paginated list of Gmail inbox messages."""
    return await _call_gmail_with_refresh(
        lambda token: fetch_gmail_messages(
            token,
            max_results=max_results,
            page_token=page_token,
            query=q or None,
            label_ids=label_ids or None,
        ),
        database,
        user["uid"],
        account_id,
    )


@router.get("/messages/{message_id}", response_model=GmailMessageDetail)
async def get_gmail_message(
    message_id: str,
    account_id: str | None = Query(None),
    database: SqlClient = Depends(get_firestore),
    user: dict = Depends(get_current_user),
):
    """Fetch the full body of a single Gmail message."""
    return await _call_gmail_with_refresh(
        lambda token: get_gmail_message_body(token, message_id),
        database,
        user["uid"],
        account_id,
    )


@router.post("/messages/{message_id}/modify", response_model=GmailMessageSummary)
async def modify_message(
    message_id: str,
    payload: GmailModifyRequest,
    account_id: str | None = Query(None),
    database: SqlClient = Depends(get_firestore),
    user: dict = Depends(get_current_user),
):
    """Modify Gmail label IDs on a message (archive, star, mark read, etc.)."""
    return await _call_gmail_with_refresh(
        lambda token: modify_gmail_message(
            token,
            message_id,
            add_label_ids=payload.add_label_ids or None,
            remove_label_ids=payload.remove_label_ids or None,
        ),
        database,
        user["uid"],
        account_id,
    )


@router.post("/messages/{message_id}/trash", response_model=GmailMessageSummary)
async def trash_message(
    message_id: str,
    account_id: str | None = Query(None),
    database: SqlClient = Depends(get_firestore),
    user: dict = Depends(get_current_user),
):
    """Move a Gmail message to Trash."""
    return await _call_gmail_with_refresh(
        lambda token: trash_gmail_message(token, message_id),
        database,
        user["uid"],
        account_id,
    )


@router.post("/messages/{message_id}/untrash", response_model=GmailMessageSummary)
async def untrash_message(
    message_id: str,
    database: DbClient,
    user_id: CurrentUserId,
    account_id: str | None = Query(None),
):
    """Restore a Gmail message from Trash."""
    return await _call_gmail_with_refresh(
        lambda token: untrash_gmail_message(token, message_id),
        database,
        user_id,
        account_id,
    )


@router.post("/send")
async def send_message(
    payload: GmailSendRequest,
    account_id: str | None = Query(None),
    database: SqlClient = Depends(get_firestore),
    user: dict = Depends(get_current_user),
):
    """Send an email (or reply) via Gmail API."""
    return await _call_gmail_with_refresh(
        lambda token: send_gmail_message(
            token,
            to=payload.to,
            subject=payload.subject,
            body=payload.body,
            reply_to_message_id=payload.reply_to_message_id,
            thread_id=payload.thread_id,
        ),
        database,
        user["uid"],
        account_id,
    )


@router.get("/labels", response_model=list[GmailLabelItem])
async def list_labels(
    account_id: str | None = Query(None),
    database: SqlClient = Depends(get_firestore),
    user: dict = Depends(get_current_user),
):
    """List all Gmail labels for the connected account."""
    return await _call_gmail_with_refresh(
        lambda token: fetch_gmail_labels(token),
        database,
        user["uid"],
        account_id,
    )


# ---------------------------------------------------------------------------
# Schedule actions (replaces schedulable_mail schedule endpoints)
# ---------------------------------------------------------------------------


@router.post("/schedule-todo", response_model=dict)
async def schedule_todo_from_gmail(
    payload: ScheduleTodoFromGmailRequest,
    database: SqlClient = Depends(get_firestore),
    user: dict = Depends(get_current_user),
):
    """Create a Todo or calendar-dated Todo from a Gmail message."""
    parsed_due: date | None = None
    if payload.due_date:
        try:
            parsed_due = date.fromisoformat(payload.due_date[:10])
        except ValueError as exc:
            raise bad_request("Invalid due_date format. Expected YYYY-MM-DD.") from exc
    elif payload.target == "calendar":
        parsed_due = date.today()

    title = (payload.title or payload.subject or "Gmail Task").strip()[:300]
    created_todo = await asyncio.to_thread(
        todos_repo.create_todo,
        database,
        user["uid"],
        TodoCreate(title=title, completed=False, due_date=parsed_due),
    )
    cache_invalidate_prefix(f"todos:{user['uid']}")
    cache_invalidate_prefix(f"workspace:overview:{user['uid']}")
    await broadcast_data_change(user["uid"], "todos", "create", created_todo.id)

    return {"todo": created_todo, "gmail_message_id": payload.gmail_message_id}


@router.post("/schedule-eve", response_model=dict)
async def schedule_eve_from_gmail(
    payload: ScheduleEveFromGmailRequest,
    database: SqlClient = Depends(get_firestore),
    user: dict = Depends(get_current_user),
):
    """Create an Eve schedule from a Gmail message."""
    title = (payload.title or payload.subject or "Gmail Follow-up").strip()[:120]
    prompt = (
        payload.prompt
        or f"Follow up on email from {payload.sender}: {payload.subject}\n\n{payload.snippet[:1000]}"
    ).strip()[:2000]

    schedule_repo = EveScheduleRepository(database, user["uid"])
    created_schedule = await asyncio.to_thread(
        schedule_repo.create,
        EveScheduleCreate(
            title=title,
            prompt=prompt,
            schedule_type=payload.schedule_type,
            action_type=payload.action_type,
            execute_at=payload.execute_at,
            cron_expression=payload.cron_expression,
            enabled=True,
        ),
    )
    cache_invalidate_prefix(f"eve:schedules:{user['uid']}")
    return {"schedule": created_schedule, "gmail_message_id": payload.gmail_message_id}


@router.post("/scan-schedule")
async def scan_gmail_schedule(
    account_id: str | None = Query(None),
    max_messages: int = Query(default=8, ge=1, le=20),
    database: SqlClient = Depends(get_firestore),
    user: dict = Depends(get_current_user),
):
    """Scan recent Gmail inbox messages into the AI Scheduler triage queue."""
    from app.services.intake.sources_scan import scan_gmail_for_intake

    items = await scan_gmail_for_intake(
        database,
        user["uid"],
        account_id=account_id,
        max_messages=max_messages,
    )
    if items:
        await broadcast_data_change(user["uid"], "intake", "gmail_scan", None)
    return {"extracted": len(items), "items": items}
