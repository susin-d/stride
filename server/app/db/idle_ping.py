"""Test pooled connections only after they sat idle.

``pool_pre_ping`` asks the database "are you there?" before every query, which doubles the round trips
of short queries. A connection used a moment ago is still there; one that sat idle may have been closed
by a database restart or a firewall.
"""

import time

from sqlalchemy import Engine, event
from sqlalchemy.exc import InvalidatePoolError

# Shorter than any database restart, so connections from before one are always tested.
IDLE_SECONDS = 5.0
_LAST_USED = "last_used"


def ping_idle_connections(engine: Engine, idle_seconds: float = IDLE_SECONDS) -> None:
    @event.listens_for(engine, "connect")
    @event.listens_for(engine, "checkin")
    def note_use(dbapi_connection, connection_record) -> None:
        connection_record.info[_LAST_USED] = time.monotonic()

    @event.listens_for(engine, "checkout")
    def ping_when_idle(dbapi_connection, connection_record, connection_proxy) -> None:
        if time.monotonic() - connection_record.info[_LAST_USED] < idle_seconds:
            return
        try:
            engine.dialect.do_ping(dbapi_connection)
        except engine.dialect.dbapi.Error as error:
            # The pool drops all its older connections and connects again.
            raise InvalidatePoolError() from error
