"""Ways into somebody else's account that must stay closed."""

import httpx
import pytest

from app.api.routes.auth._shared import state_serializer
from app.api.routes.email import email_token_serializer
from app.repositories.password import hash_password
from tests.support.auth import headers_for, override_settings
from tests.support.db import seed_user

VICTIM = "victim@example.com"
PASSWORD = "supersecret123"


@pytest.fixture(autouse=True)
def _no_welcome_email(monkeypatch):
    for module in ("credentials", "oauth"):
        monkeypatch.setattr(f"app.api.routes.auth.{module}._send_welcome_email_best_effort", lambda *a, **k: None)


@pytest.fixture()
def google_profile(monkeypatch):
    profile = {"email": VICTIM, "name": "Victim"}

    def answer(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"access_token": "t"} if request.method == "POST" else profile)

    real_client = httpx.AsyncClient
    monkeypatch.setattr(
        httpx, "AsyncClient", lambda **options: real_client(**{**options, "transport": httpx.MockTransport(answer)})
    )
    with override_settings(google_oauth_client_id="id", google_oauth_client_secret="secret"):
        yield profile


def _google_callback(client, origin="http://localhost:5173"):
    state = state_serializer().dumps({"action": "google-auth", "origin": origin})
    return client.get("/api/v1/auth/google/callback", params={"code": "c", "state": state})


def test_google_login_ignores_an_email_google_has_not_verified(client, google_profile):
    google_profile["email_verified"] = False
    assert _google_callback(client).status_code == 400


@pytest.mark.parametrize("origin", ["https://evil.vercel.app", "https://evil.example.com"])
def test_google_login_never_hands_the_token_to_a_foreign_site(client, google_profile, origin):
    page = _google_callback(client, origin)
    assert page.status_code == 200
    assert origin not in page.text


def test_google_login_accepts_a_preview_site_that_is_configured(client, google_profile, monkeypatch):
    monkeypatch.setenv("CORS_ORIGINS", "https://stride-*.vercel.app")
    assert "https://stride-pr7.vercel.app" in _google_callback(client, "https://stride-pr7.vercel.app").text


def test_a_wildcard_for_all_of_vercel_trusts_nobody(client, google_profile, monkeypatch):
    monkeypatch.setenv("CORS_ORIGINS", "https://*.vercel.app")
    assert "https://evil.vercel.app" not in _google_callback(client, "https://evil.vercel.app").text


def test_a_name_cannot_break_out_of_the_login_page_script(client, google_profile):
    google_profile["name"] = "</script><script>alert(1)</script>"
    assert "<script>alert(1)" not in _google_callback(client).text


@pytest.mark.parametrize("integration", ["gmail", "google-contacts"])
def test_an_oauth_error_cannot_inject_a_script(client, integration):
    page = client.get(
        f"/api/v1/integrations/{integration}/callback", params={"error": "</script><script>alert(1)</script>"}
    )
    assert "<script>alert(1)" not in page.text


def test_google_drops_a_password_nobody_proved_to_own(client, google_profile):
    """A stranger could have set it, back when signing up did not check the address."""
    password_hash, password_salt = hash_password(PASSWORD)
    seed_user(uid="victim", email=VICTIM, password_hash=password_hash, password_salt=password_salt)
    login = {"email": VICTIM, "password": PASSWORD}
    stranger = client.post("/api/v1/auth/login", json=login).json()["token"]
    headers = {"Authorization": f"Bearer {stranger}"}
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 200

    assert _google_callback(client).status_code == 200
    assert client.post("/api/v1/auth/login", json=login).status_code == 401
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 401


def test_a_verification_link_only_works_for_the_account_that_is_signed_in(client):
    seed_user(uid="stranger", email=VICTIM)
    token = email_token_serializer().dumps({"uid": "stranger", "email": VICTIM, "action": "verify_email"})
    confirm = {"url": "/api/v1/email/verify-email/confirm", "json": {"token": token}}
    assert client.post(**confirm).status_code == 401
    assert client.post(**confirm, headers=headers_for({"uid": "victim", "email": VICTIM})).status_code == 403
