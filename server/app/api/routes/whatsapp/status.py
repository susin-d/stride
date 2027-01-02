"""WhatsApp pairing / status / disconnect routes."""

from fastapi import APIRouter, Depends
from app.db import SqlClient
from app.core.dependencies import resolve_db_client

from app.core.auth import get_current_user
from app.core.errors import service_unavailable
from app.schemas.whatsapp import WhatsAppPairRequest, WhatsAppPairResponse, WhatsAppStatusResponse
from app.services.whatsapp import WhatsAppService, WorkerError

router = APIRouter()


@router.get("/status", response_model=WhatsAppStatusResponse)
async def get_whatsapp_status(current_user: dict = Depends(get_current_user), database: SqlClient = Depends(resolve_db_client)):
    return await WhatsAppService.get_status(database, current_user["uid"])


@router.post("/pair", response_model=WhatsAppPairResponse)
async def initiate_whatsapp_pairing(payload: WhatsAppPairRequest = WhatsAppPairRequest(), current_user: dict = Depends(get_current_user)):
    return await WhatsAppService.initiate_pairing(user_id=current_user["uid"], phone_number=payload.phone_number)


@router.post("/disconnect")
async def disconnect_whatsapp(current_user: dict = Depends(get_current_user), database: SqlClient = Depends(resolve_db_client)):
    try:
        return await WhatsAppService.disconnect(database, current_user["uid"])
    except WorkerError as error:
        raise service_unavailable("Could not disconnect WhatsApp right now. Please try again.") from error
