"""The HTML pages that end a Google login or a connect-an-account popup."""

import pytest

from app.api.routes.auth import oauth
from app.api.routes.auth._shared import state_serializer
from app.core.config import settings
from app.services.oauth._shared import oauth_callback_html
from tests.support.auth import override_settings

BREAKOUT = "</script><script>alert(1)</script>"
CALLBACK = "/api/v1/auth/google/callback"


@pytest.fixture
def google_says(monkeypatch):
    def install(token_status=200, **profile):
        class Response:
            def __init__(self, status_code, body):
                self.status_code, self._body = status_code, body

            def json(self):
                return self._body

        class Client:
            async def __aenter__(self):
                return self

            async def __aexit__(self, *_):
                return None

            async def post(self, *_, **__):
                return Response(token_status, {"access_token": "google-token"})

            async def get(self, *_, **__):
                return Response(200, profile)

        monkeypatch.setattr(oauth, "create_async_client", Client)

    with override_settings(google_oauth_client_id="client-id", google_oauth_client_secret="client-secret"):
        yield install


def _state(**extra):
    return state_serializer().dumps({"action": "google-auth", "origin": settings.frontend_url, **extra})


def test_a_connect_error_cannot_add_a_script():
    page = oauth_callback_html("https://app.example", "drive", BREAKOUT).body.decode()
    assert "<script>alert" not in page
    assert page.count("</script>") == 1


def test_a_connect_error_is_encoded_once_in_the_link():
    page = oauth_callback_html("https://app.example", "drive", "no access & more").body.decode()
    assert "drive=error\\u0026reason=no+access+%26+more" in page
    assert '"error": "no access \\u0026 more"' in page


def test_a_display_name_cannot_add_a_script(client, db, google_says):
    google_says(email="new@example.com", email_verified=True, name=BREAKOUT)
    page = client.get(CALLBACK, params={"code": "c", "state": _state()})
    assert page.status_code == 200
    assert "<script>alert" not in page.text


def test_an_unverified_google_address_cannot_log_in(client, db, google_says):
    google_says(email="user@example.com", email_verified=False)
    answer = client.get(CALLBACK, params={"code": "c", "state": _state()})
    assert answer.status_code == 400


def test_a_native_app_gets_a_deep_link(client, db, google_says):
    google_says(email="new@example.com", email_verified=True, name="New Person")
    answer = client.get(CALLBACK, params={"code": "c", "state": _state(platform="android")}, follow_redirects=False)
    assert answer.status_code == 302
    location = answer.headers["location"]
    assert location.startswith(f"{settings.native_app_scheme_android}://auth?token=")
    assert "onboarding=1" in location and "#token=" in location


def test_another_kind_of_state_is_refused(client, db, google_says):
    google_says(email="new@example.com", email_verified=True)
    state = state_serializer().dumps({"action": "reset_password"})
    assert client.get(CALLBACK, params={"code": "c", "state": state}).status_code == 400
