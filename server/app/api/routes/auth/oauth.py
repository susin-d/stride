"""Google OAuth authentication: login redirect and callback."""

import asyncio
from urllib.parse import urlencode, urlparse

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from itsdangerous import BadSignature

from app.api.routes.auth._shared import _send_welcome_email_best_effort, state_serializer
from app.core.auth import create_session_token, forget_session_checks
from app.core.config import settings
from app.core.cors import is_trusted_origin
from app.core.errors import bad_request, service_unavailable
from app.core.http import create_async_client
from app.core.script_json import script_json
from app.core.threads import run_slow
from app.db import SqlClient
from app.core.dependencies import resolve_db_client
from app.repositories.user_sessions import revoke_all_sessions
from app.repositories.users import get_or_create_google_user

router = APIRouter(prefix="/auth")

_STATE_ACTION = "google-auth"
_STATE_MAX_AGE_S = 600

_ANDROID = "android"
_TAURI = "tauri"
_PLATFORM_ALIASES = {
    "capacitor": _ANDROID,
    "com.stride.app": _ANDROID,
    "desktop": _TAURI,
    "app.stride.workspace": _TAURI,
}
# How the origin of a native app starts, for clients that do not name their platform
_NATIVE_ORIGINS = {
    "capacitor://": _ANDROID,
    "com.stride.app://": _ANDROID,
    "tauri://": _TAURI,
    "app.stride.workspace://": _TAURI,
    "https://tauri.localhost": _TAURI,
}


def _client_origin(raw: str) -> str:
    """The origin the login token will be sent to, or our own site when that one is not ours."""
    try:
        parsed = urlparse(raw)
    except ValueError:
        return settings.frontend_url
    origin = f"{parsed.scheme}://{parsed.netloc}"
    return origin if is_trusted_origin(origin) else settings.frontend_url


def _platform(name: str | None, origin: str) -> str:
    """``android``, ``tauri``, or an empty string for the web."""
    name = (name or "").strip().lower()
    name = _PLATFORM_ALIASES.get(name, name)
    if name:
        return name if name in (_ANDROID, _TAURI) else ""
    return next((platform for start, platform in _NATIVE_ORIGINS.items() if origin.startswith(start)), "")


@router.get("/google/login")
async def google_login(
    request: Request,
    origin: str | None = None,
    device_id: str | None = None,
    device_name: str | None = None,
    platform: str | None = None,
):
    if not settings.google_oauth_client_id:
        raise service_unavailable("Google OAuth is not configured on the server.")

    headers = request.headers
    client_origin = _client_origin(
        origin or headers.get("referer") or headers.get("origin") or settings.frontend_url
    )
    # Signed, so the callback can trust it: which device asked, and where to return to.
    state = {
        "action": _STATE_ACTION,
        "origin": client_origin,
        "did": (device_id or headers.get("X-Device-Id") or "")[:64],
        "dname": (device_name or headers.get("X-Device-Name") or "")[:255],
        "platform": _platform(platform or headers.get("X-Platform"), client_origin),
    }
    query = urlencode(
        {
            "client_id": settings.google_oauth_client_id,
            "redirect_uri": settings.auth_google_callback_url,
            "response_type": "code",
            "scope": "openid email profile",
            "access_type": "online",
            "state": state_serializer().dumps({name: value for name, value in state.items() if value}),
            "prompt": "select_account",
        },
    )
    return {"url": f"https://accounts.google.com/o/oauth2/v2/auth?{query}"}


async def _fetch_google_user(code: str) -> dict:
    async with create_async_client() as client:
        token_response = await client.post(
            "https://oauth2.googleapis.com/token",
            data={
                "client_id": settings.google_oauth_client_id,
                "client_secret": settings.google_oauth_client_secret,
                "code": code,
                "grant_type": "authorization_code",
                "redirect_uri": settings.auth_google_callback_url,
            },
        )
        if token_response.status_code != 200:
            raise bad_request("Failed to exchange authorization code with Google.")
        userinfo_response = await client.get(
            "https://www.googleapis.com/oauth2/v3/userinfo",
            headers={"Authorization": f"Bearer {token_response.json()['access_token']}"},
        )
    if userinfo_response.status_code != 200:
        raise bad_request("Failed to fetch Google user profile.")
    google_user = userinfo_response.json()
    if not google_user.get("email"):
        raise bad_request("Google account did not return an email address.")
    # The account is found by its address, so an address nobody checked could belong to someone else
    if google_user.get("email_verified") is False:
        raise bad_request("Verify the email address of your Google account first.")
    return google_user


