"""API tests: users' own AI provider keys are encrypted in ``user_settings``."""

import logging
from dataclasses import replace

import pytest
from sqlalchemy import text

from app.db.session import sync_engine
from app.repositories.settings import load_setting, save_setting
from app.services.ai_models import resolve_ai_config
from app.services.ai_models.config import invalidate_ai_config_cache
from app.services.ai_models.key_encryption import ENCRYPTED_KEY_PREFIX
from app.services.oauth import google as google_oauth
from tests.support.auth import TEST_USER
from tests.support.db import get_sql_client

URL = "/api/v1/settings/ai-models"
UID = TEST_USER["uid"]
ANTHROPIC_KEY = "sk-ant-plain-key-111"
GROQ_KEY = "gsk-plain-key-222"


def _use_secret(monkeypatch, secret):
    monkeypatch.setattr(
        google_oauth,
        "settings",
        replace(
            google_oauth.settings,
            google_oauth_client_id="client-id",
            google_oauth_client_secret="client-secret",
            google_oauth_state_secret=secret,
        ),
    )


@pytest.fixture(autouse=True)
def _setup(db, monkeypatch):
    async def no_discovery(user_keys=None):
        return []

    monkeypatch.setattr("app.api.routes.ai_models.provider_catalog", no_discovery)
    _use_secret(monkeypatch, "state-secret")
    invalidate_ai_config_cache(UID)
    yield
    invalidate_ai_config_cache(UID)


def _seed(**values):
    save_setting(get_sql_client(), UID, "ai-models", values)


def _saved():
    return load_setting(get_sql_client(), UID, "ai-models")


def _raw_database_text():
    with sync_engine.connect() as conn:
        return " ".join(str(row) for row in conn.execute(text("SELECT settings FROM user_settings")))


def _put(auth_client, provider="anthropic", key=None):
    return auth_client.put(URL, json={"provider": provider, "model": "some-model", "api_key": key})


def _key_in_use(provider=None):
    invalidate_ai_config_cache(UID)
    config = resolve_ai_config(get_sql_client(), UID, provider_override=provider)
    return config.provider, config.client_options.get("api_key")


def test_saved_key_is_encrypted_and_still_usable(auth_client, caplog):
    with caplog.at_level(logging.DEBUG):
        response = _put(auth_client, key=ANTHROPIC_KEY)
        assert _key_in_use() == ("anthropic", ANTHROPIC_KEY)

    assert response.status_code == 200
    assert response.json()["preference"]["has_api_key"] is True
    assert ANTHROPIC_KEY not in response.text
    assert ANTHROPIC_KEY not in caplog.text
    assert ANTHROPIC_KEY not in _raw_database_text()
    assert _saved()["api_keys"]["anthropic"].startswith(ENCRYPTED_KEY_PREFIX)


def test_saving_again_keeps_the_encrypted_value(auth_client):
    _put(auth_client, key=ANTHROPIC_KEY)
    first = _saved()["api_keys"]["anthropic"]
    assert _put(auth_client).status_code == 200
    assert _saved()["api_keys"]["anthropic"] == first
    assert _key_in_use() == ("anthropic", ANTHROPIC_KEY)


@pytest.mark.parametrize(
    "old_fields", [{"api_keys": {"anthropic": ANTHROPIC_KEY}}, {"api_key": ANTHROPIC_KEY}], ids=["api_keys", "api_key"]
)
def test_old_plain_key_works_and_the_next_save_encrypts_it(auth_client, old_fields):
    _seed(provider="anthropic", model="some-model", **old_fields)
    assert _key_in_use() == ("anthropic", ANTHROPIC_KEY)
    assert auth_client.get(URL).json()["preference"]["has_api_key"] is True

    assert _put(auth_client, provider="groq", key=GROQ_KEY).status_code == 200

    raw = _raw_database_text()
    assert ANTHROPIC_KEY not in raw and GROQ_KEY not in raw
    assert _key_in_use("anthropic") == ("anthropic", ANTHROPIC_KEY)
    assert _key_in_use() == ("groq", GROQ_KEY)


def test_missing_secret_refuses_to_save_a_key(auth_client, monkeypatch):
    _use_secret(monkeypatch, None)
    response = _put(auth_client, key=ANTHROPIC_KEY)
    assert response.status_code == 503
    assert "encryption is not configured" in response.json()["detail"]
    assert "GOOGLE_OAUTH_STATE_SECRET" in response.json()["detail"]
    assert ANTHROPIC_KEY not in response.text
    assert _saved() is None


def test_missing_secret_is_reported_when_reading_an_encrypted_key(auth_client, monkeypatch):
    _put(auth_client, key=ANTHROPIC_KEY)
    _use_secret(monkeypatch, None)
    invalidate_ai_config_cache(UID)

    settings_page = auth_client.get(URL)
    assert settings_page.status_code == 503
    assert "encryption is not configured" in settings_page.json()["detail"]

    monkeypatch.setattr("app.services.eve.chat.any_provider_available", lambda: True)
    chat = auth_client.post("/api/v1/eve/chat", json={"messages": [{"role": "user", "content": "Hi"}]})
    assert chat.status_code == 503
    assert "encryption is not configured" in chat.json()["detail"]


def test_missing_secret_does_not_matter_without_own_keys(auth_client, monkeypatch):
    _use_secret(monkeypatch, None)
    response = auth_client.put(URL, json={"provider": "default", "model": "default"})
    assert response.status_code == 200
    assert auth_client.get(URL).status_code == 200


def test_key_from_another_secret_counts_as_missing_but_is_kept(auth_client, monkeypatch, caplog):
    _put(auth_client, key=ANTHROPIC_KEY)
    unreadable = _saved()["api_keys"]["anthropic"]
    _use_secret(monkeypatch, "changed-secret")

    assert _put(auth_client, provider="groq", key=GROQ_KEY).status_code == 200
    assert _saved()["api_keys"]["anthropic"] == unreadable
    assert unreadable not in caplog.text

    assert _put(auth_client).status_code == 422
    assert _put(auth_client, key=ANTHROPIC_KEY).status_code == 200
    assert _key_in_use() == ("anthropic", ANTHROPIC_KEY)
