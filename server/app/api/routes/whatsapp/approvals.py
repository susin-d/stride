"""WhatsApp routes for messages Eve wants to send: list, approve and discard."""

from typing import List

from fastapi import APIRouter, Depends, status

from app.core.auth import get_current_user
from app.core.errors import not_found
from app.db import SqlClient
from app.core.dependencies import resolve_db_client
from app.schemas.whatsapp import WhatsAppApprovalResponse, WhatsAppMessageResponse
from app.services.whatsapp import approvals

_NOT_WAITING = "This message is no longer waiting for approval."

router = APIRouter()


@router.get("/approvals", response_model=List[WhatsAppApprovalResponse])
async def list_approvals(current_user: dict = Depends(get_current_user), database: SqlClient = Depends(resolve_db_client)):
    return await approvals.list_waiting(database, current_user["uid"])


@router.post("/approvals/{approval_id}/approve", response_model=WhatsAppMessageResponse)
async def approve_message(approval_id: str, current_user: dict = Depends(get_current_user), database: SqlClient = Depends(resolve_db_client)):
    message = await approvals.approve(database, current_user["uid"], approval_id)
    if not message:
        raise not_found(_NOT_WAITING)
    return message


@router.delete("/approvals/{approval_id}", status_code=status.HTTP_204_NO_CONTENT)
async def discard_message(approval_id: str, current_user: dict = Depends(get_current_user), database: SqlClient = Depends(resolve_db_client)):
    if not await approvals.discard(database, current_user["uid"], approval_id):
        raise not_found(_NOT_WAITING)
