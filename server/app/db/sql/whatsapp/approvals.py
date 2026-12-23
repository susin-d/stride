"""SQL for messages Eve wants to send, waiting for the user's approval."""

from __future__ import annotations

from typing import Any

from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from app.db.sql.approvals import add_request, delete_requests, take_request
from app.db.sql.whatsapp._shared import as_utc
from app.models import WhatsAppApproval, WhatsAppChat


def _to_dict(approval: WhatsAppApproval) -> dict[str, Any]:
    return {
        "id": approval.id,
        "chat_id": approval.chat_id,
        "content": approval.content,
        "as_eve": approval.as_eve,
        "created_at": as_utc(approval.created_at),
    }


def add_approval(session: Session, user_id: str, chat_id: str, content: str, as_eve: bool) -> dict[str, Any]:
    return _to_dict(add_request(session, WhatsAppApproval, user_id, chat_id=chat_id, content=content, as_eve=as_eve))


def list_approvals(session: Session, user_id: str) -> list[dict[str, Any]]:
    statement = (
        select(WhatsAppApproval, WhatsAppChat.name)
        .outerjoin(
            WhatsAppChat,
            and_(WhatsAppChat.user_id == WhatsAppApproval.user_id, WhatsAppChat.id == WhatsAppApproval.chat_id),
        )
        .where(WhatsAppApproval.user_id == user_id)
        .order_by(WhatsAppApproval.created_at)
    )
    return [{**_to_dict(approval), "chat_name": name} for approval, name in session.execute(statement)]


def take_approval(session: Session, user_id: str, approval_id: str) -> dict[str, Any] | None:
    approval = take_request(session, WhatsAppApproval, user_id, approval_id)
    return _to_dict(approval) if approval else None


def delete_user_approvals(session: Session, user_id: str) -> None:
    delete_requests(session, WhatsAppApproval, user_id)
