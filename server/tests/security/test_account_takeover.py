"""Ways into somebody else's account that must stay closed."""

import httpx
import pytest

from app.api.routes.auth._shared import state_serializer
from app.models import User
from tests.support.auth import override_settings
from tests.support.db import get_sql_client, seed_user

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


def test_signing_up_cannot_set_a_password_on_a_google_account(client):
    seed_user(uid="victim", email=VICTIM, google_auth=True)
    response = client.post("/api/v1/auth/signup", json={"email": VICTIM, "password": PASSWORD})
    assert response.status_code == 400
    assert "token" not in response.json()
    with get_sql_client().transaction() as session:
        assert session.get(User, "victim").password_hash is None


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
