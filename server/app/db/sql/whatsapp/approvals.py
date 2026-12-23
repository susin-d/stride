"""SQL for messages Eve wants to send, waiting for the user's approval."""

from __future__ import annotations

from typing import Any
from uuid import uuid4

from sqlalchemy import and_, delete, select
from sqlalchemy.orm import Session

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
    """Store a request; asking for the same message again returns the request that already waits."""
    waiting = session.scalar(
        select(WhatsAppApproval).where(
            WhatsAppApproval.user_id == user_id,
            WhatsAppApproval.chat_id == chat_id,
            WhatsAppApproval.content == content,
            WhatsAppApproval.as_eve == as_eve,
        )
    )
    if waiting:
        return _to_dict(waiting)
    approval = WhatsAppApproval(id=uuid4().hex, user_id=user_id, chat_id=chat_id, content=content, as_eve=as_eve)
    session.add(approval)
    session.flush()
    return _to_dict(approval)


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
    """Remove and return a request. Only one caller can get it, so it can never be used twice."""
    owned = WhatsAppApproval.user_id == user_id, WhatsAppApproval.id == approval_id
    approval = session.scalar(select(WhatsAppApproval).where(*owned))
    if not approval:
        return None
    found = _to_dict(approval)
    removed = session.execute(delete(WhatsAppApproval).where(*owned).execution_options(synchronize_session=False))
    return found if removed.rowcount else None


def delete_user_approvals(session: Session, user_id: str) -> None:
    session.execute(delete(WhatsAppApproval).where(WhatsAppApproval.user_id == user_id))
