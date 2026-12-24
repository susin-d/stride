"""Live model discovery: caches tell whole keys apart, and keys stay out of request URLs."""

import asyncio
import logging

import httpx
import pytest

from app.services.ai_models import discovery, unified

FIRST_KEY = "sk-ant-api03-first"
SECOND_KEY = "sk-ant-api03-second"
GEMINI_KEY = "gemini-test-key-111"
GEMINI_REPLY = {"models": [{"name": "models/gemini-live", "supportedGenerationMethods": ["generateContent"]}]}


@pytest.fixture(autouse=True)
def _empty_caches(monkeypatch):
    monkeypatch.setattr(discovery, "_live_model_cache", {})
    monkeypatch.setattr(unified, "_unified_cache", {})


@pytest.fixture()
def requests_sent(monkeypatch):
    """Answer provider requests locally: Anthropic accepts only FIRST_KEY, Gemini accepts any key."""
    sent = []

    def respond(request):
        sent.append(request)
        if request.url.host == "generativelanguage.googleapis.com":
            return httpx.Response(200, json=GEMINI_REPLY)
        if request.headers.get("x-api-key") == FIRST_KEY:
            return httpx.Response(200, json={"data": [{"id": "claude-first"}]})
        return httpx.Response(401, json={})

    def local_client(**_options):
        return httpx.AsyncClient(transport=httpx.MockTransport(respond))

    monkeypatch.setattr(discovery, "create_async_client", local_client)
    return sent


def _ids(models):
    return [model["id"] for model in models]


def test_key_with_the_same_start_does_not_get_another_keys_models(requests_sent):
    assert _ids(asyncio.run(discovery.fetch_provider_models("anthropic", FIRST_KEY))) == ["claude-first"]
    assert asyncio.run(discovery.fetch_provider_models("anthropic", SECOND_KEY)) == []


def test_same_key_is_answered_from_the_cache(requests_sent):
    for _ in range(2):
        assert _ids(asyncio.run(discovery.fetch_provider_models("anthropic", FIRST_KEY))) == ["claude-first"]
    assert len(requests_sent) == 1


def test_unified_list_is_not_shared_between_keys_with_the_same_start(requests_sent):
    first = asyncio.run(unified.discover_all_models({"anthropic": FIRST_KEY}))
    second = asyncio.run(unified.discover_all_models({"anthropic": SECOND_KEY}))
    assert "claude-first" in _ids(first)
    assert "claude-first" not in _ids(second)


def test_expired_lists_are_dropped_and_keys_are_not_kept(monkeypatch):
    monkeypatch.setattr(discovery, "_LIVE_MODEL_TTL", -1)
    discovery._live_cache_set("anthropic", FIRST_KEY, [])
    discovery._live_cache_set("anthropic", SECOND_KEY, [])
    assert len(discovery._live_model_cache) == 1
    assert "sk-ant" not in str(discovery._live_model_cache)


@pytest.mark.parametrize("fetch", [discovery._fetch_gemini_models, unified._fetch_gemini_unified])
def test_gemini_key_goes_in_a_header_and_is_not_logged(requests_sent, caplog, fetch):
    with caplog.at_level(logging.DEBUG), caplog.at_level(logging.DEBUG, logger="httpx"):
        assert _ids(asyncio.run(fetch(GEMINI_KEY))) == ["gemini-live"]

    [request] = requests_sent
    assert request.headers["x-goog-api-key"] == GEMINI_KEY
    assert GEMINI_KEY not in str(request.url)
    assert "generativelanguage" in caplog.text
    assert GEMINI_KEY not in caplog.text
