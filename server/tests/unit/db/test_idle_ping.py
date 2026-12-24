"""Connections are tested after sitting idle, not before every query."""

import sqlite3

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.pool import QueuePool

from app.db.idle_ping import ping_idle_connections


@pytest.fixture
def pings():
    return []


def _engine(tmp_path, pings, idle_seconds, broken=()):
    engine = create_engine(f"sqlite:///{tmp_path / 'ping.db'}", poolclass=QueuePool, pool_size=1, max_overflow=0)
    ping_idle_connections(engine, idle_seconds)

    def do_ping(dbapi_connection):
        pings.append(dbapi_connection)
        if len(pings) in broken:
            raise sqlite3.OperationalError("server closed the connection")
        return True

    engine.dialect.do_ping = do_ping
    return engine


def _query(engine):
    with engine.connect() as connection:
        return connection.scalar(text("select 1"))


def test_connection_in_steady_use_is_not_pinged(tmp_path, pings):
    engine = _engine(tmp_path, pings, idle_seconds=60)
    for _ in range(3):
        assert _query(engine) == 1
    assert pings == []


def test_idle_connection_is_pinged(tmp_path, pings):
    engine = _engine(tmp_path, pings, idle_seconds=0)
    _query(engine)
    _query(engine)
    assert pings


def test_dead_idle_connection_is_replaced(tmp_path, pings):
    engine = _engine(tmp_path, pings, idle_seconds=0, broken={2})
    _query(engine)  # ping 1 succeeds
    value = _query(engine)  # ping 2 fails, the pool reconnects, ping 3 succeeds
    assert value == 1
    assert len(pings) == 3
    assert pings[1] is not pings[2]
