"""Upgrading a pre-kanban database keeps finished tasks in the Done column."""

from sqlalchemy import create_engine, text
from sqlalchemy.pool import StaticPool

from app.db.schema_backfills import _add_missing_columns, _backfill_todo_status


def test_completed_tasks_become_done():
    engine = create_engine("sqlite://", poolclass=StaticPool)
    with engine.begin() as conn:
        conn.execute(text("CREATE TABLE todos (id TEXT, completed BOOLEAN)"))
        conn.execute(text("INSERT INTO todos VALUES ('open', 0), ('finished', 1)"))

    for _ in range(2):  # must be safe to run on every start
        _add_missing_columns(engine, True, "todos", [("status", "VARCHAR(32) NOT NULL DEFAULT 'todo'", None)])
        _backfill_todo_status(engine)

    with engine.connect() as conn:
        assert dict(conn.execute(text("SELECT id, status FROM todos")).all()) == {"open": "todo", "finished": "done"}
