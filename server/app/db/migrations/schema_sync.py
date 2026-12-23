"""Adds columns that exist on the models but not yet in the database."""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any

from sqlalchemy import Column, Connection, MetaData, inspect
from sqlalchemy.schema import CreateColumn


class MigrationError(RuntimeError):
    """A model change that cannot be applied without a decision from a developer."""


def _literal(value: Any, dialect_name: str) -> str:
    if isinstance(value, bool):
        return "TRUE" if value else "FALSE"
    if isinstance(value, (int, float)):
        return repr(value)
    if isinstance(value, datetime):
        # SQLite only accepts constant defaults when adding a column
        if dialect_name == "postgresql":
            return "CURRENT_TIMESTAMP"
        value = value.isoformat(sep=" ")
    elif isinstance(value, (list, dict)):
        value = json.dumps(value)
    return "'" + str(value).replace("'", "''") + "'"


def _default_clause(column: Column, dialect_name: str) -> str:
    """Turn the model's Python default into SQL so existing rows get a value."""
    if column.server_default is not None:
        return ""  # already rendered by CreateColumn
    default = column.default
    if default is not None and (default.is_scalar or default.is_callable):
        value = default.arg if default.is_scalar else default.arg(None)
        return f" DEFAULT {_literal(value, dialect_name)}"
    if not column.nullable:
        raise MigrationError(
            f"{column.table.name}.{column.name} is required but has no default for existing rows. "
            "Give the model column a default or make it nullable."
        )
    return ""


def _foreign_key_clause(column: Column) -> str:
    clause = ""
    for key in column.foreign_keys:
        clause += f" REFERENCES {key.column.table.name} ({key.column.name})"
        if key.ondelete:
            clause += f" ON DELETE {key.ondelete}"
    return clause


def _add_column(conn: Connection, column: Column) -> None:
    definition = str(CreateColumn(column).compile(dialect=conn.dialect)).strip()
    not_null = "" if column.nullable else " NOT NULL"
    definition = definition.removesuffix(" NOT NULL")
    suffix = _default_clause(column, conn.dialect.name) + not_null + _foreign_key_clause(column)
    table_name = conn.dialect.identifier_preparer.format_table(column.table)
    conn.exec_driver_sql(f"ALTER TABLE {table_name} ADD COLUMN {definition}{suffix}")


def add_missing_columns(conn: Connection, metadata: MetaData) -> list[str]:
    """Add every missing column; returns ``table.column`` names."""
    in_database = {
        table_name: {column["name"] for column in columns}
        for (_, table_name), columns in inspect(conn).get_multi_columns().items()
    }
    added = []
    for table in metadata.sorted_tables:
        for column in table.columns:
            if column.name in in_database[table.name]:
                continue
            _add_column(conn, column)
            added.append(f"{table.name}.{column.name}")
    return added
