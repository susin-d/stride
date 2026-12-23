"""Messages Eve wants to send, waiting for the user's approval."""

from typing import List, Optional

from app.db import SqlClient
from app.db.sql import whatsapp as whatsapp_sql
from app.repositories.whatsapp._shared import transaction
from app.schemas.whatsapp import WhatsAppApprovalResponse


def add_whatsapp_approval(
    database: SqlClient, user_id: str, chat_id: str, content: str, as_eve: bool = False
) -> WhatsAppApprovalResponse:
    with transaction(database) as session:
        return WhatsAppApprovalResponse(**whatsapp_sql.add_approval(session, user_id, chat_id, content, as_eve))


def list_whatsapp_approvals(database: SqlClient, user_id: str) -> List[WhatsAppApprovalResponse]:
    with transaction(database) as session:
        return [WhatsAppApprovalResponse(**row) for row in whatsapp_sql.list_approvals(session, user_id)]


def take_whatsapp_approval(database: SqlClient, user_id: str, approval_id: str) -> Optional[WhatsAppApprovalResponse]:
    """Remove and return a request, so that it can be used only once."""
    with transaction(database) as session:
        row = whatsapp_sql.take_approval(session, user_id, approval_id)
    return WhatsAppApprovalResponse(**row) if row else None