def _app_link(platform: str, token: str, user: dict, is_new: bool) -> str:
    """Opens the native app. Its listeners read the token from the query or from the fragment."""
    details = {"token": token, "uid": user["uid"], "onboarding": int(is_new)}
    if platform == _ANDROID:
        scheme = settings.native_app_scheme_android
        details["email"] = user["email"]
    else:
        scheme = settings.native_app_scheme_tauri
    return f"{scheme}://auth?{urlencode(details)}#token={token}"


def _login_page(origin: str, token: str, user: dict, is_new: bool) -> str:
    """Hands the token to the page that opened this popup, or goes there with it in the fragment.

    A fragment is never sent to a server, and ``consumeAuthTokenFromHash()`` removes it at once.
    """
    auth_data = {
        "token": token,
        "user": {
            "uid": user["uid"],
            "email": user["email"],
            "displayName": user["display_name"],
            "emailVerified": True,
        },
    }
    redirect_target = f"{origin.rstrip('/')}{'/onboarding' if is_new else '/'}#token={token}"
    return f"""
    <!DOCTYPE html>
    <html>
      <head>
        <title>Authentication Successful</title>
      </head>
      <body>
        <script>
          const authData = {script_json(auth_data)};
          const targetOrigin = {script_json(origin)};
          const redirectTarget = {script_json(redirect_target)};
          let delivered = false;
          try {{
            if (window.opener) {{
              window.opener.postMessage({{ type: "STRIDE_AUTH_SUCCESS", data: authData }}, targetOrigin);
              delivered = true;
              setTimeout(() => {{ try {{ window.close(); }} catch(e) {{}} }}, 150);
            }}
          }} catch (e) {{}}
          if (!delivered) {{
            window.location.replace(redirectTarget);
          }}
        </script>
        <p>Authentication successful. Redirecting to Stride...</p>
      </body>
    </html>
    """


@router.get("/google/callback", response_class=HTMLResponse)
async def google_callback(
    code: str = Query(...),
    state: str = Query(...),
    database: SqlClient = Depends(resolve_db_client),
):
    try:
        state_data = state_serializer().loads(state, max_age=_STATE_MAX_AGE_S)
    except BadSignature:  # includes expired states
        raise bad_request("Google OAuth state token is invalid or expired.") from None
    if not isinstance(state_data, dict) or state_data.get("action") != _STATE_ACTION:
        raise bad_request("Google OAuth state token is invalid or expired.")
    if not settings.google_oauth_client_id or not settings.google_oauth_client_secret:
        raise service_unavailable("Google OAuth is not properly configured.")

    google_user = await _fetch_google_user(code)
    email = google_user["email"]
    name = google_user.get("name") or google_user.get("given_name") or email.split("@")[0]
    user_record = await asyncio.to_thread(
        get_or_create_google_user, database=database, email=email, name=name, picture=google_user.get("picture")
    )
    if user_record.get("password_dropped"):
        await asyncio.to_thread(revoke_all_sessions, user_record["uid"])
        await asyncio.to_thread(forget_session_checks)
    user = {
        "uid": user_record["uid"],
        "email": user_record["email"],
        "display_name": user_record.get("display_name") or name,
    }
    is_new = bool(user_record.get("is_new"))
    if is_new:
        await run_slow(_send_welcome_email_best_effort, user["email"], user["display_name"])

    token = await asyncio.to_thread(
        create_session_token, user, device_id=state_data.get("did"), device_name=state_data.get("dname")
    )
    origin = _client_origin(state_data.get("origin") or "")
    platform = _platform(state_data.get("platform"), origin)
    if platform:
        return RedirectResponse(url=_app_link(platform, token, user, is_new), status_code=302)
    return HTMLResponse(content=_login_page(origin, token, user, is_new))
