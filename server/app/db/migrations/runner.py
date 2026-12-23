"""Runs schema sync and pending data steps as one all-or-nothing change."""

from __future__ import annotations

import logging

from sqlalchemy import Connection, Engine, MetaData, inspect, text

from app.db.migrations.indexes import create_missing_indexes
from app.db.migrations.schema_sync import add_missing_columns
from app.db.migrations.steps import STEPS, Step

logger = logging.getLogger(__name__)

LEDGER_TABLE = "schema_migrations"
# Arbitrary constant shared by every Stride instance, so only one migrates at a time.
_ADVISORY_LOCK_KEY = 7_283_001
_LOCK_TIMEOUT = "60s"


def _prepare_postgres(conn: Connection) -> None:
    """Wait for other instances to finish migrating; both settings end with the transaction."""
    conn.execute(text(f"SET LOCAL lock_timeout = '{_LOCK_TIMEOUT}'"))
    conn.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": _ADVISORY_LOCK_KEY})


def _uses_pgvector(metadata: MetaData) -> bool:
    return any(
        type(column.type).__name__ == "VECTOR" for table in metadata.tables.values() for column in table.columns
    )


def _apply_steps(conn: Connection, steps: tuple[Step, ...]) -> list[str]:
    if not inspect(conn).has_table(LEDGER_TABLE):
        conn.execute(text(
            f"CREATE TABLE {LEDGER_TABLE} (version VARCHAR(128) PRIMARY KEY,"
            " applied_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL)"
        ))
    applied = set(conn.scalars(text(f"SELECT version FROM {LEDGER_TABLE}")))
    pending = [step for step in steps if step.version not in applied]
    for step in pending:
        if step.action:
            step.action(conn)
        for statement in step.statements:
            conn.execute(text(statement))
        conn.execute(text(f"INSERT INTO {LEDGER_TABLE} (version) VALUES (:version)"), {"version": step.version})
    return [step.version for step in pending]


def run_migrations(engine: Engine, metadata: MetaData, steps: tuple[Step, ...] = STEPS) -> list[str]:
    """Bring the database up to date and return what changed. Safe to call repeatedly."""
    with engine.begin() as conn:
        if conn.dialect.name == "postgresql":
            _prepare_postgres(conn)
            if _uses_pgvector(metadata):
                conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        existing_tables = set(inspect(conn).get_table_names())
        metadata.create_all(conn)
        changes = [f"table {name}" for name in metadata.tables if name not in existing_tables]
        changes += [f"column {name}" for name in add_missing_columns(conn, metadata)]
        changes += [f"step {version}" for version in _apply_steps(conn, steps)]
        changes += [f"index {name}" for name in create_missing_indexes(conn, metadata)]
    logger.info("Database migrations: %s", ", ".join(changes) or "already up to date")
    return changes
