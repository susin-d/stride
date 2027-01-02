import asyncio
import logging
from urllib.parse import quote, unquote

import httpx
from fastapi import APIRouter, Depends, Header, Query, Request
from app.db import SqlClient
from app.core.dependencies import resolve_db_client
from itsdangerous import URLSafeTimedSerializer

from app.core.auth import get_current_user
from app.core.cache import CACHE_TTL_LONG, cache_delete, cache_get, cache_invalidate_prefix, cache_set, snapshot_read_http
from app.core.config import settings
from app.core.errors import bad_gateway, bad_request, conflict, not_found, service_unavailable
from app.core.http import create_async_client
from app.repositories import documents
from app.repositories.settings import delete_integration, load_integration, save_integration
from app.services.oauth import (
    decrypt_google_token,
    encrypt_google_token,
    exchange_google_code,
    format_oauth_error,
    google_oauth_state_serializer,
    google_profile,
    oauth_callback_html,
    refresh_google_token,
)
from app.services.oauth.google import build_google_authorize_url

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/integrations/google-drive")

PROVIDER = "google_drive"
GOOGLE_DRIVE_SCOPES = (
    "openid email profile "
    "https://www.googleapis.com/auth/drive.metadata.readonly "
    "https://www.googleapis.com/auth/drive.file"
)


def drive_state_serializer() -> URLSafeTimedSerializer:
    return google_oauth_state_serializer("stride-google-drive-oauth")


_DRIVE_TOKEN_TTL = 3000
_DRIVE_STATUS_TTL = 30


async def _token_for_account(user_id: str, account: dict) -> str:
    token_key = f"google-drive:token:{user_id}"
    cached = cache_get(token_key)
    if cached:
        return cached
    try:
        refresh_token = decrypt_google_token(account["refresh_token"])
        token = await refresh_google_token(refresh_token)
        cache_set(token_key, token, ttl=_DRIVE_TOKEN_TTL)
        return token
    except (KeyError, ValueError, httpx.HTTPError) as error:
        raise bad_gateway(str(error)) from None


async def access_token(database: SqlClient, user_id: str) -> str:
    token_key = f"google-drive:token:{user_id}"
    cached = cache_get(token_key)
    if cached:
        return cached
    account = await asyncio.to_thread(load_integration, database, user_id, PROVIDER)
    if account is None:
        raise conflict("Connect Google Drive first.")
    return await _token_for_account(user_id, account)


@router.get("/authorize")
async def authorize_google_drive(user: dict = Depends(get_current_user)):
    try:
        state = drive_state_serializer().dumps({"uid": user["uid"]})
    except RuntimeError as error:
        raise service_unavailable(str(error)) from None
    url = build_google_authorize_url(
        settings.google_drive_oauth_callback_url,
        GOOGLE_DRIVE_SCOPES,
        state,
    )
    return {"url": url}


@router.get("/callback")
async def google_drive_callback(
    code: str = Query(),
    state: str = Query(),
    database: SqlClient = Depends(resolve_db_client),
):
    try:
        user_id = drive_state_serializer().loads(state, max_age=600)["uid"]
        token_data = await exchange_google_code(
            code,
            redirect_uri=settings.google_drive_oauth_callback_url,
        )
        profile = await google_profile(token_data["access_token"])
        existing = await asyncio.to_thread(load_integration, database, user_id, PROVIDER) or {}
        refresh_token = token_data.get("refresh_token")
        encrypted_refresh_token = (
            encrypt_google_token(refresh_token)
            if refresh_token
            else existing.get("refresh_token")
        )
        if not encrypted_refresh_token:
            raise ValueError("Google did not return durable Drive access.")
        await asyncio.to_thread(
            save_integration,
            database,
            user_id,
            PROVIDER,
            {
                "subject": profile["sub"],
                "email": profile["email"],
                "name": profile.get("name") or profile["email"],
                "picture": profile.get("picture", ""),
                "refresh_token": encrypted_refresh_token,
            },
        )
        _drive_cache_invalidate(user_id)
    except Exception as error:
        logger.error("Google Drive OAuth callback error: %s", error, exc_info=True)
        reason = format_oauth_error(error)
        return oauth_callback_html(settings.frontend_url, "drive", error_reason=reason)
    return oauth_callback_html(settings.frontend_url, "drive")


def _drive_cache_get(uid: str):
    return cache_get(f"google-drive:status:{uid}")


def _drive_cache_set(uid: str, data: dict):
    cache_set(f"google-drive:status:{uid}", data, ttl=_DRIVE_STATUS_TTL)


def _drive_cache_invalidate(uid: str):
    cache_delete(f"google-drive:status:{uid}")
    cache_delete(f"google-drive:token:{uid}")
    cache_invalidate_prefix(f"google-drive:files:{uid}")


