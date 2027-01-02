"""Studio publishing routes — single responsibility: publish/unpublish subdomains + public serving."""

import asyncio

from fastapi import APIRouter, Depends, Request, Response

from app.api.routes.studio._shared import require_non_serverless
from app.core.auth import get_current_user
from app.core.config import settings
from app.core.errors import bad_request, conflict, not_found
from app.core.threads import run_slow
from app.db import SqlClient
from app.core.dependencies import resolve_db_client
from app.schemas.studio import StudioMessageResponse, StudioPublishRequest, StudioPublishResponse
from app.services.studio import publish as studio_publish

router = APIRouter(prefix="/studio")


@router.get("/projects/{workspace_id}/publish", response_model=StudioPublishResponse)
async def get_publish_status(
    workspace_id: str,
    user: dict = Depends(get_current_user),
    database: SqlClient = Depends(resolve_db_client),
):
    """Return current publish status and subdomain details for a Studio project."""
    require_non_serverless()
    try:
        info = await asyncio.to_thread(
            studio_publish.get_publish_status, database, user["uid"], workspace_id
        )
    except FileNotFoundError as error:
        raise not_found(str(error)) from error
    return StudioPublishResponse(**info)


@router.post("/projects/{workspace_id}/publish", response_model=StudioPublishResponse)
async def publish_project(
    workspace_id: str,
    body: StudioPublishRequest,
    user: dict = Depends(get_current_user),
    database: SqlClient = Depends(resolve_db_client),
):
    """Build (if needed) and publish a Studio project to a public subdomain."""
    require_non_serverless()
    try:
        info = await run_slow(
            studio_publish.publish_project, database, user["uid"], workspace_id, body.slug
        )
    except FileNotFoundError as error:
        raise not_found(str(error)) from error
    except studio_publish.SlugConflictError as error:
        raise conflict(str(error)) from error
    except (studio_publish.PublishBuildError, ValueError) as error:
        raise bad_request(str(error)) from error
    return StudioPublishResponse(**info)


@router.delete("/projects/{workspace_id}/publish", response_model=StudioMessageResponse)
async def unpublish_project(
    workspace_id: str,
    user: dict = Depends(get_current_user),
    database: SqlClient = Depends(resolve_db_client),
):
    """Unpublish a Studio project and release its subdomain."""
    require_non_serverless()
    try:
        result = await asyncio.to_thread(
            studio_publish.unpublish_project, database, user["uid"], workspace_id
        )
    except FileNotFoundError as error:
        raise not_found(str(error)) from error
    return StudioMessageResponse(**result)


@router.get("/sites/{slug}/{file_path:path}", include_in_schema=False)
@router.get("/sites/{slug}", include_in_schema=False)
async def serve_published_site(
    request: Request,
    slug: str,
    file_path: str = "",
    database: SqlClient = Depends(resolve_db_client),
):
    """Serve static files for a published Studio site (no bearer auth)."""
    is_subdomain = request.headers.get("x-studio-subdomain") == "1"
    path_prefix = "" if is_subdomain else f"{settings.api_v1_prefix}/studio/sites/{slug}"
    try:
        data, media_type = await asyncio.to_thread(
            studio_publish.read_published_file,
            database,
            slug,
            file_path,
            path_prefix=path_prefix,
        )
    except FileNotFoundError as error:
        raise not_found(str(error)) from error
    except ValueError as error:
        raise bad_request(str(error)) from error
    headers = {
        "Access-Control-Allow-Origin": "*",
        "Cache-Control": "public, max-age=60",
    }
    return Response(content=data, media_type=media_type, headers=headers)
