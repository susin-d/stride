import asyncio

from fastapi import APIRouter

from app.core.dependencies import CurrentUserId, DbClient
from app.schemas.eve import EveInstructions
from app.services.eve.custom_instructions import load_custom_instructions, save_custom_instructions

router = APIRouter(prefix="/settings/eve-instructions")


@router.get("", response_model=EveInstructions)
async def get_instructions(database: DbClient, user_id: CurrentUserId):
    return await asyncio.to_thread(load_custom_instructions, database, user_id)


@router.put("", response_model=EveInstructions)
async def save_instructions(payload: EveInstructions, database: DbClient, user_id: CurrentUserId):
    return await asyncio.to_thread(save_custom_instructions, database, user_id, **payload.model_dump())
