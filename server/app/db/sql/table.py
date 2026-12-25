"""Reading and writing one user's rows of a table.

A ``Table`` says which fields callers may write and how a row looks as a dictionary. Everything else,
such as ownership, soft delete, ordering and paging, works the same for all tables and lives here.
"""

from __future__ import annotations

from collections.abc import Callable, Collection, Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy import Select, and_, delete, func, or_, select
from sqlalchemy.orm import Session

from app.db.sql.values import column_value, utc_now


@dataclass(frozen=True)
class Table:
    model: type
    to_dict: Callable[[Any], dict[str, Any]]
    # Fields that callers may write; all others are ignored.
    writable: frozenset[str]
    # Names used by the API for columns that are called differently.
    aliases: Mapping[str, str] = field(default_factory=dict)

    @property
    def soft_deletes(self) -> bool:
        return hasattr(self.model, "deleted")

    def column_name(self, name: str) -> str:
        return self.aliases.get(name, name)

    def _column(self, name: str):
        attribute = getattr(self.model, self.column_name(name), None)
        if attribute is None:
            raise ValueError(f"{self.model.__tablename__} has no field {name!r}")
        return attribute

    def find(self, session: Session, user_id: str, row_id: str, include_deleted: bool = False) -> Any | None:
        row = session.get(self.model, row_id)
        if row is None or row.user_id != user_id:
            return None
        if self.soft_deletes and row.deleted and not include_deleted:
            return None
        return row

    def _select(self, user_id: str, equals: Mapping[str, Any], *columns: Any) -> Select:
        statement = select(*(columns or (self.model,))).where(self.model.user_id == user_id)
        if self.soft_deletes:
            statement = statement.where(self.model.deleted.is_(False))
        for name, value in equals.items():
            statement = statement.where(self._column(name) == value)
        return statement

    def list(
        self,
        session: Session,
        user_id: str,
        *,
        order_by: str = "created_at",
        descending: bool = True,
        limit: int | None = None,
        **equals: Any,
    ) -> list[Any]:
        columns = (self._column(order_by), self.model.id)
        statement = self._select(user_id, equals).order_by(*(c.desc() if descending else c.asc() for c in columns))
        return list(session.scalars(statement.limit(limit)))

    def find_many(self, session: Session, user_id: str, row_ids: Collection[str]) -> list[Any]:
        return list(session.scalars(self._select(user_id, {}).where(self.model.id.in_(row_ids))))

    def search(self, session: Session, user_id: str, names: Iterable[str], text: str, limit: int) -> list[Any]:
        """The newest rows with the text in one of the fields."""
        contains = or_(*(self._column(name).icontains(text, autoescape=True) for name in names))
        statement = self._select(user_id, {}).where(contains) if text else self._select(user_id, {})
        newest_first = (self.model.created_at.desc(), self.model.id.desc())
        return list(session.scalars(statement.order_by(*newest_first).limit(limit)))

    def count(self, session: Session, user_id: str, **equals: Any) -> int:
        return session.scalar(self._select(user_id, equals, func.count(self.model.id)))

    def count_by(self, session: Session, user_id: str, name: str, **equals: Any) -> dict[Any, int]:
        """How many rows there are for each value of a field."""
        column = self._column(name)
        statement = self._select(user_id, equals, column, func.count(self.model.id)).group_by(column)
        return dict(session.execute(statement).tuples().all())

    def page(self, session: Session, user_id: str, order_by: str, limit: int, after_id: str | None) -> list[Any]:
        """The newest rows by ``order_by``, starting behind the row ``after_id``."""
        column = self._column(order_by)
        statement = self._select(user_id, {})
        last = self.find(session, user_id, after_id, include_deleted=True) if after_id else None
        if last is not None:
            value = getattr(last, self.column_name(order_by))
            statement = statement.where(or_(column < value, and_(column == value, self.model.id < last.id)))
        return list(session.scalars(statement.order_by(column.desc(), self.model.id.desc()).limit(limit)))

    def _write(self, row: Any, values: Mapping[str, Any]) -> None:
        columns = self.model.__mapper__.columns
        for name, value in values.items():
            column_name = self.column_name(name)
            if column_name not in self.writable:
                continue
            column = columns[column_name]
            if value is None and not column.nullable:
                continue  # the column keeps its value, or gets its default
            setattr(row, column_name, column_value(column, value))

    def insert(self, session: Session, user_id: str, values: Mapping[str, Any], row_id: str | None = None) -> Any:
        row = self.model(user_id=user_id)
        if row_id:
            row.id = row_id
        self._write(row, values)
        session.add(row)
        session.flush()
        return row

    def change(self, session: Session, row: Any, values: Mapping[str, Any]) -> Any:
        self._write(row, values)
        row.updated_at = utc_now()
        session.flush()
        return row

    def mark_deleted(self, session: Session, row: Any, deleted: bool) -> None:
        row.deleted = deleted
        if hasattr(row, "deleted_at"):
            row.deleted_at = utc_now() if deleted else None
        row.updated_at = utc_now()
        session.flush()

    def delete(self, session: Session, user_id: str, row_id: str | None = None) -> int:
        """Remove one row for good, or all rows of the user without ``row_id``; returns how many."""
        statement = delete(self.model).where(self.model.user_id == user_id)
        if row_id is not None:
            statement = statement.where(self.model.id == row_id)
        return session.execute(statement).rowcount
