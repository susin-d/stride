"""Unit tests for Pillar 1 (parallel tool loop, truncation, error hints, graceful synthesis)
and Pillar 2 (page_context prompt formatting)."""

import json
import threading
import time
from types import SimpleNamespace

from app.services.ai_models.contracts import AiConfig, ProviderResponse, StreamChunk, ToolCall
from app.services.ai_models.loop import MAX_TOOL_OUTPUT_CHARS, run_tool_loop, run_tool_loop_stream
from app.services.prompts.chats import page_context_instructions


class _FakeClient:
    def __init__(self, responses):
        self._responses = list(responses)
        self.calls = []

    def normalize_messages(self, conversation):
        return list(conversation)

    def continuation(self, response):
        return [{"role": "assistant", "tool_calls": [c.name for c in response.tool_calls]}]

    def tool_result_blocks(self, call, output):
        return [{"role": "tool", "name": call.name, "output": output}]

    def call(self, model, instructions, conversation, tools):
        self.calls.append((model, instructions, list(conversation), list(tools)))
        return self._responses.pop(0)

    def call_stream(self, model, instructions, conversation, tools):
        resp = self.call(model, instructions, conversation, tools)
        if resp.text:
            yield StreamChunk(kind="text_delta", text=resp.text)
        yield StreamChunk(kind="final", response=resp)


def _cfg():
    return AiConfig(provider="openai", model="gpt-test", client_options={})


def test_parallel_read_only_tools_run_concurrently_in_order():
    t1 = ToolCall(call_id="c1", name="search_web", arguments={"q": "a"})
    t2 = ToolCall(call_id="c2", name="search_web", arguments={"q": "b"})
    client = _FakeClient([
        ProviderResponse(text="", tool_calls=[t1, t2], raw={}),
        ProviderResponse(text="Synthesized answer", tool_calls=[], raw={}),
    ])
    barrier = threading.Barrier(2, timeout=2.0)

    def run_tool(name, args):
        barrier.wait()  # Both calls MUST enter concurrently or this times out
        return {"q": args["q"]}, None, None

    text, _, _ = run_tool_loop(
        client, _cfg(), "sys", [{"role": "user", "content": "hi"}],
        [{"name": "search_web"}], run_tool, parallel_tool_names={"search_web"},
    )
    assert text == "Synthesized answer"
    # Verify deterministic call ordering in conversation tool results
    second_conv = client.calls[1][2]
    tool_outputs = [json.loads(m["output"])["q"] for m in second_conv if m.get("role") == "tool"]
    assert tool_outputs == ["a", "b"]


def test_oversized_tool_output_is_truncated_cleanly():
    t1 = ToolCall(call_id="c1", name="fetch_web_page", arguments={"url": "https://example.com"})
    client = _FakeClient([
        ProviderResponse(text="", tool_calls=[t1], raw={}),
        ProviderResponse(text="Done", tool_calls=[], raw={}),
    ])

    def run_tool(name, args):
        return {"body": "x" * (MAX_TOOL_OUTPUT_CHARS + 5000)}, None, None

    run_tool_loop(client, _cfg(), "sys", [{"role": "user", "content": "read"}], [{"name": "fetch_web_page"}], run_tool)
    tool_msg = next(m for m in client.calls[1][2] if m.get("role") == "tool")
    parsed = json.loads(tool_msg["output"])
    assert parsed["_truncated"] is True
    assert "hint" in parsed
    assert len(tool_msg["output"]) <= MAX_TOOL_OUTPUT_CHARS + 500


def test_tool_validation_error_returns_structured_recovery_hint():
    t1 = ToolCall(call_id="c1", name="create_todo", arguments={})
    client = _FakeClient([
        ProviderResponse(text="", tool_calls=[t1], raw={}),
        ProviderResponse(text="Fixed", tool_calls=[], raw={}),
    ])

    def run_tool(name, args):
        raise ValueError("title is required")

    run_tool_loop(client, _cfg(), "sys", [{"role": "user", "content": "add"}], [{"name": "create_todo"}], run_tool)
    tool_msg = next(m for m in client.calls[1][2] if m.get("role") == "tool")
    parsed = json.loads(tool_msg["output"])
    assert parsed["tool"] == "create_todo"
    assert "title is required" in parsed["error"]
    assert "hint" in parsed


