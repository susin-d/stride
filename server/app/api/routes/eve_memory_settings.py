import asyncio

from fastapi import APIRouter, Depends
from app.db import SqlClient
from app.core.dependencies import resolve_db_client

from app.core.auth import get_current_user
from app.core.cache import CACHE_TTL_LONG, cache_invalidate_prefix, cached
from app.repositories.settings import save_setting
from app.schemas.eve import EveMemorySettingsResponse, EveMemorySettingsUpdate
from app.services.eve.memory_settings import (
    EVE_MEMORY_SETTINGS_DOC,
    resolve_auto_remember,
)

router = APIRouter(prefix="/settings/eve-memory")

_EVE_MEMORY_SETTINGS_PREFIX = "settings:eve-memory"


def _invalidate_eve_memory_settings(user_id: str) -> None:
    cache_invalidate_prefix(f"{_EVE_MEMORY_SETTINGS_PREFIX}:{user_id}")


@router.get("", response_model=EveMemorySettingsResponse)
@cached(ttl=CACHE_TTL_LONG, prefix=_EVE_MEMORY_SETTINGS_PREFIX)
async def get_eve_memory_settings(
    database: SqlClient = Depends(resolve_db_client),
    user: dict = Depends(get_current_user),
):
    return {"auto_remember": await asyncio.to_thread(resolve_auto_remember, database, user["uid"])}


@router.put("", response_model=EveMemorySettingsResponse)
async def save_eve_memory_settings(
    payload: EveMemorySettingsUpdate,
    database: SqlClient = Depends(resolve_db_client),
    user: dict = Depends(get_current_user),
):
    await asyncio.to_thread(
        save_setting, database, user["uid"], EVE_MEMORY_SETTINGS_DOC, {"auto_remember": payload.auto_remember}
    )
    _invalidate_eve_memory_settings(user["uid"])
    return {"auto_remember": payload.auto_remember}
