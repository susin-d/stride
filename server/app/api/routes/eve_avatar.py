"""Eve avatar routes — preferences + models + upload (single responsibility)."""

import asyncio
import base64

from fastapi import APIRouter
from fastapi.responses import FileResponse, Response

from app.core.cache import CACHE_TTL_LONG, CACHE_TTL_SHORT, cache_invalidate_prefix, cached
from app.core.dependencies import CurrentUserId, DbClient
from app.core.errors import bad_request, not_found
from app.schemas.eve_avatar import EveAvatarModelsResponse, EveAvatarPrefsRequest, EveAvatarPrefsResponse, EveAvatarUploadRequest
from app.services import avatar_files
from app.services.eve_avatar import CATALOG, delete_upload, get_prefs, list_models, save_prefs, save_upload

router = APIRouter(prefix="/eve/avatar")

_PREF_PREFIX = "eve:avatar:preferences"
_MODELS_PREFIX = "eve:avatar:models"
_FILE_HEADERS = {"Cache-Control": "private, max-age=31536000, immutable", "X-Content-Type-Options": "nosniff"}


def _invalidate(user_id: str) -> None:
    cache_invalidate_prefix(f"{_PREF_PREFIX}:{user_id}")
    cache_invalidate_prefix(f"{_MODELS_PREFIX}:{user_id}")
    cache_invalidate_prefix(f"ui:preferences:{user_id}")


@router.get("/preferences", response_model=EveAvatarPrefsResponse)
@cached(ttl=CACHE_TTL_LONG, prefix=_PREF_PREFIX)
async def get_preferences(db: DbClient, user_id: CurrentUserId):
    prefs = await asyncio.to_thread(get_prefs, db, user_id)
    return {"preferences": prefs, "available_models": CATALOG}


@router.put("/preferences", response_model=EveAvatarPrefsResponse)
def put_preferences(payload: EveAvatarPrefsRequest, db: DbClient, user_id: CurrentUserId):
    try:
        prefs = save_prefs(db, user_id, payload.model_dump(exclude_none=False))
    except ValueError as exc:
        raise bad_request(str(exc)) from exc
    _invalidate(user_id)
    return {"preferences": prefs, "available_models": CATALOG}


@router.get("/models", response_model=EveAvatarModelsResponse)
@cached(ttl=CACHE_TTL_SHORT, prefix=_MODELS_PREFIX)
async def get_models(db: DbClient, user_id: CurrentUserId, cursor: str | None = None, limit: int = 20):
    limit = max(1, min(50, limit))
    return await asyncio.to_thread(list_models, db, user_id, limit=limit, cursor=cursor)


@router.post("/upload", response_model=EveAvatarPrefsResponse)
def post_upload(payload: EveAvatarUploadRequest, db: DbClient, user_id: CurrentUserId):
    try:
        raw = base64.b64decode(payload.content_base64, validate=True)
    except ValueError:
        raise bad_request("Invalid base64 content.") from None
    try:
        result = save_upload(db, user_id, payload.filename, raw)
    except ValueError as exc:
        raise bad_request(str(exc)) from exc
    _invalidate(user_id)
    return {"preferences": result["preferences"], "available_models": CATALOG}


@router.get("/files/{owner_id}/{filename}")
def get_file(owner_id: str, filename: str):
    """An uploaded model. The 3D loader cannot send a login token; the random id in the name grants access."""
    path = avatar_files.path_of(owner_id, filename)
    if path is None:
        raise not_found("Avatar model not found.")
    return FileResponse(
        path,
        media_type="application/octet-stream",
        headers=_FILE_HEADERS,
    )


@router.get("/files/{owner_id}/{filename}/{member:path}")
def get_model_file(owner_id: str, filename: str, member: str):
    """A file of a zipped Live2D model, which names its other files relative to itself."""
    found = avatar_files.read_member(owner_id, filename, member)
    if found is None:
        raise not_found("Avatar model not found.")
    content, media_type = found
    return Response(content, media_type=media_type, headers=_FILE_HEADERS)


@router.delete("/models/{model_id}")
def delete_model(model_id: str, db: DbClient, user_id: CurrentUserId):
    try:
        delete_upload(db, user_id, model_id)
    except ValueError as exc:
        msg = str(exc)
        if "not found" in msg.lower():
            raise not_found(msg) from exc
        raise bad_request(msg) from exc
    _invalidate(user_id)
    return {"ok": True}
