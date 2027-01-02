"""TOTP two-factor authentication routes (/api/v1/auth/2fa/*)."""

from __future__ import annotations

import asyncio

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.core.auth import get_current_user
from app.core.dependencies import CurrentUserId, DbClient
from app.core.errors import bad_request
from app.services import totp as totp_service

router = APIRouter(prefix="/auth/2fa")


class TwoFactorCodeRequest(BaseModel):
    code: str = Field(..., min_length=4, max_length=32)


@router.get("/status")
async def get_two_factor_status(database: DbClient, user_id: CurrentUserId):
    return await asyncio.to_thread(totp_service.get_2fa_status, database, user_id)


@router.post("/setup")
async def setup_two_factor(database: DbClient, user: dict = Depends(get_current_user)):
    return await asyncio.to_thread(
        totp_service.begin_2fa_setup, database, user["uid"], user.get("email") or user["uid"]
    )


@router.post("/enable")
async def enable_two_factor(payload: TwoFactorCodeRequest, database: DbClient, user_id: CurrentUserId):
    backup_codes = await asyncio.to_thread(totp_service.enable_2fa, database, user_id, payload.code)
    if backup_codes is None:
        raise bad_request("Invalid verification code or setup not started.")
    return {"enabled": True, "backup_codes": backup_codes}


@router.post("/verify")
async def verify_two_factor(payload: TwoFactorCodeRequest, database: DbClient, user_id: CurrentUserId):
    valid = await asyncio.to_thread(totp_service.verify_2fa_challenge, database, user_id, payload.code)
    if not valid:
        raise bad_request("Invalid two-factor authentication code.")
    return {"verified": True}


@router.post("/disable")
async def disable_two_factor(payload: TwoFactorCodeRequest, database: DbClient, user_id: CurrentUserId):
    ok = await asyncio.to_thread(totp_service.disable_2fa, database, user_id, payload.code)
    if not ok:
        raise bad_request("Invalid verification code.")
    return {"enabled": False}
