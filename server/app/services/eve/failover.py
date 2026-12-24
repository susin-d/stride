"""Other models to try when the chosen one has a server problem or is out of quota."""

import logging
from collections.abc import Iterator

from app.services.ai_models import PROVIDER_CLIENTS, has_server_key
from app.services.ai_models.config import build_ai_config
from app.services.ai_models.contracts import AiConfig, ProviderClient
from app.services.eve.chat_context import ChatContext

logger = logging.getLogger(__name__)

_PROVIDER_ORDER = ("openrouter", "openai", "anthropic", "gemini", "groq", "ollama", "opencode")
_FREE_OPENROUTER_MODEL = "openrouter/free"
_TEMPORARY_KINDS = ("server", "quota")


def _candidates(failed: AiConfig, kind: str) -> Iterator[tuple[str, str | None]]:
    """Providers and models; ``None`` is the provider's default model."""
    if kind == "quota":
        yield failed.provider, None
        if failed.provider == "openrouter":
            yield "openrouter", _FREE_OPENROUTER_MODEL
    for provider in _PROVIDER_ORDER:
        if provider != failed.provider:
            yield provider, None


def other_models(context: ChatContext, error: Exception) -> Iterator[tuple[ProviderClient, AiConfig]]:
    """Clients to repeat the request with, best first. Take the next one only if the last one failed.

    None when the request itself is at fault, or when Eve already changed something: another model
    starts from the beginning, so it would do that a second time.
    """
    kind = getattr(error, "kind", None)
    if kind not in _TEMPORARY_KINDS or context.changed_something:
        return
    tried = {(context.config.provider, context.config.model)}
    for provider, model in _candidates(context.config, kind):
        if context.changed_something:
            return
        if not has_server_key(provider):
            continue
        try:
            config = build_ai_config(provider, model)
            client = PROVIDER_CLIENTS[config.provider](config.client_options)
        except Exception as setup_error:  # noqa: BLE001 - one broken provider must not stop the others
            logger.warning("[Eve] Cannot use %s instead: %s", provider, setup_error)
            continue
        if (config.provider, config.model) in tried:
            continue
        tried.add((config.provider, config.model))
        logger.warning(
            "[Eve] Trying %s/%s because %s/%s failed (%s): %s",
            config.provider, config.model, context.config.provider, context.config.model, kind, error,
        )
        yield client, config
