import asyncio
import logging
from urllib.parse import quote

from fastapi import APIRouter, Depends, Query
from fastapi.responses import RedirectResponse
from app.db import get_db_client, SqlClient

from app.core.auth import get_current_user
from app.core.cache import CACHE_TTL_LONG, cache_invalidate_prefix, snapshot_read
from app.core.config import settings
from app.core.errors import service_unavailable
from app.repositories.settings import delete_integration, load_integration, save_integration
from app.services.github import fetch_github_data
from app.services.oauth import (
    build_github_authorize_url,
    decrypt_token,
    encrypt_token,
    exchange_code,
    format_oauth_error,
    github_state_serializer,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/integrations/github")

PROVIDER = "github"
GITHUB_SCOPES = "read:user repo"


@router.get("/authorize")
def authorize_github(user: dict = Depends(get_current_user)):
    try:
        state = github_state_serializer().dumps({"uid": user["uid"]})
    except RuntimeError as error:
        raise service_unavailable(str(error)) from None
    url = build_github_authorize_url(
        settings.github_oauth_callback_url,
        GITHUB_SCOPES,
        state,
    )
    return {"url": url}


@router.get("/callback")
async def github_callback(
    code: str = Query(),
    state: str = Query(),
    database: SqlClient = Depends(get_db_client),
):
    try:
        user_id = github_state_serializer().loads(state, max_age=600)["uid"]
        token_data = await exchange_code(code)
        await asyncio.to_thread(
            save_integration,
            database,
            user_id,
            PROVIDER,
            {
                "access_token": encrypt_token(token_data["access_token"]),
                "scope": token_data.get("scope", ""),
            },
        )
        _github_status_invalidate(user_id)
    except Exception as error:
        logger.error("GitHub OAuth callback error: %s", error, exc_info=True)
        reason = quote(format_oauth_error(error, "GitHub"))
        return RedirectResponse(
            f"{settings.frontend_url}/app/setting?github=error&reason={reason}",
            status_code=302,
        )
    return RedirectResponse(
        f"{settings.frontend_url}/app/setting?github=connected",
        status_code=302,
    )


_github_status_cache: dict[str, tuple[float, dict]] = {}
_GITHUB_STATUS_TTL = 30

def _github_status_get(uid: str):
    import time
    e = _github_status_cache.get(uid)
    if e and e[0] > time.monotonic():
        return e[1]
    return None

def _github_status_set(uid: str, data: dict):
    import time
    _github_status_cache[uid] = (time.monotonic() + _GITHUB_STATUS_TTL, data)

def _github_status_invalidate(uid: str):
    _github_status_cache.pop(uid, None)
    cache_invalidate_prefix(f"github:data:{uid}")


@router.get("/status")
async def github_status(
    database: SqlClient = Depends(get_db_client),
    user: dict = Depends(get_current_user),
):
    cached = _github_status_get(user["uid"])
    if cached is not None:
        return cached
    result = {"connected": await asyncio.to_thread(load_integration, database, user["uid"], PROVIDER) is not None}
    _github_status_set(user["uid"], result)
    return result


@router.get("/data")
async def github_data(
    database: SqlClient = Depends(get_db_client),
    user: dict = Depends(get_current_user),
    repository_limit: int = Query(default=100, ge=1, le=100),
    include_stats: bool = Query(default=True),
):
    try:
        snapshot_key = f"github:data:{user['uid']}:{repository_limit}:{include_stats}"

        async def load_snapshot():
            integration = await asyncio.to_thread(load_integration, database, user["uid"], PROVIDER) or {}
            access_token_enc = integration.get("access_token")
            if not access_token_enc:
                return {"connected": False, "github": None, "repositories": []}
            token = decrypt_token(access_token_enc)
            data = await fetch_github_data(token, repository_limit, include_stats)
            return {"connected": True, **data}

        snapshot = await snapshot_read(
            snapshot_key,
            load_snapshot,
            {"connected": False, "github": None, "repositories": []},
            fresh_ttl=60,
            stale_ttl=CACHE_TTL_LONG,
        )
        return snapshot
    except Exception as error:
        logger.warning("GitHub data fetch failed or disabled: %s", error)
        return {"connected": False, "github": None, "repositories": []}


@router.delete("", status_code=204)
def disconnect_github(
    database: SqlClient = Depends(get_db_client),
    user: dict = Depends(get_current_user),
):
    delete_integration(database, user["uid"], PROVIDER)
    _github_status_invalidate(user["uid"])
