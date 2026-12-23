"""Replaces a table's primary key, which plain SQL cannot do the same way on every database."""

from __future__ import annotations

from sqlalchemy import Connection, inspect, text


def _rebuild_sqlite_table(conn: Connection, table: str, old_key: str, new_key: str) -> None:
    """SQLite cannot alter a key, so copy the rows into a table created with the new one."""
    definition = conn.scalar(text("SELECT sql FROM sqlite_master WHERE type = 'table' AND name = :name"), {"name": table})
    conn.execute(text(f"ALTER TABLE {table} RENAME TO {table}_old"))
    conn.exec_driver_sql(definition.replace(f"PRIMARY KEY ({old_key})", f"PRIMARY KEY ({new_key})"))
    conn.execute(text(f"INSERT INTO {table} SELECT * FROM {table}_old"))
    # Its indexes go with it; missing ones are created again right after the steps.
    conn.execute(text(f"DROP TABLE {table}_old"))


def replace_primary_key(conn: Connection, table: str, columns: tuple[str, ...]) -> None:
    """Make ``columns`` the primary key of ``table``; does nothing when they already are."""
    current = inspect(conn).get_pk_constraint(table)
    if tuple(current["constrained_columns"]) == columns:
        return
    new_key = ", ".join(columns)
    if conn.dialect.name == "postgresql":
        conn.execute(text(f"ALTER TABLE {table} DROP CONSTRAINT {current['name']}, ADD PRIMARY KEY ({new_key})"))
    else:
        _rebuild_sqlite_table(conn, table, ", ".join(current["constrained_columns"]), new_key)


def scope_whatsapp_keys_to_user(conn: Connection) -> None:
    """Two users can share a group, and with it the ids of its chat and messages."""
    for table in ("whatsapp_chats", "whatsapp_messages"):
        if inspect(conn).has_table(table):
            replace_primary_key(conn, table, ("user_id", "id"))
