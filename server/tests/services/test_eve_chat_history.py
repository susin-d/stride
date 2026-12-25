"""What Eve's conversations look like when sent to a model and when saved."""

import json

from app.repositories import eve_sessions
from app.services.ai_models.contracts import ToolCall, make_tool_call
from app.services.ai_models.loop import run_tool_loop_stream
from app.services.eve import chat_history, chat_stream
from app.services.eve.chat_context import ChatContext
from app.services.eve.chat_history import keep_saved_details, model_messages, visible_history
from tests.support import TEST_USER, get_sql_client, seed_user
from tests.support.fakes import StreamingScriptedProvider, simple_config, text_round

PNG = "data:image/png;base64,aGk="


def _user(text, **extra):
    return {"role": "user", "content": text, **extra}


def _eve(text, **extra):
    return {"role": "assistant", "content": text, **extra}


def test_the_model_gets_file_contents_and_images_but_the_chat_keeps_only_the_text():
    message = _user(
        "[Context] page: todo\nSummarize",
        attachments=[{"name": "a.txt", "text": "hello"}, {"name": "b.png", "data_url": PNG}],
    )
    sent = model_messages([message])[0]
    assert "[Attached file: a.txt]\n```\nhello\n```" in sent["content"]
    assert [image["name"] for image in sent["attachments"]] == ["b.png"]
    assert visible_history([message]) == [
        _user("Summarize", attachments=[{"name": "a.txt", "text": "hello"}, {"name": "b.png"}])
    ]


def test_old_messages_are_left_out_when_the_chat_is_too_long():
    chat = [_user("a" * 50), _eve("b" * 50), _user("c" * 50), _eve("d" * 50), _user("e" * 50)]
    assert [m["content"][0] for m in model_messages(chat, max_chars=170)] == ["c", "d", "e"]
    # A reply without its question is dropped too
    assert [m["content"][0] for m in model_messages(chat, max_chars=110)] == ["e"]
    assert [m["content"][0] for m in model_messages(chat, max_chars=10)] == ["e"]


def test_saved_details_stay_with_unchanged_messages_only():
    saved = [_user("one"), _eve("two", steps=[{"name": "search_web"}])]
    assert keep_saved_details([_user("one"), _eve("two"), _user("three")], saved) == [*saved, _user("three")]
    assert keep_saved_details([_user("one"), _eve("changed")], saved)[1] == _eve("changed")


def test_steps_are_saved_with_the_reply_and_survive_the_next_turn(db, monkeypatch):
    seed_user()
    database = get_sql_client()
    provider = StreamingScriptedProvider(
        [
            text_round([], [ToolCall("c1", "create_chart", {"title": "x" * 500, "labels": ["a"]})]),
            text_round(["Done"]),
            text_round(["Welcome"]),
        ]
    )
    monkeypatch.setattr(chat_stream, "any_provider_available", lambda: True)
    monkeypatch.setattr(chat_stream, "extract_and_save_memories", lambda *a: None)
    monkeypatch.setattr(
        "app.services.eve.chat_context.dispatch_tool", lambda *a: ({"path": "media/chart.png", "bytes": 5}, None, None)
    )
    monkeypatch.setattr(
        chat_stream,
        "resolve_chat_context",
        lambda client, user_id, messages, *a, **k: ChatContext(
            client, user_id, "", simple_config(), provider, model_messages(messages)
        ),
    )

    first = [_user("Draw")]
    done = list(chat_stream.stream_chat_with_eve(database, TEST_USER, first))[-1]
    step = done["steps"][0]
    assert step["result"] == {"path": "media/chart.png"}
    assert len(step["arguments"]["title"]) == 200 and "labels" not in step["arguments"]

    second = [*first, _eve("Done"), _user("Thanks")]
    list(chat_stream.stream_chat_with_eve(database, TEST_USER, second, done["session_id"]))
    messages = eve_sessions.get_session(database, TEST_USER["uid"], done["session_id"])["messages"]
    assert [m["content"] for m in messages] == ["Draw", "Done", "Thanks", "Welcome"]
    assert messages[1]["steps"] == done["steps"]


def test_a_cut_off_tool_call_is_not_run():
    provider = StreamingScriptedProvider(
        [text_round([], [make_tool_call("c1", "write_studio_files", '{"files": [{"pa')]), text_round(["ok"])]
    )
    ran = []
    events = list(
        run_tool_loop_stream(provider, simple_config(), "", [_user("hi")], [], lambda *call: ran.append(call))
    )
    assert ran == []
    ended = next(event for event in events if event["type"] == "tool_end")
    assert "smaller parts" in json.loads(ended["output"])["error"]


def test_long_messages_are_accepted_and_only_images_can_be_sent_as_data(auth_client):
    def save(message):
        return auth_client.post("/api/v1/eve/sessions", json={"messages": [message]}).status_code

    assert save(_eve("x" * 50_000)) == 201
    assert save(_user("hi", attachments=[{"name": "a.png", "data_url": PNG}])) == 201
    assert save(_user("hi", attachments=[{"name": "a.svg", "data_url": "data:image/svg+xml;base64,aGk="}])) == 422


def test_web_pages_are_saved_as_sources_of_the_reply():
    steps = []
    found = [{"title": "A", "url": "https://a.example", "snippet": "x"}, {"title": "", "url": "javascript:x"}]
    for name, output in (
        ("search_web", {"results": found}),
        ("fetch_web_page", {"url": "https://b.example", "title": "B", "content": "long"}),
        ("list_todos", {"url": "https://c.example"}),
    ):
        chat_history.record_step(steps, {"type": "tool_start", "call_id": name, "name": name})
        chat_history.record_step(steps, {"type": "tool_end", "call_id": name, "output": json.dumps(output)})
    assert [step["result"] for step in steps] == [
        {"sources": [{"title": "A", "url": "https://a.example"}]},
        {"sources": [{"title": "B", "url": "https://b.example"}]},
        {},
    ]
