"""SQL shared by everything that waits for the user's approval."""

from __future__ import annotations

from typing import Any, TypeVar
from uuid import uuid4

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

Row = TypeVar("Row")


def add_request(session: Session, model: type[Row], user_id: str, **values: Any) -> Row:
    """Store a request; asking for exactly the same again returns the request that already waits."""
    same = [getattr(model, name) == value for name, value in values.items()]
    waiting = session.scalar(select(model).where(model.user_id == user_id, *same).limit(1))
    if waiting:
        return waiting
    row = model(id=uuid4().hex, user_id=user_id, **values)
    session.add(row)
    session.flush()
    return row


def take_request(session: Session, model: type[Row], user_id: str, request_id: str) -> Row | None:
    """Remove and return a request. Only one caller can get it, so it can never be used twice."""
    owned = model.user_id == user_id, model.id == request_id
    row = session.scalar(select(model).where(*owned))
    if not row:
        return None
    session.expunge(row)
    return row if session.execute(delete(model).where(*owned)).rowcount else None


def delete_requests(session: Session, model: type[Row], user_id: str) -> None:
    session.execute(delete(model).where(model.user_id == user_id))
