"""Login tokens: creating them, checking them, and the FastAPI dependency for the current user.

A token belongs to a device session in ``user_sessions``. It is valid only while that session exists,
so revoking a session, deleting it or deleting the account all end the token.
"""

import asyncio
from functools import lru_cache
import logging
import time
import uuid
from datetime import datetime, timedelta, timezone

from fastapi import Header, HTTPException, Request
from itsdangerous import BadSignature, URLSafeTimedSerializer

from app.core.cache import cache_delete, cache_get, cache_invalidate_prefix, cache_set
from app.core.config import settings
from app.core.errors import unauthorized

logger = logging.getLogger(__name__)

TOKEN_LIFETIME = timedelta(days=30)
MCP_TOKEN_LIFETIME = timedelta(days=90)
MCP_OAUTH_ACCESS_LIFETIME = timedelta(hours=1)
MCP_OAUTH_REFRESH_LIFETIME = timedelta(days=90)
MCP_DEVICE_ID = "mcp"
_BEARER = "Bearer "
_INVALID_TOKEN = "The authentication token is invalid or expired."

_CHECK_PREFIX = "session_revoked:"
_CHECK_TTL_S = 60

TOUCH_INTERVAL_S = 60
_MAX_TOUCHES = 10_000
_last_touch: dict[str, float] = {}


@lru_cache(maxsize=16)
def _cached_serializer(secret_key: str, salt: str) -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(secret_key, salt=salt)


def create_serializer(salt: str) -> URLSafeTimedSerializer:
    """Signs tokens with the shared secret; the salt keeps tokens for different purposes apart."""
    return _cached_serializer(settings.auth_secret_key, salt)


def auth_serializer() -> URLSafeTimedSerializer:
    return create_serializer("stride-auth-token")


def create_user_token(user_data: dict, device_id: str | None = None, jti: str | None = None) -> str:
    payload: dict = {
        "uid": user_data["uid"],
        "email": user_data.get("email"),
        "name": user_data.get("name") or user_data.get("display_name"),
    }
    if jti:
        payload["jti"] = jti
    if device_id:
        payload["did"] = device_id
    return auth_serializer().dumps(payload)


def create_session_token(
    user_data: dict,
    device_id: str | None = None,
    device_name: str | None = None,
    user_agent: str | None = None,
    ip_address: str | None = None,
) -> str:
    """Start a session for a device and return its token."""
    from app.repositories.user_sessions import create_session

    jti = uuid.uuid4().hex
    device_id = (device_id or "unknown")[:64]
    create_session(
        user_id=user_data["uid"],
        device_id=device_id,
        device_name=device_name,
        user_agent=user_agent,
        ip_address=ip_address,
        token_jti=jti,
        expires_at=datetime.now(timezone.utc) + TOKEN_LIFETIME,
    )
    return create_user_token(user_data, device_id=device_id, jti=jti)


def _mcp_serializer() -> URLSafeTimedSerializer:
    """Its own salt: an MCP token opens nothing but the MCP server, and a login token does not open that."""
    return create_serializer("stride-mcp-token")


def _mcp_refresh_serializer() -> URLSafeTimedSerializer:
    """Refresh tokens for MCP OAuth clients; cannot be used directly as access tokens."""
    return create_serializer("stride-mcp-refresh-token")


def create_mcp_token(user_id: str, name: str, ip_address: str | None = None) -> tuple[str, datetime]:
    """A token for an AI client and when it ends. It is listed, and can be revoked, among the devices."""
    from app.repositories.user_sessions import create_session

    jti = uuid.uuid4().hex
    expires_at = datetime.now(timezone.utc) + MCP_TOKEN_LIFETIME
    create_session(
        user_id=user_id,
        device_id=MCP_DEVICE_ID,
        device_name=f"{name} (MCP)",
        user_agent=None,
        ip_address=ip_address,
        token_jti=jti,
        expires_at=expires_at,
    )
    return _mcp_serializer().dumps({"uid": user_id, "jti": jti}), expires_at


def create_mcp_oauth_tokens(
    user_id: str,
    client_name: str,
    client_id: str,
    ip_address: str | None = None,
) -> tuple[str, str, int]:
    """Create an OAuth access + refresh token pair tied to one revocable user_sessions row."""
    from app.repositories.user_sessions import create_session

    jti = uuid.uuid4().hex
    expires_at = datetime.now(timezone.utc) + MCP_OAUTH_REFRESH_LIFETIME
    create_session(
        user_id=user_id,
        device_id=MCP_DEVICE_ID,
        device_name=f"{client_name} (MCP)",
        user_agent=None,
        ip_address=ip_address,
        token_jti=jti,
        expires_at=expires_at,
    )
    access_token = _mcp_serializer().dumps({"uid": user_id, "jti": jti, "cid": client_id})
    refresh_token = _mcp_refresh_serializer().dumps({"uid": user_id, "jti": jti, "cid": client_id})
    return access_token, refresh_token, int(MCP_OAUTH_ACCESS_LIFETIME.total_seconds())


