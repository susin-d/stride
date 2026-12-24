"""Access to the database for repositories."""

from collections.abc import Iterator
from contextlib import contextmanager
from functools import lru_cache

from sqlalchemy import Engine
from sqlalchemy.orm import Session


class SqlClient:
    def __init__(self, engine: Engine):
        self._sync_engine = engine

    @contextmanager
    def transaction(self) -> Iterator[Session]:
        """Everything inside is saved together, or not at all."""
        with Session(self._sync_engine) as session, session.begin():
            yield session


@lru_cache(maxsize=1)
def get_db_client() -> SqlClient:
    """The client shared by the whole process."""
    from app.db.session import sync_engine

    return SqlClient(sync_engine)
