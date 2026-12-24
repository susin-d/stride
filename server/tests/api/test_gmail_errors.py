"""Problems at Google must not look like the end of the Stride session, or like a crash."""

from dataclasses import replace
from unittest.mock import AsyncMock

import httpx
import pytest

from app.api.routes import gmail
from app.repositories.integration_accounts import IntegrationAccounts
from app.services.ai_models.contracts import classify_provider_error
from app.services.oauth import google as google_oauth
from tests.support.auth import TEST_USER
from tests.support.db import get_sql_client, seed_user

URL = "/api/v1/integrations/gmail/labels"


@pytest.fixture
def linked(auth_client, monkeypatch):
    seed_user()
    keys = {f"google_oauth_{name}": name for name in ("client_id", "client_secret", "state_secret")}
    monkeypatch.setattr(google_oauth, "settings", replace(google_oauth.settings, **keys))
    IntegrationAccounts(get_sql_client(), TEST_USER["uid"], "gmail").save(
        "a",
        {
            "access_token": google_oauth.encrypt_google_token("old"),
            "refresh_token": google_oauth.encrypt_google_token("r"),
        },
    )
    return auth_client


def _error(status):
    request = httpx.Request("GET", "https://gmail.example")
    return httpx.HTTPStatusError("x", request=request, response=httpx.Response(status, request=request))


@pytest.mark.parametrize(
    ("error", "status"),
    [(_error(500), 502), (_error(429), 502), (_error(404), 404), (httpx.ConnectError("down"), 502)],
)
def test_errors_from_gmail(linked, monkeypatch, error, status):
    monkeypatch.setattr(gmail, "fetch_gmail_labels", AsyncMock(side_effect=error))
    assert linked.get(URL).status_code == status


def test_an_expired_connection_does_not_end_the_stride_session(linked, monkeypatch):
    monkeypatch.setattr(gmail, "fetch_gmail_labels", AsyncMock(side_effect=_error(401)))
    monkeypatch.setattr(gmail, "refresh_google_token", AsyncMock(side_effect=_error(400)))
    answer = linked.get(URL)
    assert answer.status_code == 400
    assert "reconnect" in answer.json()["detail"]


def test_an_error_after_the_refresh_is_not_called_expired(linked, monkeypatch):
    monkeypatch.setattr(gmail, "fetch_gmail_labels", AsyncMock(side_effect=[_error(401), _error(500)]))
    monkeypatch.setattr(gmail, "refresh_google_token", AsyncMock(return_value="new"))
    assert linked.get(URL).status_code == 502


def test_a_refused_provider_key_does_not_end_the_stride_session():
    error = classify_provider_error(RuntimeError("invalid_api_key"), "openai")
    assert (error.kind, error.status_code) == ("auth", 400)
