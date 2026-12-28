"""OAuth 2.1 discovery, client management, consent, and token endpoints for Stride's MCP server."""

from __future__ import annotations

import asyncio
import base64
import binascii
from urllib.parse import parse_qsl, unquote_plus

from fastapi import APIRouter, Query, Request, status
from fastapi.responses import JSONResponse

from app.core.auth import public_request_origin
from app.core.dependencies import CurrentUser
from app.core.errors import bad_request, not_found
from app.schemas.mcp_oauth import (
    McpAuthorizeApproveRequest,
    McpAuthorizeApproveResponse,
    McpAuthorizePreviewResponse,
    McpDcrRequest,
    McpOAuthClientCreate,
    McpOAuthClientCreated,
    McpOAuthClientItem,
)
from app.services.mcp import oauth

well_known_router = APIRouter()
router = APIRouter(prefix="/mcp/oauth")

_NO_STORE = {"Cache-Control": "no-store", "Pragma": "no-cache"}
_DISCOVERY_HEADERS = {"Access-Control-Allow-Origin": "*", "Cache-Control": "public, max-age=300"}


def _oauth_error_response(error: oauth.OAuthError) -> JSONResponse:
    headers = dict(_NO_STORE)
    if error.status == 401:
        headers["WWW-Authenticate"] = "Basic"
    return JSONResponse(error.to_body(), status_code=error.status, headers=headers)


def _extract_basic_credentials(authorization: str | None) -> tuple[str | None, str | None]:
    if not authorization or not authorization.lower().startswith("basic "):
        return None, None
    raw = authorization[6:].strip()
    try:
        decoded = base64.b64decode(raw, validate=True).decode("utf-8")
    except (binascii.Error, UnicodeDecodeError):
        return None, None
    if ":" not in decoded:
        return None, None
    client_id, client_secret = decoded.split(":", 1)
    return unquote_plus(client_id), unquote_plus(client_secret)


async def _parse_token_params(request: Request) -> dict[str, str]:
    content_type = (request.headers.get("content-type") or "").split(";")[0].strip().lower()
    raw_body = await request.body()
    if content_type == "application/json":
        try:
            data = await request.json()
        except ValueError:
            raise oauth.OAuthError("invalid_request", "Invalid JSON body.") from None
        if not isinstance(data, dict):
            raise oauth.OAuthError("invalid_request", "JSON body must be an object.")
        return {str(k): str(v) for k, v in data.items() if v is not None}
    return {k: v for k, v in parse_qsl(raw_body.decode("utf-8", errors="replace"), keep_blank_values=False)}


# ── Well-known discovery (mounted at root) ──────────────────────────────────

@well_known_router.get("/.well-known/oauth-protected-resource", include_in_schema=False)
@well_known_router.get("/.well-known/oauth-protected-resource/api/v1/mcp", include_in_schema=False)
async def get_protected_resource_metadata(request: Request):
    origin = public_request_origin(request)
    return JSONResponse(oauth.protected_resource_metadata(origin), headers=_DISCOVERY_HEADERS)


@well_known_router.get("/.well-known/oauth-authorization-server", include_in_schema=False)
@well_known_router.get("/.well-known/openid-configuration", include_in_schema=False)
async def get_authorization_server_metadata(request: Request):
    origin = public_request_origin(request)
    return JSONResponse(oauth.authorization_server_metadata(origin), headers=_DISCOVERY_HEADERS)


# ── User-managed OAuth apps (Settings → AI apps) ────────────────────────────

@router.get("/clients", response_model=list[McpOAuthClientItem])
async def list_oauth_clients(user: CurrentUser):
    return await asyncio.to_thread(oauth.list_user_oauth_clients, user["uid"])


@router.post("/clients", response_model=McpOAuthClientCreated, status_code=status.HTTP_201_CREATED)
async def create_oauth_client(payload: McpOAuthClientCreate, user: CurrentUser):
    try:
        return await asyncio.to_thread(
            oauth.create_user_oauth_client, user["uid"], payload.name, payload.redirect_uris
        )
    except oauth.OAuthError as error:
        raise bad_request(error.description) from None


