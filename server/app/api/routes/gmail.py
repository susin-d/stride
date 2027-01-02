"""Gmail OAuth integration routes: authorize, callback, inbox, send, modify, trash, labels."""

import asyncio
import logging
from typing import Any

import httpx
from cryptography.fernet import InvalidToken
from fastapi import APIRouter, Depends, HTTPException, Query
from app.db import SqlClient

from app.core.auth import get_current_user
from app.core.cache import CACHE_TTL_LONG, CACHE_TTL_MEDIUM, cache_invalidate_prefix, cached
from app.core.config import settings
from app.core.dependencies import CurrentUserId, DbClient, resolve_db_client
from app.core.errors import bad_gateway, bad_request, not_found, service_unavailable
from app.repositories.integration_accounts import IntegrationAccounts
from app.schemas.gmail import (
    GmailLabelItem,
    GmailMessageDetail,
    GmailMessageSummary,
    GmailMessagesResponse,
    GmailModifyRequest,
    GmailSendRequest,
)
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
    oauth_callback_html,
    refresh_google_token,
)
from app.services.oauth.google import build_google_authorize_url

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/integrations/gmail")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _accounts(database: SqlClient, user_id: str) -> IntegrationAccounts:
    return IntegrationAccounts(database, user_id, "gmail")


async def _get_valid_access_token(database: SqlClient, user_id: str, account_id: str | None) -> tuple[str, str | None, str]:
    """
    Resolve and return a valid access token for the given (or first) Gmail account.
    Auto-refreshes if the stored token is stale.  Returns (access_token, encrypted_refresh_token, account_id).
    Raises HTTPException if no account is connected or token cannot be refreshed.
    """
    account = await asyncio.to_thread(_accounts(database, user_id).get_or_first, account_id)
    if account is None:
        raise bad_request("No connected Gmail account found. Please connect Gmail first.")

    enc_access = account.get("access_token")
    enc_refresh = account.get("refresh_token")

    if not enc_access:
        raise bad_request("Gmail account is missing access credentials. Please reconnect.")

    access_token = decrypt_google_token(enc_access)
    return access_token, enc_refresh, account["id"]


def _gmail_error(error: httpx.HTTPError) -> HTTPException:
    """What to tell the user about a failed call to Gmail. Never 401: clients take that as the end of their session."""
    status = error.response.status_code if isinstance(error, httpx.HTTPStatusError) else None
    if status == 401:
        return bad_request("Gmail session expired. Please reconnect your Gmail account.")
    if status == 404:
        return not_found("Gmail could not find this message.")
    logger.warning("Gmail request failed: %s", error)
    return bad_gateway("Gmail could not complete the request. Please try again.")


async def _refresh_access_token(database: SqlClient, user_id: str, account_id: str, enc_refresh: str) -> str:
    try:
        access_token = await refresh_google_token(decrypt_google_token(enc_refresh))
    except (httpx.HTTPStatusError, InvalidToken, ValueError) as error:
        logger.warning("Gmail token refresh failed for user %s: %s", user_id, error)
        raise bad_request("Gmail session expired. Please reconnect your Gmail account.") from None
    await asyncio.to_thread(
        _accounts(database, user_id).update, account_id, {"access_token": encrypt_google_token(access_token)}
    )
    return access_token


async def _call_gmail_with_refresh(gmail_coro_factory, database: SqlClient, user_id: str, account_id: str | None):
    """
    Call a Gmail API coroutine; on 401 attempt refresh, retry once.
    Returns the API result.
    """
    access_token, enc_refresh, linked_id = await _get_valid_access_token(database, user_id, account_id)
    try:
        try:
            return await gmail_coro_factory(access_token)
        except httpx.HTTPStatusError as error:
            if error.response.status_code != 401 or not enc_refresh:
                raise
        access_token = await _refresh_access_token(database, user_id, linked_id, enc_refresh)
        return await gmail_coro_factory(access_token)
    except httpx.HTTPError as error:
        raise _gmail_error(error) from error


# ---------------------------------------------------------------------------
# OAuth: authorize + callback
# ---------------------------------------------------------------------------


@router.get("/authorize")
async def authorize_gmail(user: dict = Depends(get_current_user)):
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
    database: SqlClient = Depends(resolve_db_client),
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
        }
        if refresh_token:
            update_payload["refresh_token"] = encrypt_google_token(refresh_token)

        await asyncio.to_thread(
            _accounts(database, user_uid).save,
            doc_id,
            update_payload,
        )
        return oauth_callback_html(settings.frontend_url, "gmail")
    except Exception as exc:
        logger.warning("Gmail callback failed for user %s: %s", user_uid, exc)
        return oauth_callback_html(settings.frontend_url, "gmail", format_oauth_error(exc, "Gmail"))


