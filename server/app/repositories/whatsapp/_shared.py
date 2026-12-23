"""Transaction helper for the WhatsApp repository."""

from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy.orm import Session

from app.db import SqlClient


@contextmanager
def transaction(database: SqlClient) -> Iterator[Session]:
    """Everything inside is saved together, or not at all."""
    with Session(database._sync_engine) as session, session.begin():
        yield session
