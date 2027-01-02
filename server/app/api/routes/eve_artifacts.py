import asyncio
from typing import Annotated, Any

from fastapi import APIRouter, Query, Response, status

from app.core.cache import CACHE_TTL_MEDIUM, CACHE_TTL_SHORT, cached
from app.core.dependencies import CurrentUserId, DbClient
from app.core.errors import bad_request, conflict, not_found
from app.core.pagination import PageResponse, resolve_limit
from app.schemas.eve_artifact import ArtifactResponse, ArtifactRestore, ArtifactSummary, ArtifactUpdate
from app.services.artifacts import store
from app.services.artifacts.export import export_artifact
from app.services.artifacts.slide_design import presentation_design
from app.services.sandboxed_page import with_page_storage

router = APIRouter(prefix="/eve/artifacts")


async def _run(work, *args, **options):
    try:
        return await asyncio.to_thread(work, *args, **options)
    except store.ArtifactNotFoundError as error:
        raise not_found(str(error)) from error
    except store.ArtifactChangedError as error:
        raise conflict(str(error)) from error
    except store.ArtifactError as error:
        raise bad_request(str(error)) from error


def _with_preview(artifact: dict[str, Any]) -> dict[str, Any]:
    content = artifact["content"]
    if artifact["kind"] == "presentation":
        return {**artifact, "design": presentation_design(content)}
    if artifact["kind"] == "code" and content.get("language") == "html":
        return {**artifact, "preview_html": with_page_storage(content["code"])}
    return artifact


@router.get("", response_model=PageResponse[ArtifactSummary])
@cached(ttl=CACHE_TTL_SHORT, prefix="eve:artifacts")
async def list_artifacts(
    database: DbClient, user_id: CurrentUserId, cursor: str | None = None, limit: Annotated[int | None, Query(ge=1)] = None
):
    items, next_cursor, has_more = await _run(store.list_artifacts, database, user_id, cursor, resolve_limit(limit))
    return {"items": items, "next_cursor": next_cursor, "has_more": has_more}


@router.get("/{artifact_id}", response_model=ArtifactResponse)
@cached(ttl=CACHE_TTL_MEDIUM, prefix="eve:artifacts")
async def get_artifact(artifact_id: str, database: DbClient, user_id: CurrentUserId):
    return _with_preview(await _run(store.get_artifact, database, user_id, artifact_id))


@router.patch("/{artifact_id}", response_model=ArtifactResponse)
async def update_artifact(artifact_id: str, changes: ArtifactUpdate, database: DbClient, user_id: CurrentUserId):
    return _with_preview(await _run(store.update_artifact, database, user_id, artifact_id, **changes.model_dump()))


@router.post("/{artifact_id}/restore", response_model=ArtifactResponse)
async def restore_version(artifact_id: str, request: ArtifactRestore, database: DbClient, user_id: CurrentUserId):
    return _with_preview(await _run(store.restore_version, database, user_id, artifact_id, request.version))


@router.delete("/{artifact_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_artifact(artifact_id: str, database: DbClient, user_id: CurrentUserId):
    await _run(store.delete_artifact, database, user_id, artifact_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{artifact_id}/download")
async def download_artifact(
    artifact_id: str, database: DbClient, user_id: CurrentUserId, file_format: Annotated[str, Query(alias="format")]
):
    artifact = await _run(store.get_artifact, database, user_id, artifact_id)
    file = await _run(export_artifact, artifact, file_format)
    headers = {"Content-Disposition": "attachment", "X-Content-Type-Options": "nosniff"}
    return Response(file.data, media_type=file.media_type, headers=headers)
