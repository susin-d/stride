"""Tests for SqlClient.batch_transaction session reuse."""

from sqlalchemy import create_engine

from app.db.sql.client import SqlClient


def test_batch_transaction_reuses_one_session():
    engine = create_engine("sqlite:///:memory:")
    client = SqlClient(engine)

    with client.batch_transaction("user-1") as outer:
        with client.transaction() as inner1:
            assert inner1 is outer
        with client.batch_transaction("user-1") as inner2:
            assert inner2 is outer

    # Outside the batch, a fresh session is created
    with client.transaction() as fresh:
        assert fresh is not outer
