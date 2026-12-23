"""Eve chat streaming orchestrator - single responsibility: SSE event generator
over the provider tool loop with session persistence."""

import logging
import threading
import time
from collections.abc import Iterator
from typing import Any

from app.db import SqlClient

from app.repositories import eve_sessions
from app.services.ai_models import PROVIDER_CLIENTS, any_provider_available, has_server_key, run_tool_loop_stream
from app.services.ai_models.config import build_ai_config
from app.services.eve.auto_memory import extract_and_save_memories
from app.services.eve.chat_context import resolve_chat_context
from app.services.eve.tools import EVE_TOOLS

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


_FALLBACK_ORDER = ["openrouter", "openai", "anthropic", "gemini", "groq", "ollama", "opencode"]


_CONTEXT_LINE_PREFIX = "[Context]"


def _visible_history(messages: list[dict[str, str]]) -> list[dict[str, str]]:
    """Messages as the user saw them, without the page context added for the model."""
    history = []
    for entry in messages:
        lines = entry["content"].split("\n")
        while lines and lines[0].startswith(_CONTEXT_LINE_PREFIX):
            lines.pop(0)
        history.append({"role": entry["role"], "content": "\n".join(lines).strip() or entry["content"]})
    return history


def _save_history(
    database: SqlClient, user_id: str, session_id: str | None, history: list[dict[str, str]],
) -> str | None:
    """Save the conversation, creating its session when needed. Returns the session id."""
    try:
        if session_id:
            eve_sessions.save_messages(database, user_id, session_id, history)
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
) -> Iterator[dict[str, Any]]:
    """Stream one turn (see ``_stream_turn``). Closing it early saves the partial reply."""
    partial: list[str] = []
    answered = False
    turn = _stream_turn(database, user, messages, session_id, provider, model)
    try:
        for event in turn:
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
        if text and session_id and not answered:
            history = [*_visible_history(messages), {"role": "assistant", "content": text}]
            _save_history(database, user["uid"], session_id, history)
        raise


