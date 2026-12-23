import asyncio
import threading
import time
import unittest
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from app.core.auth import get_current_user
from app.main import app
from app.services.eve import chat_stream, live_runs

USER = {"uid": "live-user"}


def _wait_for(check, timeout=5):
    deadline = time.monotonic() + timeout
    while not check():
        if time.monotonic() > deadline:
            raise AssertionError("Timed out")
        time.sleep(0.005)


async def _collect(run, after=0):
    return [event async for event in run.follow(after)]


class TestLiveRuns(unittest.TestCase):
    def setUp(self):
        live_runs._registry.clear()

    def _start(self, gate, user_id="live-user"):
        def reply():
            yield {"type": "session", "session_id": "s1"}
            yield {"type": "delta", "text": "Hel"}
            gate.wait(5)
            yield {"type": "delta", "text": "lo"}
            yield {"type": "done", "message": "Hello"}

        run = live_runs.start_run(user_id, reply(), lambda: None)
        _wait_for(lambda: len(run._events) >= 2)
        return run

    def test_second_reader_gets_the_whole_reply_while_it_is_running(self):
        gate = threading.Event()
        self._start(gate)
        run = live_runs.find_run("live-user", "s1")

        async def rejoin():
            reader = asyncio.create_task(_collect(run))
            await asyncio.sleep(0.05)
            self.assertFalse(reader.done())
            gate.set()
            return await asyncio.wait_for(reader, 5)

        self.assertEqual([event["type"] for event in asyncio.run(rejoin())], ["session", "delta", "delta", "done"])

    def test_after_skips_events_already_received(self):
        gate = threading.Event()
        gate.set()
        run = self._start(gate)
        _wait_for(lambda: run.finished)
        self.assertEqual([event["type"] for event in asyncio.run(_collect(run, 3))], ["done"])

    def test_finished_runs_are_only_found_when_asked_for(self):
        gate = threading.Event()
        gate.set()
        run = self._start(gate)
        _wait_for(lambda: run.finished)
        self.assertIsNone(live_runs.find_run("live-user", "s1"))
        self.assertIs(live_runs.find_run("live-user", "s1", include_finished=True), run)

    def test_other_users_cannot_reach_a_run(self):
        gate = threading.Event()
        self._start(gate)
        self.assertIsNone(live_runs.find_run("someone-else", "s1"))
        gate.set()

    def test_resume_and_stop_routes(self):
        gate = threading.Event()
        run = self._start(gate)
        previous = app.dependency_overrides.get(get_current_user)
        app.dependency_overrides[get_current_user] = lambda: USER
        try:
            client = TestClient(app)
            self.assertEqual(client.get("/api/v1/eve/chat/stream/unknown").status_code, 404)
            self.assertEqual(client.post("/api/v1/eve/chat/stream/s1/stop").status_code, 204)
            gate.set()
            _wait_for(lambda: run.finished)
            self.assertEqual(client.get("/api/v1/eve/chat/stream/s1").status_code, 404)
            replay = client.get("/api/v1/eve/chat/stream/s1?after=1")
            self.assertEqual(replay.status_code, 200)
            self.assertIn('"text": "Hel"', replay.text)
            self.assertNotIn('"done"', replay.text)
            self.assertTrue(replay.text.rstrip().endswith("[DONE]"))
        finally:
            if previous is None:
                app.dependency_overrides.pop(get_current_user, None)
            else:
                app.dependency_overrides[get_current_user] = previous


class TestChatStreamPersistence(unittest.TestCase):
    MESSAGES = [{"role": "user", "content": "[Context] Current page: eve\n\nPlan my day"}]

    def _stream(self, events):
        sessions = MagicMock()
        sessions.create_session.return_value = {"id": "new-1"}
        for target, value in (
            ("eve_sessions", sessions),
            ("any_provider_available", lambda: True),
            ("resolve_chat_context", MagicMock()),
            ("run_tool_loop_stream", lambda *args, **kwargs: iter(events)),
            ("extract_and_save_memories", MagicMock()),
        ):
            patcher = patch.object(chat_stream, target, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        return sessions, chat_stream.stream_chat_with_eve(MagicMock(), USER, self.MESSAGES)

    def test_message_is_saved_and_id_sent_before_the_reply(self):
        sessions, stream = self._stream([{"type": "delta", "text": "Sure"}, {"type": "done", "message": "Sure"}])
        self.assertEqual(next(stream), {"type": "session", "session_id": "new-1"})
        self.assertEqual(sessions.create_session.call_args.args[2], [{"role": "user", "content": "Plan my day"}])
        self.assertEqual([event["type"] for event in stream], ["delta", "done"])
        self.assertEqual(sessions.save_messages.call_args.args[3][-1], {"role": "assistant", "content": "Sure"})

    def test_stopping_early_saves_the_partial_reply(self):
        sessions, stream = self._stream([{"type": "delta", "text": "Half"}, {"type": "delta", "text": " more"}])
        next(stream)
        next(stream)
        stream.close()
        self.assertEqual(sessions.save_messages.call_args.args[3][-1], {"role": "assistant", "content": "Half"})
        sessions.create_session.assert_called_once()


if __name__ == "__main__":
    unittest.main()
