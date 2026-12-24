"""Accounts linked through OAuth. A user can link several per provider."""

from __future__ import annotations

from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.db.sql.values import json_safe, utc_now
from app.models import IntegrationAccount


def _of(user_id: str, provider: str):
    return IntegrationAccount.user_id == user_id, IntegrationAccount.provider == provider


def account_to_dict(account: IntegrationAccount) -> dict[str, Any]:
    return {**(account.data or {}), "id": account.account_id}


def find_account(session: Session, user_id: str, provider: str, account_id: str) -> IntegrationAccount | None:
    return session.scalar(
        select(IntegrationAccount).where(*_of(user_id, provider), IntegrationAccount.account_id == account_id)
    )


def list_accounts(session: Session, user_id: str, provider: str, limit: int | None) -> list[IntegrationAccount]:
    """The account linked first comes first."""
    statement = (
        select(IntegrationAccount)
        .where(*_of(user_id, provider))
        .order_by(IntegrationAccount.created_at, IntegrationAccount.id)
        .limit(limit)
    )
    return list(session.scalars(statement))


def change_account(account: IntegrationAccount, values: dict[str, Any]) -> None:
    account.data = json_safe({**(account.data or {}), **values})
    account.updated_at = utc_now()


def delete_accounts(session: Session, user_id: str, provider: str, account_id: str | None = None) -> int:
    statement = delete(IntegrationAccount).where(*_of(user_id, provider))
    if account_id is not None:
        statement = statement.where(IntegrationAccount.account_id == account_id)
    return session.execute(statement).rowcount
