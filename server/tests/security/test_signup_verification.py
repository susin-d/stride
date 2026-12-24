"""Signing up needs the code from the inbox, and tells nobody else who has an account."""

import pytest

from app.models import User
from app.services import signup
from tests.support.auth import override_settings
from tests.support.db import get_sql_client, seed_user

EMAIL = "new@example.com"
PASSWORD = "supersecret123"


@pytest.fixture()
def mail(client, monkeypatch):
    sent = []
    monkeypatch.setattr("app.api.routes.auth.credentials._send_welcome_email_best_effort", lambda *a, **k: None)
    monkeypatch.setattr(signup, "send_signup_code_email", lambda to_email, code: sent.append(code))
    monkeypatch.setattr(signup, "send_account_exists_email", lambda to_email: sent.append("exists"))
    with override_settings(smtp_host="mail.test"):
        yield sent


def _start(client, email=EMAIL):
    return client.post("/api/v1/auth/signup", json={"email": email, "password": PASSWORD})


def _verify(client, token, code):
    return client.post("/api/v1/auth/signup/verify", json={"token": token, "code": code})


def _accounts():
    with get_sql_client().transaction() as session:
        return session.query(User).count()


def test_there_is_no_account_before_the_code(client, mail):
    started = _start(client)
    assert (started.status_code, "token" in started.json(), _accounts()) == (200, False, 0)
    assert client.post("/api/v1/auth/login", json={"email": EMAIL, "password": PASSWORD}).status_code == 401

    token = started.json()["signup_token"]
    verified = _verify(client, token, mail[0])
    assert verified.json()["user"]["emailVerified"] is True
    assert client.post("/api/v1/auth/login", json={"email": EMAIL, "password": PASSWORD}).status_code == 200
    assert _verify(client, token, mail[0]).status_code == 400  # works once


def test_the_code_of_one_sign_up_does_not_confirm_another(client, mail):
    stranger = _start(client).json()["signup_token"]
    _start(client)
    assert _verify(client, stranger, mail[1]).status_code == 400
    assert _accounts() == 0


def test_an_existing_account_is_only_mentioned_in_its_inbox(client, mail):
    seed_user(uid="g", email=EMAIL, google_auth=True)
    known, unknown = _start(client), _start(client, "nobody@example.com")
    assert mail[0] == "exists"
    assert (known.status_code, known.json()["message"]) == (unknown.status_code, unknown.json()["message"])
    answers = [_verify(client, r.json()["signup_token"], "000000") for r in (known, unknown)]
    assert answers[0].json() == answers[1].json()
    with get_sql_client().transaction() as session:
        assert session.get(User, "g").password_hash is None


def test_guesses_and_mails_are_limited(client, mail):
    token = _start(client).json()["signup_token"]
    for _ in range(10):
        assert "wrong" in _verify(client, token, "000000").json()["detail"]
    assert "Too many" in _verify(client, token, mail[0]).json()["detail"]
    assert [_start(client).status_code for _ in range(5)] == [200, 200, 200, 200, 400]


def test_without_a_mail_server_production_refuses(client):
    with override_settings(smtp_host="", app_env="production"):
        assert _start(client).status_code == 503
