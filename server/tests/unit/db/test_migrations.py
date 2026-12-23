"""Automatic migrations: legacy databases are upgraded on start, safely and only once.

Runs on SQLite always, and on PostgreSQL when TEST_POSTGRES_URL points at a
disposable database (its ``public`` schema is wiped). CI provides one.
"""

import os
from concurrent.futures import ThreadPoolExecutor

import pytest
from sqlalchemy import Boolean, Column, Integer, MetaData, String, Table, create_engine, inspect, text
from sqlalchemy.exc import DBAPIError

import app.models  # noqa: F401  (registers every table)
from app.db.migrations import run_migrations
from app.db.migrations.schema_sync import MigrationError
from app.db.migrations.steps import Step
from app.db.session import Base

POSTGRES_URL = os.getenv("TEST_POSTGRES_URL")


@pytest.fixture(params=["sqlite", "postgres"])
def engine(request, tmp_path):
    if request.param == "sqlite":
        engine = create_engine(f"sqlite:///{tmp_path / 'migrations.sqlite3'}")
    else:
        if not POSTGRES_URL:
            pytest.skip("TEST_POSTGRES_URL is not set")
        engine = create_engine(POSTGRES_URL)
        with engine.begin() as conn:
            conn.execute(text("DROP SCHEMA public CASCADE"))
            conn.execute(text("CREATE SCHEMA public"))
    yield engine
    engine.dispose()


def _columns(engine, table):
    return {column["name"] for column in inspect(engine).get_columns(table)}


def _rewind_to_before_kanban(engine):
    """Undo the kanban/milestones release and leave two old tasks behind."""
    with engine.begin() as conn:
        conn.execute(text("DROP TABLE schema_migrations"))
        conn.execute(text("DROP TABLE milestones"))
        conn.execute(text("DROP INDEX ix_todos_user_deleted_due"))
        conn.execute(text("ALTER TABLE todos DROP COLUMN status"))
        conn.execute(text("ALTER TABLE todos DROP COLUMN milestone_id"))
        conn.execute(text(
            "INSERT INTO users (id, email, combined_accounts, created_at, updated_at)"
            " VALUES ('u', 'u@example.com', '[]', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"
        ))
        for task_id, completed in (("open", "FALSE"), ("finished", "TRUE")):
            conn.execute(text(
                "INSERT INTO todos (id, user_id, title, completed, priority, duration_minutes, preferred_window,"
                " energy_level, source, auto_scheduled, locked, deleted, created_at, updated_at)"
                f" VALUES ('{task_id}', 'u', 't', {completed}, 'medium', 30, 'any', 'medium', 'manual',"
                " FALSE, FALSE, FALSE, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"
            ))


def test_new_database_is_created_then_left_alone(engine):
    assert "table todos" in run_migrations(engine, Base.metadata)
    assert run_migrations(engine, Base.metadata) == []


def test_old_database_is_upgraded_without_losing_data(engine):
    run_migrations(engine, Base.metadata)
    _rewind_to_before_kanban(engine)

    changes = run_migrations(engine, Base.metadata)

    assert {
        "table milestones",
        "column todos.status",
        "column todos.milestone_id",
        "index ix_todos_user_deleted_due",
    } <= set(changes)
    with engine.connect() as conn:
        assert dict(conn.execute(text("SELECT id, status FROM todos")).all()) == {"open": "todo", "finished": "done"}
    assert run_migrations(engine, Base.metadata) == []


def _legacy_things(engine):
    with engine.begin() as conn:
        conn.execute(text("CREATE TABLE things (id INTEGER PRIMARY KEY)"))
        conn.execute(text("INSERT INTO things VALUES (1)"))


def test_existing_rows_receive_model_defaults(engine):
    _legacy_things(engine)
    metadata = MetaData()
    Table(
        "things", metadata,
        Column("id", Integer, primary_key=True),
        Column("label", String(20), default="it's", nullable=False),
        Column("active", Boolean, default=True, nullable=False),
        Column("note", String(20)),
    )
    run_migrations(engine, metadata, steps=())
    with engine.connect() as conn:
        assert tuple(conn.execute(text("SELECT label, active, note FROM things")).one()) == ("it's", True, None)


def test_required_column_without_default_is_refused(engine):
    _legacy_things(engine)
    metadata = MetaData()
    Table("things", metadata, Column("id", Integer, primary_key=True), Column("owner", String(20), nullable=False))
    with pytest.raises(MigrationError, match="things.owner"):
        run_migrations(engine, metadata, steps=())


def test_steps_run_once(engine):
    metadata = MetaData()
    Table("things", metadata, Column("id", Integer, primary_key=True))
    steps = (Step("0001_seed", ("INSERT INTO things VALUES (1)",)),)
    assert "step 0001_seed" in run_migrations(engine, metadata, steps)
    assert run_migrations(engine, metadata, steps) == []


class TestPostgresOnly:
    @pytest.fixture(autouse=True)
    def _postgres(self, engine):
        if engine.dialect.name != "postgresql":
            pytest.skip("PostgreSQL behaviour")

    def test_failed_migration_changes_nothing(self, engine):
        _legacy_things(engine)
        metadata = MetaData()
        Table("things", metadata, Column("id", Integer, primary_key=True), Column("note", String(20)))
        with pytest.raises(DBAPIError):
            run_migrations(engine, metadata, (Step("0001_broken", ("UPDATE missing SET x = 1",)),))
        assert _columns(engine, "things") == {"id"}
        assert not inspect(engine).has_table("schema_migrations")

    def test_servers_starting_together_do_not_clash(self, engine):
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(lambda _: run_migrations(engine, Base.metadata), range(4)))
        assert sorted(bool(changes) for changes in results) == [False, False, False, True]

    def test_restricted_role_can_start_when_up_to_date(self, engine):
        run_migrations(engine, Base.metadata)
        with engine.begin() as conn:
            conn.execute(text("DROP ROLE IF EXISTS migration_test_app"))
            conn.execute(text("CREATE ROLE migration_test_app LOGIN PASSWORD 'test'"))
            conn.execute(text("GRANT USAGE ON SCHEMA public TO migration_test_app"))
            conn.execute(text("GRANT SELECT ON ALL TABLES IN SCHEMA public TO migration_test_app"))
        restricted = create_engine(engine.url.set(username="migration_test_app", password="test"))
        try:
            assert run_migrations(restricted, Base.metadata) == []
        finally:
            restricted.dispose()
