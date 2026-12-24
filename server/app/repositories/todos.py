"""Tasks."""

from datetime import datetime

from app.db import SqlClient
from app.db.sql.todos import TODOS
from app.repositories.user_rows import UserRows
from app.schemas.todo import TodoCreate, TodoResponse, TodoUpdate

LIST_LIMIT = 100


def _rows(database: SqlClient, user_id: str) -> UserRows:
    return UserRows(database, TODOS, user_id)


def list_todos(database: SqlClient, user_id: str, limit: int | None = LIST_LIMIT) -> list[TodoResponse]:
    """The newest todos, or all without a limit."""
    return [TodoResponse(**row) for row in _rows(database, user_id).list(limit=limit)]


def list_open_todos(database: SqlClient, user_id: str) -> list[TodoResponse]:
    """Every task that is not done, however old, newest first."""
    return [TodoResponse(**row) for row in _rows(database, user_id).list(completed=False)]


def count_completed(database: SqlClient, user_id: str) -> int:
    return _rows(database, user_id).count(completed=True)


def list_todos_page(database: SqlClient, user_id: str, cursor: str | None, limit: int):
    rows, next_cursor, has_more = _rows(database, user_id).page(cursor, limit)
    return [TodoResponse(**row) for row in rows], next_cursor, has_more


def get_todo(database: SqlClient, user_id: str, todo_id: str) -> TodoResponse | None:
    row = _rows(database, user_id).get(todo_id)
    return TodoResponse(**row) if row else None


def create_todo(database: SqlClient, user_id: str, todo: TodoCreate) -> TodoResponse:
    return TodoResponse(**_rows(database, user_id).create(todo.model_dump()))


def update_todo(database: SqlClient, user_id: str, todo_id: str, changes: TodoUpdate) -> TodoResponse | None:
    row = _rows(database, user_id).update(todo_id, changes.model_dump(exclude_unset=True))
    return TodoResponse(**row) if row else None


def delete_todo(database: SqlClient, user_id: str, todo_id: str) -> bool:
    return _rows(database, user_id).soft_delete(todo_id)


def deleted_at(database: SqlClient, user_id: str, todo_id: str) -> datetime | None:
    row = _rows(database, user_id).get(todo_id, include_deleted=True)
    return datetime.fromisoformat(row["deleted_at"]) if row and row["deleted_at"] else None


def restore_todo(database: SqlClient, user_id: str, todo_id: str) -> bool:
    return _rows(database, user_id).restore(todo_id)