# ---------------------------------------------------------------------------
# Account management
# ---------------------------------------------------------------------------


def _invalidate_gmail(user_id: str) -> None:
    cache_invalidate_prefix(f"gmail:message:{user_id}")
    cache_invalidate_prefix(f"gmail:labels:{user_id}")


@router.get("/accounts")
@cached(ttl=CACHE_TTL_MEDIUM, prefix="integrations:accounts:gmail")
async def get_gmail_accounts(
    database: SqlClient = Depends(resolve_db_client),
    user: dict = Depends(get_current_user),
):
    accounts = await asyncio.to_thread(_accounts(database, user["uid"]).list)
    return {
        "accounts": [
            {name: account.get(name) for name in ("id", "email", "name", "avatar_url")} for account in accounts
        ]
    }


@router.post("/disconnect")
async def disconnect_gmail(
    account_id: str | None = Query(None),
    database: SqlClient = Depends(resolve_db_client),
    user: dict = Depends(get_current_user),
):
    accounts = _accounts(database, user["uid"])
    if account_id:
        await asyncio.to_thread(accounts.delete, account_id)
    else:
        await asyncio.to_thread(accounts.delete_all)
    _invalidate_gmail(user["uid"])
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
    database: SqlClient = Depends(resolve_db_client),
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
@cached(ttl=CACHE_TTL_MEDIUM, prefix="gmail:message")
async def get_gmail_message(
    message_id: str,
    account_id: str | None = Query(None),
    database: SqlClient = Depends(resolve_db_client),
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
    database: SqlClient = Depends(resolve_db_client),
    user: dict = Depends(get_current_user),
):
    """Modify Gmail label IDs on a message (archive, star, mark read, etc.)."""
    result = await _call_gmail_with_refresh(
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
    cache_invalidate_prefix(f"gmail:message:{user['uid']}")
    return result


@router.post("/messages/{message_id}/trash", response_model=GmailMessageSummary)
async def trash_message(
    message_id: str,
    account_id: str | None = Query(None),
    database: SqlClient = Depends(resolve_db_client),
    user: dict = Depends(get_current_user),
):
    """Move a Gmail message to Trash."""
    result = await _call_gmail_with_refresh(
        lambda token: trash_gmail_message(token, message_id),
        database,
        user["uid"],
        account_id,
    )
    cache_invalidate_prefix(f"gmail:message:{user['uid']}")
    return result


@router.post("/messages/{message_id}/untrash", response_model=GmailMessageSummary)
async def untrash_message(
    message_id: str,
    database: DbClient,
    user_id: CurrentUserId,
    account_id: str | None = Query(None),
):
    """Restore a Gmail message from Trash."""
    result = await _call_gmail_with_refresh(
        lambda token: untrash_gmail_message(token, message_id),
        database,
        user_id,
        account_id,
    )
    cache_invalidate_prefix(f"gmail:message:{user_id}")
    return result


@router.post("/send")
async def send_message(
    payload: GmailSendRequest,
    account_id: str | None = Query(None),
    database: SqlClient = Depends(resolve_db_client),
    user: dict = Depends(get_current_user),
):
    """Send an email (or reply) via Gmail API with optional rich HTML and attachments."""
    return await _call_gmail_with_refresh(
        lambda token: send_gmail_message(
            token,
            to=payload.to,
            subject=payload.subject,
            body=payload.body,
            body_html=payload.body_html,
            cc=payload.cc,
            bcc=payload.bcc,
            attachments=[a.model_dump() for a in payload.attachments],
            reply_to_message_id=payload.reply_to_message_id,
            thread_id=payload.thread_id,
        ),
        database,
        user["uid"],
        account_id,
    )


@router.get("/labels", response_model=list[GmailLabelItem])
@cached(ttl=CACHE_TTL_LONG, prefix="gmail:labels")
async def list_labels(
    account_id: str | None = Query(None),
    database: SqlClient = Depends(resolve_db_client),
    user: dict = Depends(get_current_user),
):
    """List all Gmail labels for the connected account."""
    return await _call_gmail_with_refresh(
        lambda token: fetch_gmail_labels(token),
        database,
        user["uid"],
        account_id,
    )
