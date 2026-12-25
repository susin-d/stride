"""API tests: Eve's skills, and using one in a chat."""

import pytest

from app.repositories import eve_sessions
from app.services.ai_models.contracts import ToolCall
from app.services.eve import chat_context, chat_stream
from app.services.eve.dispatcher import dispatch_tool
from app.services.eve.tools import EVE_TOOLS, READ_ONLY_TOOL_NAMES
from tests.support import TEST_USER, get_sql_client, seed_user
from tests.support.fakes import StreamingScriptedProvider, simple_config, text_round

URL = "/api/v1/eve/skills"
OWN = {"name": "Standup", "command": "standup", "description": "Daily update", "instructions": "Write three lines."}


@pytest.fixture()
def api(auth_client, db):
    seed_user()
    return auth_client


def _by_command(api, **options):
    return {skill["command"]: skill for skill in api.get(URL, **options).json()["skills"]}


def test_own_skills_can_be_changed_and_deleted(api, other_user_headers):
    created = api.post(URL, json=OWN)
    assert created.status_code == 201
    skill = created.json()
    assert not skill["built_in"] and skill["enabled"]
    url = f"{URL}/{skill['id']}"

    assert api.patch(url, json={"name": "Daily"}).json()["name"] == "Daily"
    assert api.patch(url, json={"command": "standup"}).status_code == 200
    # Nobody else sees or changes it
    assert "standup" not in _by_command(api, headers=other_user_headers)
    assert api.patch(url, json={"name": "x"}, headers=other_user_headers).status_code == 404
    assert api.delete(url, headers=other_user_headers).status_code == 404

    assert api.delete(url).status_code == 204
    assert "standup" not in _by_command(api)


def test_built_in_skills_can_only_be_turned_off(api):
    skill = _by_command(api)["weekly-report"]
    url = f"{URL}/{skill['id']}"
    assert skill["built_in"] and skill["enabled"]
    assert api.patch(url, json={"instructions": "x"}).status_code == 400
    assert api.delete(url).status_code == 400
    assert api.patch(url, json={"enabled": False}).json()["enabled"] is False
    assert _by_command(api)["weekly-report"]["enabled"] is False
    assert api.patch(url, json={"enabled": True}).json()["enabled"] is True


@pytest.mark.parametrize(
    ("changes", "status"),
    [({"command": "weekly-report"}, 400), ({"command": "Not valid"}, 422), ({"instructions": "  "}, 422)],
)
def test_unusable_skills_are_refused(api, changes, status):
    assert api.post(URL, json={**OWN, **changes}).status_code == status


def test_eve_loads_only_enabled_skills(api):
    database = get_sql_client()
    result, *_ = dispatch_tool(database, TEST_USER["uid"], "use_skill", {"command": "/email-draft"})
    assert "Draft an email" in result["instructions"]
    api.patch(f"{URL}/builtin-email-draft", json={"enabled": False})
    with pytest.raises(ValueError, match="no skill"):
        dispatch_tool(database, TEST_USER["uid"], "use_skill", {"command": "email-draft"})
    # Replies to contacts must not follow the user's private instructions
    assert "use_skill" in {tool["name"] for tool in EVE_TOOLS}
    assert "use_skill" not in READ_ONLY_TOOL_NAMES


def test_the_chosen_skill_reaches_the_model_and_stays_with_the_message(api, monkeypatch):
    skill = api.post(URL, json=OWN).json()
    provider = StreamingScriptedProvider([text_round([], [ToolCall("c1", "use_skill", {"command": "standup"})]), text_round(["Ok"])])
    monkeypatch.setattr(chat_stream, "any_provider_available", lambda: True)
    monkeypatch.setattr(chat_stream, "extract_and_save_memories", lambda *a: None)
    monkeypatch.setattr(chat_context, "resolve_ai_config", lambda *a, **k: simple_config())
    monkeypatch.setattr(chat_context, "PROVIDER_CLIENTS", {"openai": lambda options: provider})
    monkeypatch.setattr(chat_context, "build_memory_instructions", lambda *a, **k: "")
    database = get_sql_client()

    def ask(skill_id):
        return list(chat_stream.stream_chat_with_eve(database, TEST_USER, [{"role": "user", "content": "Go"}], skill_id=skill_id))

    done = ask(skill["id"])[-1]
    sent = provider.calls[0]["instructions"]
    assert "Write three lines." in sent and "- weekly-report:" in sent
    saved = eve_sessions.get_session(database, TEST_USER["uid"], done["session_id"])["messages"]
    assert saved[0]["skill"] == {"id": skill["id"], "name": "Standup"}
    assert done["steps"][0]["name"] == "use_skill"

    assert ask("missing")[-1]["code"] == "skill_not_found"
