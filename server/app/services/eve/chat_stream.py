"""Eve chat streaming orchestrator - single responsibility: SSE event generator
over the provider tool loop with session persistence."""

import logging
import threading
import time
from collections.abc import Generator, Iterator
from typing import Any
from uuid import uuid4

from app.db import SqlClient

from app.repositories import eve_sessions
from app.services.ai_models import AIServiceError, any_provider_available, run_tool_loop_stream
from app.services.ai_models.contracts import AiConfig, ProviderClient
from app.services.eve.auto_memory import extract_and_save_memories
from app.services.eve.chat import UNEXPECTED_ERROR
from app.services.eve.chat_context import ChatContext, resolve_chat_context
from app.services.eve.chat_history import keep_saved_details, record_step, reply_message, visible_history
from app.services.eve.failover import other_models
from app.services.eve.skills import SkillError, get_skill
from app.services.eve.tools import REPEATABLE_TOOL_NAMES

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Session-ID validation cache (P3) -- avoids a DB read on every continuation
# turn. Keyed by user_id -> set of known-valid session IDs with expiry.
# Max 20 entries per user, 5-minute TTL.
# ---------------------------------------------------------------------------
_SESSION_CACHE_TTL = 300  # 5 minutes
_MAX_SESSION_CACHE = 20
_session_cache: dict[str, tuple[float, set[str]]] = {}  # user_id -> (expiry, ids)


def _session_cache_has(user_id: str, session_id: str) -> bool:
    entry = _session_cache.get(user_id)
    if entry and entry[0] > time.monotonic() and session_id in entry[1]:
        return True
    return False


def _session_cache_add(user_id: str, session_id: str) -> None:
    entry = _session_cache.get(user_id)
    now = time.monotonic()
    if entry and entry[0] > now:
        ids = entry[1]
        if len(ids) >= _MAX_SESSION_CACHE:
            ids.pop()  # evict arbitrary entry when full
        ids.add(session_id)
        _session_cache[user_id] = (entry[0], ids)
    else:
        _session_cache[user_id] = (now + _SESSION_CACHE_TTL, {session_id})


def _save_history(
    database: SqlClient, user_id: str, session_id: str | None, history: list[dict[str, Any]],
) -> str | None:
    """Save the conversation, creating its session when needed. Returns the session id."""
    try:
        if session_id:
            saved = eve_sessions.get_session(database, user_id, session_id)["messages"] or []
            eve_sessions.save_messages(database, user_id, session_id, keep_saved_details(history, saved))
        else:
            session_id = eve_sessions.create_session(database, user_id, history)["id"]
        _session_cache_add(user_id, session_id)
    except Exception as error:
        logger.error(
            "[Eve Chat Stream] Session persistence failed for user %s: %s", user_id, error, exc_info=True,
        )
    return session_id


def stream_chat_with_eve(
    database: SqlClient,
    user: dict,
    messages: list[dict[str, str]],
    session_id: str | None = None,
    provider: str | None = None,
    model: str | None = None,
    skill_id: str | None = None,
    temporary: bool = False,
    page_context: dict[str, Any] | None = None,
) -> Iterator[dict[str, Any]]:
    """Stream one turn (see ``_stream_turn``). Closing it early saves the partial reply.

    A ``temporary`` chat is not saved, and nothing from it is remembered.
    """
    partial: list[str] = []
    steps: list[dict[str, Any]] = []
    answered = False
    turn = _stream_turn(
        database, user, messages, session_id, provider, model, skill_id, steps, temporary, page_context,
    )
    try:
        for event in turn:
            record_step(steps, event)
            if event["type"] == "session":
                session_id = event["session_id"]
            elif event["type"] == "delta":
                partial.append(event.get("text") or "")
            elif event["type"] == "done":
                answered = True
            yield event
    except GeneratorExit:
        turn.close()
        text = "".join(partial).strip()
        if text and session_id and not answered and not temporary:
            history = [*visible_history(messages), reply_message(text, steps)]
            _save_history(database, user["uid"], session_id, history)
        raise


def _error_event(prefix: str, error: Exception) -> dict[str, Any]:
    known = isinstance(error, AIServiceError)
    return {
        "type": "error",
        "detail": f"{prefix}: {error}" if known else UNEXPECTED_ERROR,
        "code": error.kind if known else "provider_error",
        "status": error.status_code if known else 502,
        "retry_after": error.retry_after if known else None,
    }


def _model_events(context: ChatContext, client: ProviderClient, config: AiConfig) -> Generator[dict, None, dict | None]:
    """Yield what one model says and does; returns its closing event."""
    for event in run_tool_loop_stream(
        client,
        config,
        context.instructions,
        context.conversation,
        context.tools,
        context.run_tool,
        usage_user_id=context.user_id,
        usage_kind="chat",
        parallel_tool_names=REPEATABLE_TOOL_NAMES,
    ):
        if event.get("type") == "done":
            return dict(event)
        yield event
    return None