def test_max_tool_rounds_falls_back_to_graceful_synthesis(monkeypatch):
    monkeypatch.setattr("app.services.ai_models.loop.MAX_TOOL_ROUNDS", 2)
    t = ToolCall(call_id="c", name="search_web", arguments={"q": "x"})
    client = _FakeClient([
        ProviderResponse(text="", tool_calls=[t], raw={}),
        ProviderResponse(text="", tool_calls=[t], raw={}),
        ProviderResponse(text="Graceful synthesis", tool_calls=[], raw={}),
    ])

    events = list(run_tool_loop_stream(
        client, _cfg(), "sys", [{"role": "user", "content": "deep"}],
        [{"name": "search_web"}], lambda n, a: ({"ok": True}, None, None),
        parallel_tool_names={"search_web"},
    ))
    done = next(e for e in events if e["type"] == "done")
    assert done["message"] == "Graceful synthesis"
    # Final synthesis call must pass tools=[]
    assert client.calls[-1][3] == []


def test_page_context_instructions_formats_active_screen():
    out = page_context_instructions({
        "page": "project-detail",
        "title": "Project",
        "record_type": "project",
        "record_id": "proj-42",
    })
    assert "ACTIVE SCREEN" in out
    assert "project-detail" in out
    assert "proj-42" in out
    assert page_context_instructions(None) == ""


def test_duplicate_tool_calls_in_round_are_deduplicated_and_loop_breaks():
    dup_round = [
        ToolCall(call_id=f"c{i}", name="list_ui_history", arguments={})
        for i in range(15)
    ]
    client = _FakeClient([
        ProviderResponse(text="", tool_calls=dup_round, raw={}),
        ProviderResponse(text="", tool_calls=[ToolCall(call_id="r2", name="list_ui_history", arguments={})], raw={}),
        ProviderResponse(text="", tool_calls=[ToolCall(call_id="r3", name="list_ui_history", arguments={})], raw={}),
        ProviderResponse(text="", tool_calls=[ToolCall(call_id="r4", name="list_ui_history", arguments={})], raw={}),
        ProviderResponse(text="Stopped looping", tool_calls=[], raw={}),
    ])
    executed = []

    def run_tool(name, args):
        executed.append(name)
        return {"history": []}, None, None

    events = list(run_tool_loop_stream(
        client, _cfg(), "sys", [{"role": "user", "content": "hi"}],
        [{"name": "list_ui_history"}], run_tool, parallel_tool_names={"list_ui_history"},
    ))
    done = next(e for e in events if e["type"] == "done")
    assert done["message"] == "Stopped looping"
    # Executed once per round up to MAX_IDENTICAL_CALLS (3), never 15x in one round
    assert len(executed) == 3
    # Final synthesis call passed tools=[]
    assert client.calls[-1][3] == []


def test_consecutive_tool_errors_with_varying_args_break_loop():
    """Even when a model varies arguments (echo end1, echo end2...), 4 consecutive errors stop the loop."""
    responses = [
        ProviderResponse(
            text="",
            tool_calls=[ToolCall(call_id=f"c{i}", name="run_studio_command", arguments={"command": f"echo end{i}"})],
            raw={},
        )
        for i in range(4)
    ]
    responses.append(ProviderResponse(text="Stopped after repeated errors", tool_calls=[], raw={}))
    client = _FakeClient(responses)
    executed = []

    def run_tool(name, args):
        executed.append(args["command"])
        raise ValueError("'echo' is not allowed.")

    events = list(run_tool_loop_stream(
        client, _cfg(), "sys", [{"role": "user", "content": "hi"}],
        [{"name": "run_studio_command"}], run_tool,
    ))
    done = next(e for e in events if e["type"] == "done")
    assert done["message"] == "Stopped after repeated errors"
    assert len(executed) == 4
    assert client.calls[-1][3] == []