def refresh_mcp_oauth_tokens(refresh_token: str, client_id: str) -> tuple[str, str, int] | None:
    """Validate an MCP OAuth refresh token and issue a fresh access + refresh pair for the same session."""
    data = _read_token(refresh_token, _mcp_refresh_serializer(), MCP_OAUTH_REFRESH_LIFETIME)
    if not data or data.get("cid") != client_id:
        return None
    jti = data.get("jti")
    if not jti or _session_ended(jti):
        return None
    _note_use(jti)
    uid = data["uid"]
    access_token = _mcp_serializer().dumps({"uid": uid, "jti": jti, "cid": client_id})
    next_refresh = _mcp_refresh_serializer().dumps({"uid": uid, "jti": jti, "cid": client_id})
    return access_token, next_refresh, int(MCP_OAUTH_ACCESS_LIFETIME.total_seconds())


def public_request_origin(request: Request) -> str:
    """External scheme + host for the incoming request, honoring reverse-proxy headers."""
    proto = (request.headers.get("x-forwarded-proto") or request.url.scheme or "https").split(",")[0].strip()
    host = (request.headers.get("x-forwarded-host") or request.headers.get("host") or request.url.netloc).split(",")[0].strip()
    return f"{proto}://{host}".rstrip("/")


def bearer_token(authorization: str | None) -> str | None:
    """The token in an ``Authorization`` header."""
    if not authorization or not authorization.startswith(_BEARER):
        return None
    return authorization.removeprefix(_BEARER).strip()


def forget_session_check(jti: str | None) -> None:
    """Drop the cached revocation check for one session without evicting other users."""
    if not jti:
        return
    cache_delete(f"{_CHECK_PREFIX}{jti}")
    _last_touch.pop(jti, None)


def forget_session_checks() -> None:
    """Call after sessions ended: a check is remembered for a minute."""
    cache_invalidate_prefix(_CHECK_PREFIX)


def _read_token(token: str, serializer: URLSafeTimedSerializer, lifetime: timedelta) -> dict | None:
    """The signed content, without looking at the session."""
    try:
        data = serializer.loads(token, max_age=int(lifetime.total_seconds()))
    except BadSignature:  # includes expired tokens
        return None
    return data if isinstance(data, dict) and "uid" in data else None


def _session_ended(jti: str) -> bool:
    """Blocking. A database error is raised: neither letting the token pass nor ending the login is right."""
    from app.repositories.user_sessions import is_session_active

    cache_key = f"{_CHECK_PREFIX}{jti}"
    ended = cache_get(cache_key)
    if ended is None:
        ended = not is_session_active(jti)
        cache_set(cache_key, ended, ttl=_CHECK_TTL_S)
    return bool(ended)


def try_get_user_from_token(token: str) -> dict | None:
    """The user of a valid token, or None. Blocking."""
    data = _read_token(token, auth_serializer(), TOKEN_LIFETIME)
    jti = data.get("jti") if data else None
    if jti:
        if _session_ended(jti):
            return None
        _note_use(jti)
    return data


async def get_current_user_from_token_async(token: str) -> dict:
    """The user of a valid token; raises 401 otherwise."""
    return await _require_session(_read_token(token, auth_serializer(), TOKEN_LIFETIME))


async def _require_session(data: dict | None) -> dict:
    jti = data.get("jti") if data else None
    if jti:
        # Most checks are answered from the cache and need no thread
        ended = cache_get(f"{_CHECK_PREFIX}{jti}")
        if ended is None:
            ended = await asyncio.to_thread(_session_ended, jti)
        if ended:
            data = None
        else:
            _note_use(jti)
    if data is None:
        raise unauthorized(_INVALID_TOKEN)
    return data


async def get_current_user(authorization: str | None = Header(default=None)) -> dict:
    token = bearer_token(authorization)
    if token is None:
        raise unauthorized("An authentication token is required.")
    return await get_current_user_from_token_async(token)


async def get_mcp_user(request: Request, authorization: str | None = Header(default=None)) -> dict:
    """The user an MCP client works for."""
    token = bearer_token(authorization)
    try:
        return await _require_session(
            _read_token(token, _mcp_serializer(), MCP_TOKEN_LIFETIME) if token else None
        )
    except HTTPException as error:
        origin = public_request_origin(request)
        metadata_url = f"{origin}/.well-known/oauth-protected-resource{settings.api_v1_prefix}/mcp"
        error.headers = {"WWW-Authenticate": f'Bearer resource_metadata="{metadata_url}"'}
        raise


def _touch_is_due(jti: str) -> bool:
    """Whether "last seen" is old enough to be written again; a page load sends many requests at once."""
    now = time.monotonic()
    if now - _last_touch.get(jti, -TOUCH_INTERVAL_S) < TOUCH_INTERVAL_S:
        return False
    if len(_last_touch) >= _MAX_TOUCHES:
        _last_touch.clear()
    _last_touch[jti] = now
    return True


def _write_last_seen(jti: str) -> None:
    from app.repositories.user_sessions import touch_session

    try:
        touch_session(jti)
    except Exception as error:  # noqa: BLE001 - must never fail the request it belongs to
        logger.warning("Could not update when a session was last seen: %s", error)


def _note_use(jti: str) -> None:
    """Write "last seen" without holding up the event loop."""
    if not _touch_is_due(jti):
        return
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        _write_last_seen(jti)
    else:
        loop.run_in_executor(None, _write_last_seen, jti)
