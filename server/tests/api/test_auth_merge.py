"""Accounts with the same email, linked accounts, verification and deletion."""

from datetime import datetime, timezone

import pytest
from sqlalchemy import select

from app.db import Base
from app.models import IntegrationAccount, User
from app.repositories.account_combine import (
    add_pending_combine_request,
    confirm_combine_accounts,
    get_combined_accounts_info,
    remove_combined_account,
)
from app.repositories.account_deletion import delete_user_account
from app.repositories.integration_accounts import IntegrationAccounts
from app.repositories.settings import save_setting
from app.repositories.users import (
    create_password_user,
    get_or_create_google_user,
    get_user_by_email,
    get_user_by_id,
    reset_user_password,
)
from tests.support.auth import headers_for
from tests.support.db import get_sql_client, seed_user

EMAIL = "same@example.com"


def _add_twin(uid, **values):
    """A second account with the same email, as old versions could create."""
    with get_sql_client().transaction() as session:
        session.add(User(id=uid, email=f" {EMAIL.upper()}", **values))


def test_a_google_account_gains_a_password_only_through_a_reset(db):
    seed_user(uid="g", email=EMAIL, google_auth=True)
    with pytest.raises(ValueError, match="already exists"):
        create_password_user(get_sql_client(), EMAIL, "hash", "salt")
    assert reset_user_password(get_sql_client(), "g", "securepassword123")
    user = get_user_by_id(get_sql_client(), "g")
    assert (user["google_auth"], bool(user["password_hash"])) == (True, True)


def test_a_password_account_gains_google(db):
    seed_user(
        uid="p", email=EMAIL, password_hash="hash", password_salt="salt", email_verified_at=datetime.now(timezone.utc)
    )
    user = get_or_create_google_user(get_sql_client(), EMAIL, name="G", picture="https://example.com/p.png")
    assert (user["uid"], user["google_auth"], user["password_hash"]) == ("p", True, "hash")
    assert get_user_by_id(get_sql_client(), "p")["avatar_url"] == "https://example.com/p.png"
    assert "is_new" not in user
    assert get_or_create_google_user(get_sql_client(), "new@example.com")["is_new"]


def test_accounts_with_the_same_email_become_one(db):
    seed_user(uid="one", email=EMAIL, google_auth=True, avatar_url="pic.png")
    _add_twin("two", password_hash="hash", password_salt="salt", combined_accounts=[{"uid": "x", "email": "x@x.com"}])
    user = get_user_by_email(get_sql_client(), EMAIL)
    assert (user["uid"], user["google_auth"], user["avatar_url"]) == ("two", True, "pic.png")
    assert [account["uid"] for account in user["combined_accounts"]] == ["x"]
    assert get_user_by_id(get_sql_client(), "one") is None


def test_linking_and_unlinking_changes_both_accounts(db):
    database = get_sql_client()
    seed_user(uid="a", email="a@example.com")
    seed_user(uid="b", email="b@example.com")
    add_pending_combine_request(database, "a", "B@example.com ")
    add_pending_combine_request(database, "a", "b@example.com")
    pending = get_combined_accounts_info(database, "a")["pending_combine_requests"]
    assert [request["email"] for request in pending] == ["b@example.com"]

    confirm_combine_accounts(database, "a", "b@example.com")
    confirm_combine_accounts(database, "a", "b@example.com")
    linked = {uid: get_combined_accounts_info(database, uid) for uid in ("a", "b")}
    assert [account["uid"] for account in linked["a"]["combined_accounts"]] == ["b"]
    assert [account["uid"] for account in linked["b"]["combined_accounts"]] == ["a"]
    assert linked["a"]["pending_combine_requests"] == []

    remove_combined_account(database, "b", "a@example.com")
    assert [get_combined_accounts_info(database, uid)["combined_accounts"] for uid in ("a", "b")] == [[], []]


def test_a_verified_email_stays_verified(client):
    from app.api.routes.email import email_token_serializer

    seed_user(uid="v", email="v@example.com")
    headers = headers_for({"uid": "v", "email": "v@example.com"})
    assert client.get("/api/v1/auth/me", headers=headers).json()["emailVerified"] is False
    token = email_token_serializer().dumps({"uid": "v", "email": "v@example.com", "action": "verify_email"})
    assert client.post("/api/v1/email/verify-email/confirm", json={"token": token}, headers=headers).status_code == 200
    assert client.get("/api/v1/auth/me", headers=headers).json()["emailVerified"] is True


def test_deleting_an_account_leaves_no_row_behind(auth_client):
    database = get_sql_client()
    for uid in ("user-1", "other"):
        seed_user(uid=uid, email=f"{uid}@example.com")
        IntegrationAccounts(database, uid, "gmail").save("acc", {"email": "m@example.com"})
        save_setting(database, uid, "scheduler", {"work_start": "08:00"})
    auth_client.post("/api/v1/jobs", json={"company": "Acme", "role": "Engineer"})
    assert delete_user_account(database, "user-1") and not delete_user_account(database, "user-1")
    with database.transaction() as session:
        for table in Base.metadata.sorted_tables:
            if "user_id" in table.columns:
                assert "user-1" not in session.scalars(select(table.c.user_id)).all(), table.name
        assert session.scalars(select(IntegrationAccount.user_id)).all() == ["other"]
