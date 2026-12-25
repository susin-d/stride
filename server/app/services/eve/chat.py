"""Eve chat orchestrator — single responsibility: LLM tool loop and session management."""

import logging
from typing import Any

from app.db import SqlClient

from app.repositories import eve_sessions
from app.services.ai_models import AIServiceError, any_provider_available, run_tool_loop
from app.services.ai_models.contracts import AiConfig, ProviderClient
from app.services.eve.auto_memory import extract_and_save_memories
from app.services.eve.chat_context import ChatContext, resolve_chat_context
from app.services.eve.chat_history import keep_saved_details, reply_message, visible_history
from app.services.eve.failover import other_models
from app.services.eve.tools import REPEATABLE_TOOL_NAMES

logger = logging.getLogger(__name__)

UNEXPECTED_ERROR = "Eve ran into an unexpected problem. Please try again."


class EveChatError(Exception):
    """Domain error raised by ``chat_with_eve`` for translation at the route boundary."""

    def __init__(self, detail: str, status_code: int = 502, headers: dict[str, str] | None = None):
        super().__init__(detail)
        self.status_code = status_code
        self.headers = headers


def _service_error(prefix: str, error: AIServiceError) -> EveChatError:
    headers = {"Retry-After": str(error.retry_after)} if error.retry_after else None
    return EveChatError(f"{prefix}: {error}", status_code=error.status_code, headers=headers)


def _run(context: ChatContext, client: ProviderClient, config: AiConfig) -> tuple[str, list[str], list[dict]]:
    return run_tool_loop(
        client,
        config,
        context.instructions,
        context.conversation,
        context.tools,
        context.run_tool,
        usage_user_id=context.user_id,
        usage_kind="chat",
        parallel_tool_names=REPEATABLE_TOOL_NAMES,
    )


def _answer(context: ChatContext) -> tuple[str, list[str], list[dict[str, Any]]]:
    """Eve's answer from the chosen model, or from another one when that has a temporary problem."""
    config = context.config
    try:
        return _run(context, context.client, config)
    except AIServiceError as error:
        logger.error("[Eve Chat] %s/%s failed for user %s: %s", config.provider, config.model, context.user_id, error)
        for client, other in other_models(context, error):
            try:
                return _run(context, client, other)
            except Exception as next_error:  # noqa: BLE001 - the first error is the one to report
                logger.warning("[Eve Chat] %s/%s failed too: %s", other.provider, other.model, next_error)
        raise _service_error(f"Eve AI service error ({config.provider}/{config.model})", error) from error
    except Exception as error:
        logger.exception("[Eve Chat] Unexpected error with %s/%s for user %s", config.provider, config.model, context.user_id)
        raise EveChatError(UNEXPECTED_ERROR) from error


def chat_with_eve(
    database: SqlClient,
    user: dict,
    messages: list[dict[str, str]],
    session_id: str | None = None,
    provider: str | None = None,
    model: str | None = None,
    read_only: bool = False,
    page_context: dict[str, Any] | None = None,
) -> tuple[str, list[str], list[dict[str, Any]]]:
    """``read_only`` is for text somebody else wrote: Eve can look things up but not act or remember."""
    user_id = user.get("uid")
    if not any_provider_available():
        logger.error(f"[Eve Chat] Chat request rejected: No AI provider configured on server or in user settings for user {user_id}")
        raise EveChatError(
            "Eve is not configured. Add an AI provider API key (OPENAI_API_KEY, ANTHROPIC_API_KEY, or GEMINI_API_KEY) on the server, or configure a provider key in Settings > AI Models.",
            status_code=503,
        )

    saved_messages: list[dict[str, Any]] = []
    if session_id:
        try:
            saved_messages = eve_sessions.get_session(database, user_id, session_id)["messages"] or []
        except ValueError as error:
            logger.warning(f"[Eve Chat] Session '{session_id}' not found for user {user_id}: {error}")
            raise EveChatError(str(error), status_code=404) from error

    try:
        context = resolve_chat_context(
            database, user_id, messages, provider, model, read_only=read_only, page_context=page_context,
        )
    except AIServiceError as error:
        logger.error(f"[Eve Chat] AI config error for user {user_id}: {error}", exc_info=True)
        raise _service_error("Eve AI service error", error) from error
    except Exception as error:
        logger.error(f"[Eve Chat] Unexpected config error for user {user_id}: {type(error).__name__}: {error}", exc_info=True)
        raise EveChatError(UNEXPECTED_ERROR) from error

    message, changed_resources, actions = _answer(context)

    if session_id:
        eve_sessions.save_messages(
            database,
            user["uid"],
            session_id,
            [*keep_saved_details(visible_history(messages), saved_messages), reply_message(message, [])],
        )

    # Auto-remember: capture durable facts from this exchange when enabled.
    # Covers every AI surface funneling through chat_with_eve (chat, WhatsApp
    # auto-replies, scheduled prompts, voice calls). Never raises.
    if not read_only:
        extract_and_save_memories(database, user, messages, message)
    return message, changed_resources, actions
