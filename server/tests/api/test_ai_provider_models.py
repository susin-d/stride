"""API tests: live model listing takes a typed AI key from the body, never from the URL."""

import logging

import pytest

from app.repositories.settings import save_setting
from tests.support.auth import TEST_USER
from tests.support.db import get_sql_client

URL = "/api/v1/settings/ai-models/models/anthropic"
TYPED_KEY = "sk-ant-typed-key-111"
SAVED_KEY = "sk-ant-saved-key-222"
LIVE_MODELS = [{"id": "claude-live", "label": "Claude Live"}]


@pytest.fixture(autouse=True)
def keys_used(db, monkeypatch):
    """Stand in for the provider's list API and record which key each lookup used."""
    used = []

    async def fake_fetch(provider, api_key=None, user_keys=None):
        used.append(api_key)
        return LIVE_MODELS

    monkeypatch.setattr("app.api.routes.ai_models.fetch_provider_models", fake_fetch)
    return used


def _save_key():
    save_setting(get_sql_client(), TEST_USER["uid"], "ai-models", {"api_keys": {"anthropic": SAVED_KEY}})


def test_typed_key_in_the_body_is_used_and_never_logged(auth_client, keys_used, caplog):
    _save_key()
    with caplog.at_level(logging.DEBUG):
        response = auth_client.post(URL, json={"api_key": TYPED_KEY})

    assert response.status_code == 200
    assert response.json() == {"provider": "anthropic", "models": LIVE_MODELS}
    assert keys_used == [TYPED_KEY]
    assert TYPED_KEY not in response.text
    assert TYPED_KEY not in caplog.text


def test_saved_key_is_used_without_sending_one(auth_client, keys_used):
    _save_key()
    response = auth_client.get(URL)
    assert response.json() == {"provider": "anthropic", "models": LIVE_MODELS}
    assert keys_used == [SAVED_KEY]


def test_key_in_the_url_is_ignored(auth_client, keys_used):
    _save_key()
    assert auth_client.get(URL, params={"api_key": TYPED_KEY}).status_code == 200
    assert keys_used == [SAVED_KEY]

    assert auth_client.post(URL, params={"api_key": TYPED_KEY}).status_code == 422
    assert keys_used == [SAVED_KEY]


def test_typed_key_for_an_unknown_provider_is_rejected(auth_client, keys_used):
    response = auth_client.post("/api/v1/settings/ai-models/models/nope", json={"api_key": TYPED_KEY})
    assert response.status_code == 404
    assert keys_used == []


def test_typed_key_needs_a_signed_in_user(client, keys_used):
    assert client.post(URL, json={"api_key": TYPED_KEY}).status_code == 401
    assert keys_used == []
