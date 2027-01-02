"""Access to the database for repositories."""

from collections.abc import Iterator
from contextlib import contextmanager
from functools import lru_cache
import threading

from sqlalchemy import Engine
from sqlalchemy.orm import Session

from app.core.rls import set_rls_user


class SqlClient:
    def __init__(self, engine: Engine):
        self._sync_engine = engine
        self._local = threading.local()

    @contextmanager
    def transaction(self) -> Iterator[Session]:
        """Everything inside is saved together, or not at all."""
        active = getattr(self._local, "session", None)
        if active is not None:
            yield active
            return
        with Session(self._sync_engine) as session, session.begin():
            yield session

    @contextmanager
    def batch_transaction(self, user_id: str | None = None) -> Iterator[Session]:
        """Run multiple repository operations on one connection, transaction, and RLS context."""
        active = getattr(self._local, "session", None)
        if active is not None:
            if user_id:
                set_rls_user(active, user_id)
            yield active
            return
        with Session(self._sync_engine) as session, session.begin():
            if user_id:
                set_rls_user(session, user_id)
            self._local.session = session
            try:
                yield session
            finally:
                self._local.session = None


@lru_cache(maxsize=1)
def get_db_client() -> SqlClient:
    """The client shared by the whole process."""
    from app.db.session import sync_engine

    return SqlClient(sync_engine)
