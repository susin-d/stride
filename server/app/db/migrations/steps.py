"""One-time data changes, applied in order and recorded in ``schema_migrations``.

Columns, tables and indexes need no entry here: change the model instead.
Append new steps at the end and never edit or renumber one that has shipped.
Statements must work on both PostgreSQL and SQLite.
"""

from typing import NamedTuple


class Step(NamedTuple):
    version: str
    statements: tuple[str, ...]


STEPS: tuple[Step, ...] = (
    Step("0001_calls_default_provider", ("UPDATE calls SET provider = 'in_app' WHERE provider IS NULL",)),
    # Tasks finished before the kanban board existed belong in its Done column.
    Step("0002_todos_status_from_completed", ("UPDATE todos SET status = 'done' WHERE completed AND status <> 'done'",)),
)
