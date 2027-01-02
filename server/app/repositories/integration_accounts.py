"""Accounts a user linked with one provider that allows several (Gmail, Calendar, Chat, Contacts).

Accounts are dictionaries with an ``id``. Callers encrypt tokens before saving them.
"""

from typing import Any

from app.core.cache import cache_invalidate_prefix
from app.db import SqlClient
from app.db.sql import integration_accounts as accounts_sql
from app.models import IntegrationAccount


class IntegrationAccounts:
    def __init__(self, database: SqlClient, user_id: str, provider: str):
        self._database = database
        self._owner = (user_id, provider)

    def _invalidate(self) -> None:
        user_id, provider = self._owner
        cache_invalidate_prefix(f"integrations:accounts:{provider}:{user_id}")

    def get(self, account_id: str) -> dict[str, Any] | None:
        with self._database.transaction() as session:
            account = accounts_sql.find_account(session, *self._owner, account_id)
            return accounts_sql.account_to_dict(account) if account else None

    def list(self, limit: int | None = None) -> list[dict[str, Any]]:
        with self._database.transaction() as session:
            return [accounts_sql.account_to_dict(a) for a in accounts_sql.list_accounts(session, *self._owner, limit)]

    def get_or_first(self, account_id: str | None = None) -> dict[str, Any] | None:
        """The given account, or the one linked first."""
        if account_id:
            return self.get(account_id)
        return next(iter(self.list(limit=1)), None)

    def save(self, account_id: str, values: dict[str, Any]) -> None:
        """Link the account, or change the given fields when it is linked already."""
        with self._database.transaction() as session:
            account = accounts_sql.find_account(session, *self._owner, account_id)
            if account is None:
                user_id, provider = self._owner
                account = IntegrationAccount(user_id=user_id, provider=provider, account_id=account_id)
                session.add(account)
            accounts_sql.change_account(account, values)
        self._invalidate()

    def update(self, account_id: str, values: dict[str, Any]) -> bool:
        """Change the given fields; does nothing when the account was unlinked meanwhile."""
        with self._database.transaction() as session:
            account = accounts_sql.find_account(session, *self._owner, account_id)
            if account:
                accounts_sql.change_account(account, values)
            changed = account is not None
        if changed:
            self._invalidate()
        return changed

    def delete(self, account_id: str) -> bool:
        with self._database.transaction() as session:
            removed = accounts_sql.delete_accounts(session, *self._owner, account_id) > 0
        if removed:
            self._invalidate()
        return removed

    def delete_all(self) -> None:
        with self._database.transaction() as session:
            accounts_sql.delete_accounts(session, *self._owner)
        self._invalidate()
