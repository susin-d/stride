"""Password reset as the pages do it: by the emailed code, or by the emailed link."""

import pytest

from app.core.auth import create_session_token
from tests.support.db import seed_user

EMAIL = "user1@example.com"
NEW_PASSWORD = "brand-new-pw-9"


@pytest.fixture()
def mail(client, monkeypatch):
    sent = {}
    monkeypatch.setattr(
        "app.api.routes.auth.password.send_password_reset_email",
        lambda to_email, token, code: sent.update(token=token, code=code),
    )
    seed_user()
    return sent


@pytest.fixture()
def post(client, mail):
    return lambda path, **body: client.post(f"/api/v1/auth/{path}", json=body)


def _can_log_in(post) -> bool:
    return post("login", email=EMAIL, password=NEW_PASSWORD).status_code == 200


def _wrong(code: str) -> str:
    return "111111" if code != "111111" else "222222"


def test_reset_by_code_needs_nothing_but_the_code(post, mail):
    post("forgot-password", email=EMAIL)
    verified = post("verify-reset-code", email=EMAIL, code=mail["code"], token="")
    assert verified.status_code == 200
    assert post("reset-password", token=verified.json()["reset_token"], password=NEW_PASSWORD).status_code == 200
    assert _can_log_in(post)


def test_reset_by_link_works_once(post, mail):
    post("forgot-password", email=EMAIL)
    assert post("reset-password", token=mail["token"], password=NEW_PASSWORD).status_code == 200
    assert _can_log_in(post)
    assert post("reset-password", token=mail["token"], password="another-password").status_code == 400
    assert post("verify-reset-code", email=EMAIL, code=mail["code"]).status_code == 400


def test_a_newer_request_makes_the_older_link_useless(post, mail):
    post("forgot-password", email=EMAIL)
    older = mail["token"]
    post("forgot-password", email=EMAIL)
    assert post("reset-password", token=older, password=NEW_PASSWORD).status_code == 400


def test_asking_for_new_codes_does_not_allow_more_guesses(post, mail):
    answers = []
    for _ in range(4):
        post("forgot-password", email=EMAIL)
        answers += [post("verify-reset-code", email=EMAIL, code=_wrong(mail["code"])) for _ in range(4)]
    assert "Too many" in answers[-1].json()["detail"]
    assert post("verify-reset-code", email=EMAIL, code=mail["code"]).status_code == 400


def test_a_reset_signs_every_device_out(client, post, mail):
    token = create_session_token({"uid": "user-1", "email": EMAIL})
    headers = {"Authorization": f"Bearer {token}"}
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 200
    post("forgot-password", email=EMAIL)
    post("reset-password", token=mail["token"], password=NEW_PASSWORD)
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 401


def test_the_answers_do_not_tell_whether_there_is_an_account(post, mail):
    """Neither by the text, nor by the number of guesses."""
    answers = {}
    for email in (EMAIL, "ghost@example.com"):
        asked = post("forgot-password", email=email)
        checks = [post("verify-reset-code", email=email, code="000000") for _ in range(12)]
        answers[email] = [(answer.status_code, answer.json()) for answer in (asked, *checks)]
    assert answers[EMAIL] == answers["ghost@example.com"]
