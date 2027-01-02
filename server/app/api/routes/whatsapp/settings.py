"""WhatsApp settings routes."""

import asyncio

from fastapi import APIRouter, Depends
from app.db import SqlClient
from app.core.dependencies import resolve_db_client

from app.core.auth import get_current_user
from app.core.cache import CACHE_TTL_LONG, cache_invalidate_prefix, cached
from app.repositories import whatsapp as whatsapp_repo
from app.schemas.whatsapp import WhatsAppSettings, WhatsAppSettingsUpdate

router = APIRouter()

_WHATSAPP_SETTINGS_PREFIX = "whatsapp:settings"


@router.get("/settings", response_model=WhatsAppSettings)
@cached(ttl=CACHE_TTL_LONG, prefix=_WHATSAPP_SETTINGS_PREFIX)
async def get_whatsapp_settings(
    current_user: dict = Depends(get_current_user),
    database: SqlClient = Depends(resolve_db_client),
):
    return await asyncio.to_thread(whatsapp_repo.get_whatsapp_settings, database, current_user["uid"])


@router.put("/settings", response_model=WhatsAppSettings)
async def update_whatsapp_settings(
    payload: WhatsAppSettingsUpdate,
    current_user: dict = Depends(get_current_user),
    database: SqlClient = Depends(resolve_db_client),
):
    def _update_sync() -> WhatsAppSettings:
        uid = current_user["uid"]
        with database.batch_transaction(uid):
            settings_obj = whatsapp_repo.get_whatsapp_settings(database, uid)
            update_data = payload.model_dump(exclude_unset=True)
            updated = settings_obj.model_copy(update=update_data)
            whatsapp_repo.save_whatsapp_settings(database, uid, updated)
            return updated

    updated = await asyncio.to_thread(_update_sync)
    cache_invalidate_prefix(f"{_WHATSAPP_SETTINGS_PREFIX}:{current_user['uid']}")
    return updated
