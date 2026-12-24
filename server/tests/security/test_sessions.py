"""A login token stops working once its session is gone."""

import pytest

from app.core.auth import create_session_token
from app.core.cache import cache_clear
from app.repositories.account_deletion import delete_user_account
from app.repositories.user_sessions import list_sessions, revoke_other_sessions
from tests.support.db import get_sql_client, seed_user

USER = {"uid": "user-1", "email": "user1@example.com", "name": "User One"}
MAX_SESSIONS = 10


@pytest.fixture()
def status(client):
    def request(token: str) -> int:
        cache_clear()  # answers are remembered for a minute
        return client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"}).status_code

    seed_user()
    return request


def test_a_revoked_token_stays_revoked_after_many_logins(status):
    stolen = create_session_token(USER, device_name="Stolen laptop")
    assert status(stolen) == 200
    revoke_other_sessions("user-1", keep_jti="another-device")
    assert status(stolen) == 401

    tokens = [create_session_token(USER) for _ in range(MAX_SESSIONS + 1)]
    assert "Stolen laptop" not in {session["device_name"] for session in list_sessions("user-1")}
    assert status(stolen) == 401
    assert status(tokens[-1]) == 200


def test_tokens_die_with_the_account(status):
    token = create_session_token(USER)
    assert status(token) == 200
    delete_user_account(get_sql_client(), "user-1")
    assert status(token) == 401


def test_logging_out_ends_this_session_only(client):
    seed_user(uid="user-1", email="user@example.com")
    user = {"uid": "user-1", "email": "user@example.com"}
    here, other = (
        {"Authorization": f"Bearer {create_session_token(user, device_id=device)}"} for device in ("here", "other")
    )
    assert client.get("/api/v1/auth/me", headers=here).status_code == 200
    assert client.post("/api/v1/auth/logout", headers=here).status_code == 204
    assert client.get("/api/v1/auth/me", headers=here).status_code == 401
    assert client.get("/api/v1/auth/me", headers=other).status_code == 200
