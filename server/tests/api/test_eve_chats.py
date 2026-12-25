"""API tests: renaming, pinning and searching chats, custom instructions and temporary chats."""

import pytest

from app.repositories import eve_sessions
from app.services.eve import chat_stream
from app.services.eve.chat_context import resolve_chat_context
from app.services.eve.custom_instructions import custom_instructions
from tests.support import TEST_USER, get_sql_client, seed_user

URL = "/api/v1/eve/sessions"
INSTRUCTIONS = "/api/v1/settings/eve-instructions"


@pytest.fixture()
def api(auth_client, db):
    seed_user()
    return auth_client


def _chat(api, *texts):
    messages = [{"role": "user" if n % 2 == 0 else "assistant", "content": text} for n, text in enumerate(texts)]
    return api.post(URL, json={"messages": messages}).json()["session"]["id"]


def _titles(sessions):
    return [session["title"] for session in sessions]


def test_chats_can_be_renamed_and_pinned(api, other_user_headers):
    old, _new = _chat(api, "First"), _chat(api, "Second")
    assert _titles(api.get(URL).json()["sessions"]) == ["Second", "First"]
    changed = api.patch(f"{URL}/{old}", json={"title": "  Trip to Rome ", "pinned": True}).json()
    assert (changed["title"], changed["pinned"], changed["preview"]) == ("Trip to Rome", True, "First")
    _chat(api, "Third")
    assert _titles(api.get(URL).json()["sessions"]) == ["Trip to Rome", "Third", "Second"]
    # Only the given fields change
    assert api.patch(f"{URL}/{old}", json={"pinned": False}).json()["title"] == "Trip to Rome"
    assert api.patch(f"{URL}/{old}", json={"title": " "}).status_code == 422
    assert api.patch(f"{URL}/{old}", json={"pinned": True}, headers=other_user_headers).status_code == 404


def test_search_looks_into_all_messages(api, other_user_headers):
    long_answer = f"{'word ' * 40}the Größe is \"42\" 100% sure{' word' * 40}"
    _chat(api, "How big?", long_answer)
    _chat(api, "Something else")

    def found(text, **options):
        return api.get(f"{URL}/search", params={"q": text}, **options).json()

    for text in ("größe", 'is "42"', "100%", "SURE"):
        (match,) = found(text)
        assert text.casefold() in match["preview"].casefold() and len(match["preview"]) < 100
    assert _titles(found("something")) == ["Something else"]
    # Names of stored fields and wildcards are not content
    assert found("assistant") == found("role") == found("w%d") == found("  ") == []
    assert found("größe", headers=other_user_headers) == []


def test_custom_instructions_reach_every_chat_but_not_other_people(api, monkeypatch):
    assert api.get(INSTRUCTIONS).json() == {"about_user": "", "answer_style": ""}
    assert custom_instructions(get_sql_client(), TEST_USER["uid"]) == ""
    saved = api.put(INSTRUCTIONS, json={"about_user": " Nurse in Pune ", "answer_style": "Short answers"}).json()
    assert saved == api.get(INSTRUCTIONS).json() == {"about_user": "Nurse in Pune", "answer_style": "Short answers"}
    assert api.put(INSTRUCTIONS, json={"about_user": "x" * 1501}).status_code == 422

    from tests.support.fakes import ScriptedProvider, simple_config

    monkeypatch.setattr("app.services.eve.chat_context.resolve_ai_config", lambda *a, **k: simple_config())
    monkeypatch.setattr("app.services.eve.chat_context.PROVIDER_CLIENTS", {"openai": lambda options: ScriptedProvider([])})
    messages = [{"role": "user", "content": "Hi"}]
    own = resolve_chat_context(get_sql_client(), TEST_USER["uid"], messages)
    assert "Nurse in Pune" in own.instructions and "Short answers" in own.instructions
    # A reply to somebody else on WhatsApp must not tell them about the user
    assert "Nurse" not in resolve_chat_context(get_sql_client(), TEST_USER["uid"], messages, read_only=True).instructions


def test_temporary_chat_is_neither_saved_nor_remembered(api, monkeypatch):
    from tests.support.fakes import StreamingScriptedProvider, simple_config, text_round

    provider = StreamingScriptedProvider([text_round(["Secret answer"])])
    monkeypatch.setattr(chat_stream, "any_provider_available", lambda: True)
    monkeypatch.setattr("app.services.eve.chat_context.resolve_ai_config", lambda *a, **k: simple_config())
    monkeypatch.setattr("app.services.eve.chat_context.PROVIDER_CLIENTS", {"openai": lambda options: provider})
    remembered = []
    monkeypatch.setattr(chat_stream, "extract_and_save_memories", lambda *a: remembered.append(a))
    body = {"messages": [{"role": "user", "content": "Secret"}], "temporary": True}
    reply = api.post("/api/v1/eve/chat/stream", json=body).text
    assert "Secret answer" in reply and '"session_id": "temporary-' in reply
    assert not remembered
    assert eve_sessions.list_sessions(get_sql_client(), TEST_USER["uid"]) == []
    context = resolve_chat_context(get_sql_client(), TEST_USER["uid"], body["messages"], temporary=True)
    assert "remember_memory" not in {tool["name"] for tool in context.tools}
    assert "not available" in context.run_tool("remember_memory", {"content": "Secret"})[0]["error"]


def test_stopped_temporary_reply_is_not_saved(api, monkeypatch):
    events = [{"type": "session", "session_id": "temporary-1"}, {"type": "delta", "text": "Half"}, {"type": "delta", "text": "more"}]
    monkeypatch.setattr(chat_stream, "_stream_turn", lambda *a: (event for event in events))
    monkeypatch.setattr(chat_stream, "_save_history", lambda *a: pytest.fail("A temporary chat was saved"))
    stream = chat_stream.stream_chat_with_eve(
        get_sql_client(), TEST_USER, [{"role": "user", "content": "Hi"}], temporary=True
    )
    next(stream), next(stream)
    stream.close()
