"""Phone calls Eve wants to place, waiting for the user's approval."""

from typing import List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import SqlClient
from app.db.sql.approvals import add_request, delete_requests, take_request
from app.models import CallApproval
from app.schemas.call import CallApprovalResponse


def add_call_approval(
    database: SqlClient, user_id: str, phone_number: str, message: str, from_eve: bool = False
) -> CallApprovalResponse:
    with Session(database._sync_engine) as session, session.begin():
        row = add_request(session, CallApproval, user_id, phone_number=phone_number, message=message, from_eve=from_eve)
        return CallApprovalResponse.model_validate(row)


def list_call_approvals(database: SqlClient, user_id: str) -> List[CallApprovalResponse]:
    statement = select(CallApproval).where(CallApproval.user_id == user_id).order_by(CallApproval.created_at)
    with Session(database._sync_engine) as session:
        return [CallApprovalResponse.model_validate(row) for row in session.scalars(statement)]


def take_call_approval(database: SqlClient, user_id: str, approval_id: str) -> Optional[CallApprovalResponse]:
    """Remove and return a request, so that it can be used only once."""
    with Session(database._sync_engine) as session, session.begin():
        row = take_request(session, CallApproval, user_id, approval_id)
        return CallApprovalResponse.model_validate(row) if row else None


def delete_call_approvals(database: SqlClient, user_id: str) -> None:
    with Session(database._sync_engine) as session, session.begin():
        delete_requests(session, CallApproval, user_id)