def _answer_events(context: ChatContext) -> Generator[dict, None, dict | None]:
    """The chosen model's events, or another one's when that has a temporary problem.

    Returns the closing event, or None after an error event.
    """
    config = context.config
    try:
        return (yield from _model_events(context, context.client, config))
    except Exception as error:  # noqa: BLE001 - every failure must reach the client as an event
        logger.error(
            "[Eve Chat Stream] %s/%s failed for user %s: %s: %s",
            config.provider, config.model, context.user_id, type(error).__name__, error, exc_info=True,
        )
        for client, other in other_models(context, error):
            try:
                done = yield from _model_events(context, client, other)
            except Exception as next_error:  # noqa: BLE001 - the first error is the one to report
                logger.warning("[Eve Chat Stream] %s/%s failed too: %s", other.provider, other.model, next_error)
                continue
            if done is not None:
                return done
        yield _error_event(f"Eve AI service error ({config.provider}/{config.model})", error)
        return None


def _stream_turn(
    database: SqlClient,
    user: dict,
    messages: list[dict[str, str]],
    session_id: str | None,
    provider: str | None,
    model: str | None,
    skill_id: str | None,
    steps: list[dict[str, Any]],
    temporary: bool,
    page_context: dict[str, Any] | None = None,
) -> Iterator[dict[str, Any]]:
    """Yield streaming events for an Eve chat turn.

    Event contract (JSON-serializable dicts):
    - {type: session, session_id: str} - first event, once the user's message is saved
    - {type: delta, text: str}
    - {type: tool_start, name: str} / {type: tool_end, name: str}
    - {type: done, message: str, steps: [...], changed_resources: [...], actions: [...], session_id: str}
    - {type: error, detail: str}

    The user's message is saved before the reply starts, so a reload can find the
    chat; the reply is saved when it completes.
    """
    user_id = user.get("uid")
    if not any_provider_available():
        logger.error(
            "[Eve Chat Stream] Chat request rejected: No AI provider configured "
            "on server or in user settings for user %s", user_id
        )
        yield {
            "type": "error",
            "detail": (
                "Eve is not configured. Add an AI provider API key "
                "(OPENAI_API_KEY, ANTHROPIC_API_KEY, or GEMINI_API_KEY) on the "
                "server, or configure a provider key in Settings > AI Models."
            ),
        }
        return

    # P3: Skip the DB read for session validation on continuation turns using
    # a short-lived in-memory cache of known-valid session IDs.
    if session_id and not temporary:
        if _session_cache_has(user_id, session_id):
            pass  # cache hit -- skip DB read
        else:
            try:
                eve_sessions.get_session(database, user_id, session_id)
                _session_cache_add(user_id, session_id)
            except ValueError as error:
                logger.warning(
                    "[Eve Chat Stream] Session '%s' not found for user %s: %s",
                    session_id, user_id, error,
                )
                yield {"type": "error", "detail": str(error)}
                return

    try:
        skill = get_skill(database, user_id, skill_id) if skill_id else None
        context = resolve_chat_context(
            database, user_id, messages, provider, model,
            skill=skill, temporary=temporary, page_context=page_context,
        )
    except SkillError as error:
        yield {"type": "error", "detail": str(error), "code": "skill_not_found", "status": 404}
        return
    except Exception as error:
        logger.error(
            "[Eve Chat Stream] AI config error for user %s: %s: %s",
            user_id, type(error).__name__, error, exc_info=True,
        )
        yield _error_event("Eve AI service error", error)
        return

    history = visible_history(messages)
    if skill:
        history[-1]["skill"] = {"id": skill["id"], "name": skill["name"]}
    # Without a saved chat, the id only serves to stop the reply or to rejoin it
    session_id = f"temporary-{uuid4()}" if temporary else _save_history(database, user_id, session_id, history)
    if session_id:
        yield {"type": "session", "session_id": session_id}

    done_event = yield from _answer_events(context)
    if done_event is None:
        return

    assistant_reply = done_event["message"]
    done_event["steps"] = steps
    if temporary:
        yield done_event
        return
    done_event["session_id"] = _save_history(
        database, user_id, session_id, [*history, reply_message(assistant_reply, steps)],
    )

    # P4/P5: Yield done to the client FIRST, then extract memories in a daemon
    # thread. This removes the full second LLM round-trip from user-visible
    # latency -- auto-remember is background housekeeping, not part of the response.
    yield done_event

    threading.Thread(
        target=extract_and_save_memories,
        args=(database, user, messages, assistant_reply),
        daemon=True,
    ).start()