@router.delete("/clients/{record_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_oauth_client(record_id: str, user: CurrentUser):
    removed = await asyncio.to_thread(oauth.revoke_user_oauth_client, user["uid"], record_id)
    if not removed:
        raise not_found("OAuth app not found.")


# ── Dynamic Client Registration (RFC 7591) ──────────────────────────────────

@router.post("/register", include_in_schema=False)
async def register_client(payload: McpDcrRequest):
    try:
        result = await asyncio.to_thread(
            oauth.register_dynamic_client,
            client_name=payload.client_name,
            redirect_uris=payload.redirect_uris,
            token_endpoint_auth_method=payload.token_endpoint_auth_method,
        )
    except oauth.OAuthError as error:
        return _oauth_error_response(error)
    return JSONResponse(result, status_code=status.HTTP_201_CREATED, headers=_NO_STORE)


# ── Consent preview & approval (called by Stride SPA /mcp/authorize) ────────

@router.get("/authorize-info", response_model=McpAuthorizePreviewResponse)
async def authorize_info(
    user: CurrentUser,
    client_id: str = Query(..., min_length=1),
    redirect_uri: str = Query(..., min_length=1),
    response_type: str = Query("code"),
    scope: str | None = Query(None),
    code_challenge: str | None = Query(None),
    code_challenge_method: str | None = Query(None),
):
    del user  # authentication required
    try:
        return await asyncio.to_thread(
            oauth.inspect_authorize_request,
            client_id=client_id,
            redirect_uri=redirect_uri,
            response_type=response_type,
            scope=scope,
            code_challenge=code_challenge,
            code_challenge_method=code_challenge_method,
        )
    except oauth.OAuthError as error:
        raise bad_request(error.description) from None


@router.post("/authorize", response_model=McpAuthorizeApproveResponse)
async def approve_authorize(payload: McpAuthorizeApproveRequest, user: CurrentUser):
    try:
        redirect_url = await asyncio.to_thread(
            oauth.approve_authorization,
            user_id=user["uid"],
            client_id=payload.client_id,
            redirect_uri=payload.redirect_uri,
            response_type=payload.response_type,
            scope=payload.scope,
            state=payload.state,
            resource=payload.resource,
            code_challenge=payload.code_challenge,
            code_challenge_method=payload.code_challenge_method,
        )
    except oauth.OAuthError as error:
        raise bad_request(error.description) from None
    return {"redirect_url": redirect_url}


# ── Token endpoint (RFC 6749 / OAuth 2.1) ───────────────────────────────────

@router.post("/token", include_in_schema=False)
async def token_exchange(request: Request):
    try:
        params = await _parse_token_params(request)
        basic_id, basic_secret = _extract_basic_credentials(request.headers.get("authorization"))
        client_id = basic_id or params.get("client_id") or ""
        client_secret = basic_secret if basic_id is not None else params.get("client_secret")
        if not client_id:
            raise oauth.OAuthError("invalid_client", "client_id is required.", status=401)

        grant_type = params.get("grant_type")
        if grant_type == "authorization_code":
            code = params.get("code") or ""
            redirect_uri = params.get("redirect_uri") or ""
            if not code or not redirect_uri:
                raise oauth.OAuthError("invalid_request", "code and redirect_uri are required.")
            result = await asyncio.to_thread(
                oauth.exchange_authorization_code,
                client_id=client_id,
                client_secret=client_secret,
                code=code,
                redirect_uri=redirect_uri,
                code_verifier=params.get("code_verifier"),
                ip_address=request.client.host if request.client else None,
            )
        elif grant_type == "refresh_token":
            refresh_token = params.get("refresh_token") or ""
            if not refresh_token:
                raise oauth.OAuthError("invalid_request", "refresh_token is required.")
            result = await asyncio.to_thread(
                oauth.exchange_refresh_token,
                client_id=client_id,
                client_secret=client_secret,
                refresh_token=refresh_token,
            )
        else:
            raise oauth.OAuthError("unsupported_grant_type", f"Unsupported grant_type: {grant_type or '(missing)'}")
    except oauth.OAuthError as error:
        return _oauth_error_response(error)
    return JSONResponse(result, status_code=status.HTTP_200_OK, headers=_NO_STORE)
