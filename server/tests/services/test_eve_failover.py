"""Eve with another model, and Eve answering somebody other than her owner."""

import pytest

from app.services.ai_models import AIServiceError
from app.services.ai_models.contracts import AiConfig
from app.services.eve import chat, chat_stream, failover
from app.services.eve.chat_context import ChatContext
from app.services.eve.tools import EVE_TOOLS, READ_ONLY_TOOL_NAMES, REPEATABLE_TOOL_NAMES

DOWN = AIServiceError("overloaded", kind="server", status_code=503)


@pytest.fixture
def context(monkeypatch):
    monkeypatch.setattr(failover, "has_server_key", lambda provider: provider in ("openai", "gemini"))
    monkeypatch.setattr(
        failover, "build_ai_config", lambda provider, model: AiConfig(provider, model or f"{provider}-default", {})
    )
    monkeypatch.setattr(failover, "PROVIDER_CLIENTS", {name: lambda options: object() for name in ("openai", "gemini")})
    return ChatContext(None, "user-1", "", AiConfig("openai", "big", {}), object(), [])


def _models(context, error):
    return [(config.provider, config.model) for _, config in failover.other_models(context, error)]


def test_a_server_problem_moves_on_to_another_provider(context):
    assert _models(context, DOWN) == [("gemini", "gemini-default")]


def test_out_of_quota_tries_the_default_model_first(context):
    quota = AIServiceError("quota", kind="quota")
    assert _models(context, quota) == [("openai", "openai-default"), ("gemini", "gemini-default")]


@pytest.mark.parametrize("error", [AIServiceError("bad key", kind="auth"), RuntimeError("bug")])
def test_other_errors_are_not_repeated(context, error):
    assert _models(context, error) == []


def test_nothing_is_repeated_after_eve_changed_something(context, monkeypatch):
    monkeypatch.setattr("app.services.eve.chat_context.dispatch_tool", lambda *_: ({}, "todos", None))
    context.run_tool("list_workspace_records", {})
    assert _models(context, DOWN)
    context.run_tool("create_workspace_record", {})
    assert _models(context, DOWN) == []


def test_chat_and_stream_answer_with_the_other_model(context, monkeypatch):
    def run(client, config, *_, **__):
        if config.provider == "openai":
            raise DOWN
        return "hello", [], []

    def stream(client, config, *_, **__):
        if config.provider == "openai":
            raise DOWN
        yield {"type": "delta", "text": "hello"}
        yield {"type": "done", "message": "hello"}

    monkeypatch.setattr(chat, "run_tool_loop", run)
    monkeypatch.setattr(chat_stream, "run_tool_loop_stream", stream)
    assert chat._answer(context)[0] == "hello"
    assert list(chat_stream._answer_events(context)) == [{"type": "delta", "text": "hello"}]


def test_unexpected_errors_keep_their_text_to_the_log(context, monkeypatch):
    def fail(*_, **__):
        raise RuntimeError("password=hunter2")

    monkeypatch.setattr(chat, "run_tool_loop", fail)
    monkeypatch.setattr(chat_stream, "run_tool_loop_stream", fail)
    with pytest.raises(chat.EveChatError) as error:
        chat._answer(context)
    assert "hunter2" not in str(error.value)
    (event,) = chat_stream._answer_events(context)
    assert event["type"] == "error" and "hunter2" not in event["detail"]


def test_known_names_only():
    names = {tool["name"] for tool in EVE_TOOLS}
    assert READ_ONLY_TOOL_NAMES <= names
    assert REPEATABLE_TOOL_NAMES <= names


def test_a_contact_gets_neither_the_tools_nor_their_effects(monkeypatch):
    used = []
    monkeypatch.setattr("app.services.eve.chat_context.dispatch_tool", lambda *call: used.append(call[2]) or ({}, None, None))
    context = ChatContext(None, "user-1", "", AiConfig("openai", "m", {}), object(), [], read_only=True)
    assert {tool["name"] for tool in context.tools} == READ_ONLY_TOOL_NAMES
    for name in ("delete_workspace_record", "http_request", "run_workspace_command", "fetch_web_page", "list_tasks"):
        assert "error" in context.run_tool(name, {})[0]
    context.run_tool("search_workspace", {"query": "x"})
    assert used == ["search_workspace"]


@pytest.mark.parametrize("from_owner", [True, False])
def test_whatsapp_gives_full_tools_to_the_owner_only(monkeypatch, db, from_owner):
    import asyncio

    from app.services import eve
    from app.services.whatsapp.eve_ai import handle_eve_response
    from tests.support.db import get_sql_client, seed_user

    seed_user(uid="user-1", email="user@example.com")
    seen = {}
    monkeypatch.setattr(eve, "chat_with_eve", lambda **options: (seen.update(options), ("ok", [], []))[1])
    asyncio.run(
        handle_eve_response(get_sql_client(), "user-1", "123@s.whatsapp.net", "@eve hi", from_owner=from_owner)
    )
    assert seen["read_only"] is not from_owner
