"""Routes for phone calls Eve wants to place: list, approve and discard."""

from fastapi import APIRouter, Depends, status

from app.core.auth import get_current_user
from app.core.errors import bad_gateway, not_found
from app.db import SqlClient
from app.core.dependencies import resolve_db_client
from app.schemas.call import CallApprovalResponse, CallResponse
from app.services.twilio import approvals
from app.services.twilio.client import TwilioError

_NOT_WAITING = "This call is no longer waiting for approval."

router = APIRouter(prefix="/calls/approvals")


@router.get("", response_model=list[CallApprovalResponse])
async def list_approvals(database: SqlClient = Depends(resolve_db_client), user: dict = Depends(get_current_user)):
    return await approvals.list_waiting(database, user["uid"])


@router.post("/{approval_id}/approve", response_model=CallResponse)
async def approve_call(approval_id: str, database: SqlClient = Depends(resolve_db_client), user: dict = Depends(get_current_user)):
    try:
        call = await approvals.approve(database, user["uid"], approval_id)
    except TwilioError as error:
        raise bad_gateway(f"The call could not be placed. {error}") from error
    if not call:
        raise not_found(_NOT_WAITING)
    return call


@router.delete("/{approval_id}", status_code=status.HTTP_204_NO_CONTENT)
async def discard_call(approval_id: str, database: SqlClient = Depends(resolve_db_client), user: dict = Depends(get_current_user)):
    if not await approvals.discard(database, user["uid"], approval_id):
        raise not_found(_NOT_WAITING)
