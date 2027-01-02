import asyncio

from fastapi import APIRouter, Depends
from app.db import SqlClient
from app.core.dependencies import resolve_db_client

from app.core.auth import get_current_user
from app.core.errors import not_found, service_unavailable, unprocessable
from app.core.cache import CACHE_TTL_LONG, cache_invalidate_prefix, cached
from app.core.config import settings
from app.repositories.settings import save_setting
from app.schemas.ai_models import AiModelsResponse, AiModelPreferenceUpdate, ProviderModelsRequest
from app.services.ai_models import (
    AI_MODELS_SETTINGS_DOC,
    AI_PROVIDERS,
    DEFAULT_PROVIDER,
    AiKeyEncryptionError,
    effective_api_key,
    encrypted_key_fields,
    extract_user_keys,
    fetch_provider_models,
    has_server_key,
    invalidate_ai_config_cache,
    load_ai_preference,
    provider_catalog,
    validate_preference,
)

router = APIRouter(prefix="/settings/ai-models")

_AI_MODELS_PREFIX = "settings:ai-models"


def _invalidate_ai_models(user_id: str) -> None:
    cache_invalidate_prefix(f"{_AI_MODELS_PREFIX}:{user_id}")


def _extract_user_keys(preference: dict | None) -> dict[str, str]:
    # Canonical implementation lives in services/ai_models/config (ADR 0046).
    try:
        return extract_user_keys(preference)
    except AiKeyEncryptionError as error:
        raise service_unavailable(str(error)) from error


def _encrypted_key_fields(preference: dict | None, new_keys: dict[str, str]) -> dict:
    try:
        return encrypted_key_fields(preference, new_keys)
    except AiKeyEncryptionError as error:
        raise service_unavailable(str(error)) from error


def _preference_payload(preference: dict | None, user_keys: dict[str, str]) -> dict | None:
    if not preference:
        return None
    provider = preference.get("provider") or "default"
    model = preference.get("model") or "default"
    return {
        "provider": provider,
        "model": model,
        "has_api_key": bool(user_keys.get(provider)),
    }


@router.get("", response_model=AiModelsResponse)
@cached(ttl=CACHE_TTL_LONG, prefix=_AI_MODELS_PREFIX)
async def get_ai_models(
    database: SqlClient = Depends(resolve_db_client),
    user: dict = Depends(get_current_user),
):
    preference = await asyncio.to_thread(load_ai_preference, database, user["uid"])
    user_keys = _extract_user_keys(preference)
    default_model = AI_PROVIDERS.get(DEFAULT_PROVIDER, {}).get("default_model", settings.openai_model)
    return {
        "providers": await provider_catalog(user_keys),
        "preference": _preference_payload(preference, user_keys),
        "default_provider": DEFAULT_PROVIDER,
        "default_model": default_model,
    }


async def _provider_models_payload(provider: str, api_key: str | None) -> dict:
    """List a provider's live models, or its static ones when there is no key or no answer."""
    if provider not in AI_PROVIDERS:
        raise not_found("Unknown provider")
    static = AI_PROVIDERS[provider]["models"]
    if not api_key:
        return {"provider": provider, "models": static}
    models = await fetch_provider_models(provider, api_key)
    if not models:
        return {"provider": provider, "models": static, "fallback": True}
    return {"provider": provider, "models": models}


@router.get("/models/{provider}")
async def list_provider_models(
    provider: str,
    database: SqlClient = Depends(resolve_db_client),
    user: dict = Depends(get_current_user),
):
    preference = await asyncio.to_thread(load_ai_preference, database, user["uid"])
    user_keys = _extract_user_keys(preference)
    return await _provider_models_payload(provider, effective_api_key(provider, user_keys))


@router.post("/models/{provider}")
async def list_provider_models_for_key(
    provider: str,
    payload: ProviderModelsRequest,
    _user: dict = Depends(get_current_user),
):
    """List models for a key that is not saved yet. It comes in the body because proxies log URLs."""
    return await _provider_models_payload(provider, payload.api_key.get_secret_value())


@router.put("", response_model=AiModelsResponse)
async def save_ai_models(
    payload: AiModelPreferenceUpdate,
    database: SqlClient = Depends(resolve_db_client),
    user: dict = Depends(get_current_user),
):
    if not validate_preference(payload.provider, payload.model):
        raise unprocessable("Unknown AI provider or model.")

    current_pref = await asyncio.to_thread(load_ai_preference, database, user["uid"])
    user_keys = _extract_user_keys(current_pref)
    is_default = payload.provider == "default"
    provider_descriptor = AI_PROVIDERS.get(payload.provider, {})
    provider_label = "Default" if is_default else provider_descriptor.get("label", payload.provider)
    has_env = is_default or has_server_key(payload.provider)

    api_key_to_save = payload.api_key.strip() if payload.api_key else None

    # Ollama is local — key optional (server URL is configured via OLLAMA_URL env)
    key_optional = payload.provider == "ollama"

    # If provider is not default/env-configured, require user API key
    if not key_optional and not has_env and not api_key_to_save and not user_keys.get(payload.provider):
        raise unprocessable(f"API key is required for {provider_label}.")

    new_keys = {payload.provider: api_key_to_save} if api_key_to_save and not is_default else {}
    user_keys.update(new_keys)

    update_payload = {
        "provider": payload.provider,
        "model": payload.model,
        **_encrypted_key_fields(current_pref, new_keys),
    }

    await asyncio.to_thread(save_setting, database, user["uid"], AI_MODELS_SETTINGS_DOC, update_payload)
    # Invalidate cached AI config so next chat uses new provider/model
    invalidate_ai_config_cache(user["uid"])
    _invalidate_ai_models(user["uid"])

    default_model = AI_PROVIDERS.get(DEFAULT_PROVIDER, {}).get("default_model", settings.openai_model)
    return {
        "providers": await provider_catalog(user_keys),
        "preference": {
            "provider": payload.provider,
            "model": payload.model,
            "has_api_key": bool(user_keys.get(payload.provider)),
        },
        "default_provider": DEFAULT_PROVIDER,
        "default_model": default_model,
    }
