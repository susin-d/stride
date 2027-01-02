import asyncio

from fastapi import APIRouter

from app.core.cache import CACHE_TTL_LONG, cache_invalidate_prefix, cached
from app.core.dependencies import CurrentUserId, DbClient
from app.schemas.eve import EveInstructions
from app.services.eve.custom_instructions import load_custom_instructions, save_custom_instructions

router = APIRouter(prefix="/settings/eve-instructions")

_INSTRUCTIONS_PREFIX = "settings:eve-instructions"


@router.get("", response_model=EveInstructions)
@cached(ttl=CACHE_TTL_LONG, prefix=_INSTRUCTIONS_PREFIX)
async def get_instructions(database: DbClient, user_id: CurrentUserId):
    return await asyncio.to_thread(load_custom_instructions, database, user_id)


@router.put("", response_model=EveInstructions)
async def save_instructions(payload: EveInstructions, database: DbClient, user_id: CurrentUserId):
    saved = await asyncio.to_thread(save_custom_instructions, database, user_id, **payload.model_dump())
    cache_invalidate_prefix(f"{_INSTRUCTIONS_PREFIX}:{user_id}")
    return saved
