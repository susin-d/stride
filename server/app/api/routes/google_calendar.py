import asyncio
import logging

import httpx
from fastapi import APIRouter, Depends, Query, Response
from pydantic import BaseModel, Field
from app.db import SqlClient
from app.core.dependencies import CurrentUserId, DbClient, resolve_db_client

from app.core.auth import get_current_user
from app.core.cache import CACHE_TTL_LONG, cache_get, cache_invalidate_prefix, cache_set, snapshot_read
from app.core.config import settings
from app.core.errors import bad_gateway, bad_request, service_unavailable
from app.repositories.integration_accounts import IntegrationAccounts
from app.services.google_calendar import (
    create_google_calendar_event,
    delete_google_calendar_event,
    google_calendar_data,
    google_state_serializer,
    update_google_calendar_event,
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

router = APIRouter(prefix="/integrations/google-calendar")

GOOGLE_CALENDAR_SCOPES = (
    "openid email profile "
    "https://www.googleapis.com/auth/calendar.readonly"
)
GOOGLE_CALENDAR_WRITE_SCOPES = (
    "openid email profile "
    "https://www.googleapis.com/auth/calendar.events"
)


_CALENDAR_TOKEN_TTL = 2700  # 45 minutes (Google access tokens live 60 minutes)


def _invalidate_calendar_cache(user_id: str):
    cache_invalidate_prefix(f"google-calendar:data:{user_id}")
    cache_invalidate_prefix(f"google-calendar:token:{user_id}")


def _accounts(database: SqlClient, user_id: str) -> IntegrationAccounts:
    return IntegrationAccounts(database, user_id, "google_calendar")


@router.get("/authorize")
async def authorize_google_calendar(
    write_enabled: bool = Query(default=False),
    user: dict = Depends(get_current_user),
):
    try:
        state = google_state_serializer().dumps({"uid": user["uid"], "write": write_enabled})
    except RuntimeError as error:
        raise service_unavailable(str(error)) from None
    scopes = GOOGLE_CALENDAR_WRITE_SCOPES if write_enabled else GOOGLE_CALENDAR_SCOPES
    url = build_google_authorize_url(
        settings.google_oauth_callback_url,
        scopes,
        state,
    )
    return {"url": url}


@router.get("/callback")
async def google_calendar_callback(
    code: str = Query(),
    state: str = Query(),
    database: SqlClient = Depends(resolve_db_client),
):
    try:
        state_data = google_state_serializer().loads(state, max_age=600)
        user_id = state_data["uid"]
        write_enabled = bool(state_data.get("write", False))
        token_data = await exchange_google_code(
            code,
            redirect_uri=settings.google_oauth_callback_url,
        )
        profile = await google_profile(token_data["access_token"])
        subject = profile["sub"]
        accounts = _accounts(database, user_id)
        account_id = integration_account_id(subject)
        existing = await asyncio.to_thread(accounts.get, account_id) or {}
        refresh_token = token_data.get("refresh_token")
        encrypted_refresh_token = (
            encrypt_google_token(refresh_token)
            if refresh_token
            else existing.get("refresh_token")
        )
        if not encrypted_refresh_token:
            raise ValueError("Google did not return durable Calendar access.")
        calendar_data = await google_calendar_data(token_data["access_token"])
        await asyncio.to_thread(
            accounts.save,
            account_id,
            {
                "subject": subject,
                "email": profile["email"],
                "name": profile.get("name") or profile["email"],
                "picture": profile.get("picture", ""),
                "refresh_token": encrypted_refresh_token,
                "write_enabled": write_enabled or bool(existing.get("write_enabled")),
                "calendars": calendar_data["calendars"],
            },
        )
        _invalidate_calendar_cache(user_id)
    except Exception as error:
        logger.error("Google Calendar OAuth callback error: %s", error, exc_info=True)
        reason = format_oauth_error(error)
        return oauth_callback_html(settings.frontend_url, "calendar", error_reason=reason)
    return oauth_callback_html(settings.frontend_url, "calendar")


async def _fetch_google_calendar_data(database: SqlClient, user_id: str):
    accounts = await asyncio.to_thread(_accounts(database, user_id).list)
    if not accounts:
        return {"connections": [], "events": [], "errors": []}

    async def process_account(account):
        encrypted_refresh = account.get("refresh_token")
        if not encrypted_refresh:
            raise ValueError(f"Missing refresh token for {account.get('email')}.")
        token_key = f"google-calendar:token:{user_id}:{account['id']}"
        access_token = cache_get(token_key)
        if not access_token:
            access_token = await refresh_google_token(
                decrypt_google_token(encrypted_refresh),
            )
            cache_set(token_key, access_token, ttl=_CALENDAR_TOKEN_TTL)
        try:
            data = await google_calendar_data(access_token)
        except httpx.HTTPStatusError as err:
            if err.response.status_code != 401:
                raise
            access_token = await refresh_google_token(decrypt_google_token(encrypted_refresh))
            cache_set(token_key, access_token, ttl=_CALENDAR_TOKEN_TTL)
            data = await google_calendar_data(access_token)
        try:
            await asyncio.to_thread(
                _accounts(database, user_id).update, account["id"], {"calendars": data["calendars"]}
            )
        except Exception as error:
            # The events are here; the saved calendar list is refreshed on the next visit
            logger.warning("Could not save the calendar list of user %s: %s", user_id, error)
        connection = {
            "id": account["id"],
            "email": account["email"],
            "name": account.get("name", account["email"]),
            "picture": account.get("picture", ""),
            "writeEnabled": bool(account.get("write_enabled")),
            "calendars": data["calendars"],
        }
        enriched_events = [
            {
                **event,
                "id": f"{account['id']}:{event['id']}",
                "accountEmail": account["email"],
            }
            for event in data["events"]
        ]
        return connection, enriched_events

    if len(accounts) > 1:
        results = await asyncio.gather(
            *(process_account(account) for account in accounts),
            return_exceptions=True,
        )
    else:
        try:
            results = [await process_account(accounts[0])]
        except (KeyError, ValueError, httpx.HTTPError) as error:
            raise bad_gateway(str(error)) from None

    connections = []
    events = []
    errors = []
    for result in results:
        if isinstance(result, Exception):
            errors.append(str(result))
            continue
        connections.append(result[0])
        events.extend(result[1])

    return {"connections": connections, "events": events, "errors": errors}


@router.get("/data")
async def get_google_calendar_data(
    database: SqlClient = Depends(resolve_db_client),
    user: dict = Depends(get_current_user),
    force_refresh: bool = Query(default=False),
):
    user_id = user["uid"]
    if force_refresh:
        return await _fetch_google_calendar_data(database, user_id)
    return await snapshot_read(
        f"google-calendar:data:{user_id}",
        lambda: _fetch_google_calendar_data(database, user_id),
        {"connections": [], "events": [], "errors": []},
        fresh_ttl=300,
        stale_ttl=CACHE_TTL_LONG,
    )


@router.delete("/accounts/{account_id}", status_code=204)
def disconnect_google_calendar(
    account_id: str,
    database: SqlClient = Depends(resolve_db_client),
    user: dict = Depends(get_current_user),
):
    _accounts(database, user["uid"]).delete(account_id)
    _invalidate_calendar_cache(user["uid"])


class GoogleCalendarEventCreate(BaseModel):
    account_id: str | None = None
    calendar_id: str = "primary"
    title: str = Field(..., min_length=1, max_length=300)
    description: str = ""
    location: str = ""
    start_at: str = Field(..., min_length=8)
    end_at: str = Field(..., min_length=8)
    all_day: bool = False


class GoogleCalendarEventUpdate(BaseModel):
    account_id: str | None = None
    calendar_id: str = "primary"
    title: str | None = Field(default=None, min_length=1, max_length=300)
    description: str | None = None
    location: str | None = None
    start_at: str | None = None
    end_at: str | None = None
    all_day: bool = False


async def _calendar_write_token(database: SqlClient, user_id: str, account_id: str | None) -> tuple[str, str, str]:
    account = await asyncio.to_thread(_accounts(database, user_id).get_or_first, account_id)
    if account is None:
        raise bad_request("No connected Google Calendar account found.")
    if not account.get("write_enabled"):
        raise bad_request("Reconnect Google Calendar with write permissions enabled to edit events.")
    encrypted_refresh = account.get("refresh_token")
    if not encrypted_refresh:
        raise bad_request("Google Calendar account is missing refresh credentials. Please reconnect.")
    token_key = f"google-calendar:token:{user_id}:{account['id']}"
    access_token = cache_get(token_key)
    if not access_token:
        access_token = await refresh_google_token(decrypt_google_token(encrypted_refresh))
        cache_set(token_key, access_token, ttl=_CALENDAR_TOKEN_TTL)
    return access_token, encrypted_refresh, account["id"]


async def _call_calendar_write(coro_factory, database: SqlClient, user_id: str, account_id: str | None):
    access_token, enc_refresh, acc_id = await _calendar_write_token(database, user_id, account_id)
    try:
        try:
            return await coro_factory(access_token)
        except httpx.HTTPStatusError as err:
            if err.response.status_code != 401:
                raise
        access_token = await refresh_google_token(decrypt_google_token(enc_refresh))
        cache_set(f"google-calendar:token:{user_id}:{acc_id}", access_token, ttl=_CALENDAR_TOKEN_TTL)
        return await coro_factory(access_token)
    except httpx.HTTPStatusError as err:
        if err.response.status_code in (401, 403):
            raise bad_request("Google Calendar write permission expired. Please reconnect with write access.") from None
        raise bad_gateway(f"Google Calendar request failed ({err.response.status_code}).") from None
    except httpx.HTTPError as err:
        raise bad_gateway(str(err)) from None


@router.post("/events", status_code=201)
async def create_event(payload: GoogleCalendarEventCreate, database: DbClient, user_id: CurrentUserId):
    created = await _call_calendar_write(
        lambda token: create_google_calendar_event(
            token,
            title=payload.title,
            description=payload.description,
            location=payload.location,
            start_at=payload.start_at,
            end_at=payload.end_at,
            all_day=payload.all_day,
            calendar_id=payload.calendar_id,
        ),
        database,
        user_id,
        payload.account_id,
    )
    _invalidate_calendar_cache(user_id)
    return created


@router.patch("/events/{event_id}")
async def update_event(
    event_id: str,
    payload: GoogleCalendarEventUpdate,
    database: DbClient,
    user_id: CurrentUserId,
):
    updated = await _call_calendar_write(
        lambda token: update_google_calendar_event(
            token,
            event_id=event_id,
            calendar_id=payload.calendar_id,
            title=payload.title,
            description=payload.description,
            location=payload.location,
            start_at=payload.start_at,
            end_at=payload.end_at,
            all_day=payload.all_day,
        ),
        database,
        user_id,
        payload.account_id,
    )
    _invalidate_calendar_cache(user_id)
    return updated


@router.delete("/events/{event_id}", status_code=204)
async def delete_event(
    event_id: str,
    database: DbClient,
    user_id: CurrentUserId,
    calendar_id: str = Query(default="primary"),
    account_id: str | None = Query(default=None),
):
    await _call_calendar_write(
        lambda token: delete_google_calendar_event(token, event_id=event_id, calendar_id=calendar_id),
        database,
        user_id,
        account_id,
    )
    _invalidate_calendar_cache(user_id)
    return Response(status_code=204)
