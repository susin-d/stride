"""One user's rows of a table, as dictionaries. Each call is one transaction."""

from __future__ import annotations

from collections.abc import Collection, Iterable
from typing import Any

from app.core.errors import bad_request
from app.core.pagination import decode_cursor, encode_cursor
from app.core.rls import set_rls_user
from app.db import SqlClient
from app.db.sql.table import Table


class UserRows:
    def __init__(self, database: SqlClient, table: Table, user_id: str):
        self._database = database
        self._table = table
        self._user_id = user_id

    def _run(self, work):
        with self._database.transaction() as session:
            set_rls_user(session, self._user_id)
            return work(session)

    def get(self, row_id: str, include_deleted: bool = False) -> dict[str, Any] | None:
        def work(session):
            row = self._table.find(session, self._user_id, row_id, include_deleted)
            return self._table.to_dict(row) if row else None

        return self._run(work)

    def list(self, **options: Any) -> list[dict[str, Any]]:
        """Options are those of ``Table.list``: order_by, descending, limit, and fields that must match."""
        return self._run(
            lambda session: [self._table.to_dict(r) for r in self._table.list(session, self._user_id, **options)]
        )

    def get_many(self, row_ids: Collection[str]) -> list[dict[str, Any]]:
        """Those of these rows that exist, in no particular order."""
        return self._run(
            lambda session: [self._table.to_dict(r) for r in self._table.find_many(session, self._user_id, row_ids)]
        )

    def search(self, names: Iterable[str], text: str, limit: int) -> list[dict[str, Any]]:
        """The newest rows with the text in one of the fields."""
        return self._run(
            lambda session: [
                self._table.to_dict(r) for r in self._table.search(session, self._user_id, names, text, limit)
            ]
        )

    def count(self, **equals: Any) -> int:
        """How many rows match, without reading them."""
        return self._run(lambda session: self._table.count(session, self._user_id, **equals))

    def count_by(self, name: str, **equals: Any) -> dict[Any, int]:
        """How many rows there are for each value of a field."""
        return self._run(lambda session: self._table.count_by(session, self._user_id, name, **equals))

    def page(self, cursor: str | None, limit: int, order_by: str = "created_at"):
        """Newest first. Returns the rows, the next cursor and whether there is more."""
        try:
            after_id = decode_cursor(cursor)
        except ValueError as error:
            raise bad_request("Invalid pagination cursor.") from error
        rows = self._run(
            lambda session: [
                self._table.to_dict(r)
                for r in self._table.page(session, self._user_id, order_by, limit + 1, after_id)
            ]
        )
        has_more = len(rows) > limit
        rows = rows[:limit]
        return rows, encode_cursor(rows[-1]["id"]) if has_more else None, has_more

    def create(self, values: dict[str, Any], row_id: str | None = None) -> dict[str, Any]:
        return self._run(
            lambda session: self._table.to_dict(self._table.insert(session, self._user_id, values, row_id))
        )

    def update(self, row_id: str, changes: dict[str, Any]) -> dict[str, Any] | None:
        """Returns the changed row, or None when the user has no such row."""

        def work(session):
            row = self._table.find(session, self._user_id, row_id)
            return self._table.to_dict(self._table.change(session, row, changes)) if row else None

        return self._run(work)

    def save(self, row_id: str, values: dict[str, Any]) -> dict[str, Any]:
        """Change the row, or create it with this id."""

        def work(session):
            row = session.get(self._table.model, row_id)
            if row is None:
                return self._table.to_dict(self._table.insert(session, self._user_id, values, row_id))
            if row.user_id != self._user_id:
                raise PermissionError("Not owner")
            return self._table.to_dict(self._table.change(session, row, values))

        return self._run(work)

    def _mark(self, row_id: str, deleted: bool) -> bool:
        def work(session):
            row = self._table.find(session, self._user_id, row_id, include_deleted=True)
            if row is None:
                return False
            self._table.mark_deleted(session, row, deleted)
            return True

        return self._run(work)

    def soft_delete(self, row_id: str) -> bool:
        return self._mark(row_id, True)

    def soft_delete_active(self, row_id: str) -> bool:
        """Soft-delete only when the row exists and is not already deleted."""

        def work(session):
            row = self._table.find(session, self._user_id, row_id)
            if row is None:
                return False
            self._table.mark_deleted(session, row, True)
            return True

        return self._run(work)

    def restore(self, row_id: str) -> bool:
        return self._mark(row_id, False)

    def restore_and_get(self, row_id: str) -> dict[str, Any] | None:
        """Restore a soft-deleted row and return it in a single transaction."""

        def work(session):
            row = self._table.find(session, self._user_id, row_id, include_deleted=True)
            if row is None:
                return None
            self._table.mark_deleted(session, row, False)
            return self._table.to_dict(row)

        return self._run(work)

    def delete(self, row_id: str) -> bool:
        """Remove the row for good."""
        return self._run(lambda session: self._table.delete(session, self._user_id, row_id)) > 0

    def delete_all(self) -> int:
        return self._run(lambda session: self._table.delete(session, self._user_id))