@router.get("/status")
async def google_drive_status(
    database: SqlClient = Depends(resolve_db_client),
    user: dict = Depends(get_current_user),
):
    cached = _drive_cache_get(user["uid"])
    if cached is not None:
        return cached
    account = await asyncio.to_thread(load_integration, database, user["uid"], PROVIDER)
    if account is None:
        result = {"connected": False, "account": None}
        _drive_cache_set(user["uid"], result)
        return result
    result = {
        "connected": True,
        "account": {
            "email": account["email"],
            "name": account.get("name", account["email"]),
            "picture": account.get("picture", ""),
        },
    }
    _drive_cache_set(user["uid"], result)
    return result


@router.get("/files")
async def google_drive_files(
    database: SqlClient = Depends(resolve_db_client),
    user: dict = Depends(get_current_user),
):
    async def fetch_files():
        # Single load_integration read handles both the unconnected check and token refresh.
        account = await asyncio.to_thread(load_integration, database, user["uid"], PROVIDER)
        if account is None:
            return {"files": []}
        token = await _token_for_account(user["uid"], account)
        async with create_async_client(timeout=30) as client:
            response = await client.get(
                "https://www.googleapis.com/drive/v3/files",
                headers={"Authorization": f"Bearer {token}"},
                params={
                    "pageSize": "100",
                    "orderBy": "modifiedTime desc",
                    "q": "trashed = false",
                    "fields": "files(id,name,mimeType,size,modifiedTime,webViewLink)",
                },
            )
            try:
                response.raise_for_status()
            except httpx.HTTPStatusError as error:
                raise bad_gateway(response.text) from error
            return response.json()

    return await snapshot_read_http(
        f"google-drive:files:{user['uid']}",
        fetch_files,
        {"files": []},
        fresh_ttl=120,
        stale_ttl=CACHE_TTL_LONG,
    )


@router.get("/editor-url/{document_id}")
async def google_drive_editor_url(
    document_id: str,
    database: SqlClient = Depends(resolve_db_client),
    user: dict = Depends(get_current_user),
):
    if "/" in document_id or not document_id.strip():
        raise bad_request("Invalid document ID.")

    document = await asyncio.to_thread(documents.get_document, database, user["uid"], document_id)
    if document is None:
        raise not_found("Document not found.")
    drive_file_id = document.drive_file_id
    if not drive_file_id:
        raise conflict("This document is not linked to Google Drive.")

    token = await access_token(database, user["uid"])
    async with create_async_client(timeout=30) as client:
        response = await client.get(
            f"https://www.googleapis.com/drive/v3/files/{quote(drive_file_id, safe='')}",
            headers={"Authorization": f"Bearer {token}"},
            params={"fields": "id,name,mimeType,webViewLink"},
        )
    if response.status_code == 404:
        raise not_found("The Google Drive file no longer exists.")
    try:
        response.raise_for_status()
    except httpx.HTTPStatusError as error:
        raise bad_gateway("Google Drive could not open this file.") from error

    file = response.json()
    editor_hosts = {
        "application/vnd.google-apps.document": "https://docs.google.com/document/d/{id}/edit",
        "application/vnd.google-apps.spreadsheet": "https://docs.google.com/spreadsheets/d/{id}/edit",
        "application/vnd.google-apps.presentation": "https://docs.google.com/presentation/d/{id}/edit",
    }
    editor_template = editor_hosts.get(file.get("mimeType"))
    if not editor_template:
        raise conflict("This file type does not have a Google Workspace editor.")
    return {
        "id": file["id"],
        "name": file.get("name", document.name),
        "mime_type": file.get("mimeType"),
        "editor_url": editor_template.format(id=quote(file["id"], safe="")),
    }


@router.post("/upload")
async def upload_google_drive_file(
    request: Request,
    x_file_name: str = Header(),
    x_file_type: str = Header(default="application/octet-stream"),
    database: SqlClient = Depends(resolve_db_client),
    user: dict = Depends(get_current_user),
):
    token = await access_token(database, user["uid"])
    content = await request.body()
    headers = {"Authorization": f"Bearer {token}"}
    async with create_async_client(timeout=120) as client:
        metadata_response = await client.post(
            "https://www.googleapis.com/upload/drive/v3/files",
            headers={
                **headers,
                "Content-Type": "application/json; charset=UTF-8",
                "X-Upload-Content-Type": x_file_type,
                "X-Upload-Content-Length": str(len(content)),
            },
            params={
                "uploadType": "resumable",
                "fields": "id,name,mimeType,size,modifiedTime,webViewLink",
            },
            json={"name": unquote(x_file_name)},
        )
        try:
            metadata_response.raise_for_status()
            upload_url = metadata_response.headers["Location"]
            upload_response = await client.put(
                upload_url,
                headers={"Content-Type": x_file_type},
                content=content,
            )
            upload_response.raise_for_status()
        except (httpx.HTTPStatusError, KeyError) as error:
            raise bad_gateway("Google Drive upload failed.") from error
        return upload_response.json()


@router.delete("", status_code=204)
def disconnect_google_drive(
    database: SqlClient = Depends(resolve_db_client),
    user: dict = Depends(get_current_user),
):
    delete_integration(database, user["uid"], PROVIDER)
    _drive_cache_invalidate(user["uid"])