def _stream_turn(
    database: SqlClient,
    user: dict,
    messages: list[dict[str, str]],
    session_id: str | None,
    provider: str | None,
    model: str | None,
) -> Iterator[dict[str, Any]]:
    """Yield streaming events for an Eve chat turn.

    Event contract (JSON-serializable dicts):
    - {type: session, session_id: str} - first event, once the user's message is saved
    - {type: delta, text: str}
    - {type: tool_start, name: str} / {type: tool_end, name: str}
    - {type: done, message: str, changed_resources: [...], actions: [...], session_id: str}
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
    if session_id:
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
        context = resolve_chat_context(database, user_id, messages, provider, model)
    except Exception as error:
        logger.error(
            "[Eve Chat Stream] AI config error for user %s: %s: %s",
            user_id, type(error).__name__, error, exc_info=True,
        )
        kind = getattr(error, "kind", "provider_error")
        code = getattr(error, "status_code", 502)
        yield {
            "type": "error",
            "detail": f"Eve AI service error: {error}",
            "code": kind,
            "status": code,
            "retry_after": getattr(error, "retry_after", None),
        }
        return

    visible_history = _visible_history(messages)
    session_id = _save_history(database, user_id, session_id, visible_history)
    if session_id:
        yield {"type": "session", "session_id": session_id}

    done_event: dict[str, Any] | None = None
    try:
        for event in run_tool_loop_stream(
            context.client,
            context.config,
            context.instructions,
            context.conversation,
            EVE_TOOLS,
            context.run_tool,
            usage_user_id=user_id,
            usage_kind="chat",
        ):
            if event.get("type") == "done":
                done_event = dict(event)
            else:
                yield event
    except Exception as error:
        logger.error(
            "[Eve Chat Stream] Stream failed with provider='%s', model='%s' for user %s: %s: %s",
            context.config.provider, context.config.model, user_id, type(error).__name__, error,
            exc_info=True,
        )
        kind = getattr(error, "kind", "provider_error")
        code = getattr(error, "status_code", 502)
        # Fallback for transient server/quota errors -- try next available provider once
        if kind in ("server", "quota"):
            fallback_done: dict[str, Any] | None = None
            # For quota, first try same provider with default/free model
            if kind == "quota":
                try:
                    default_config = build_ai_config(context.config.provider, None)
                    if default_config.model != context.config.model and has_server_key(default_config.provider):
                        fallback_client = PROVIDER_CLIENTS[default_config.provider](default_config.client_options)
                        logger.warning(
                            "[Eve Chat Stream] Quota fallback %s/%s -> %s/%s (same provider default)",
                            context.config.provider, context.config.model,
                            default_config.provider, default_config.model,
                        )
                        for fb_event in run_tool_loop_stream(
                            fallback_client, default_config,
                            context.instructions, context.conversation,
                            EVE_TOOLS, context.run_tool,
                            usage_user_id=user_id, usage_kind="chat",
                        ):
                            if fb_event.get("type") == "done":
                                fallback_done = dict(fb_event)
                            else:
                                yield fb_event
                        if fallback_done is not None:
                            done_event = fallback_done
                except Exception as fb_err:
                    logger.warning("[Eve Chat Stream] Same-provider fallback failed: %s", fb_err)
                if (
                    fallback_done is None
                    and context.config.provider == "openrouter"
                    and context.config.model != "openrouter/free"
                ):
                    try:
                        if has_server_key("openrouter"):
                            free_config = build_ai_config("openrouter", "openrouter/free")
                            fallback_client = PROVIDER_CLIENTS["openrouter"](free_config.client_options)
                            logger.warning("[Eve Chat Stream] Quota fallback to openrouter/free after %s", error)
                            for fb_event in run_tool_loop_stream(
                                fallback_client, free_config,
                                context.instructions, context.conversation,
                                EVE_TOOLS, context.run_tool,
                                usage_user_id=user_id, usage_kind="chat",
                            ):
                                if fb_event.get("type") == "done":
                                    fallback_done = dict(fb_event)
                                else:
                                    yield fb_event
                            if fallback_done is not None:
                                done_event = fallback_done
                    except Exception as fb_err:
                        logger.warning("[Eve Chat Stream] openrouter/free fallback failed: %s", fb_err)
            if fallback_done is None:
                for fallback_provider in _FALLBACK_ORDER:
                    if fallback_provider == context.config.provider:
                        continue
                    if not has_server_key(fallback_provider):
                        continue
                    try:
                        fallback_config = build_ai_config(fallback_provider, None)
                        fallback_client = PROVIDER_CLIENTS[fallback_provider](fallback_config.client_options)
                        logger.warning(
                            "[Eve Chat Stream] Fallback %s/%s -> %s/%s after %s: %s",
                            context.config.provider, context.config.model,
                            fallback_provider, fallback_config.model,
                            kind, error,
                        )
                        for fb_event in run_tool_loop_stream(
                            fallback_client, fallback_config,
                            context.instructions, context.conversation,
                            EVE_TOOLS, context.run_tool,
                            usage_user_id=user_id, usage_kind="chat",
                        ):
                            if fb_event.get("type") == "done":
                                fallback_done = dict(fb_event)
                            else:
                                yield fb_event
                        if fallback_done is not None:
                            done_event = fallback_done
                            break
                    except Exception as fb_err:
                        logger.warning("[Eve Chat Stream] Fallback %s failed: %s", fallback_provider, fb_err)
                        continue
            if done_event is not None:
                pass  # fallback succeeded -- continue to persistence
            else:
                yield {
                    "type": "error",
                    "detail": f"Eve AI service error ({context.config.provider}/{context.config.model}): {error}",
                    "code": kind,
                    "status": code,
                    "retry_after": getattr(error, "retry_after", None),
                }
                return
        else:
            yield {
                "type": "error",
                "detail": f"Eve AI service error ({context.config.provider}/{context.config.model}): {error}",
                "code": kind,
                "status": code,
                "retry_after": getattr(error, "retry_after", None),
            }
            return

    if done_event is None:
        return

    assistant_reply = done_event["message"]
    done_event["session_id"] = _save_history(
        database, user_id, session_id, [*visible_history, {"role": "assistant", "content": assistant_reply}],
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
