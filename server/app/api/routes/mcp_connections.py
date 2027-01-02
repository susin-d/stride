"""Routes for managing user-configured external MCP server connections."""

import asyncio

from fastapi import APIRouter, Depends, status

from app.core.auth import get_current_user
from app.core.cache import CACHE_TTL_MEDIUM, cache_invalidate_prefix, cached
from app.core.errors import bad_request, not_found
from app.core.threads import run_slow
from app.db import SqlClient
from app.core.dependencies import resolve_db_client
from app.schemas.mcp_connections import McpConnectionCreate, McpConnectionPublic, McpConnectionUpdate
from app.services.mcp import connections as mcp_connections

router = APIRouter(prefix="/mcp/connections")

_MCP_CONN_PREFIX = "mcp:connections"


def _invalidate_mcp_connections(user_id: str) -> None:
    cache_invalidate_prefix(f"{_MCP_CONN_PREFIX}:{user_id}")


@router.get("", response_model=dict[str, list[McpConnectionPublic]])
@cached(ttl=CACHE_TTL_MEDIUM, prefix=_MCP_CONN_PREFIX)
async def list_mcp_connections(
    database: SqlClient = Depends(resolve_db_client),
    user: dict = Depends(get_current_user),
):
    items = await asyncio.to_thread(mcp_connections.list_connections, database, user["uid"])
    return {"connections": items}


@router.post("", response_model=McpConnectionPublic, status_code=status.HTTP_201_CREATED)
async def add_mcp_connection(
    payload: McpConnectionCreate,
    database: SqlClient = Depends(resolve_db_client),
    user: dict = Depends(get_current_user),
):
    try:
        created = await run_slow(
            mcp_connections.create_connection,
            database,
            user["uid"],
            name=payload.name,
            url=payload.url,
            auth_header_name=payload.auth_header_name,
            auth_header_value=payload.auth_header_value,
        )
    except ValueError as error:
        raise bad_request(str(error)) from error
    _invalidate_mcp_connections(user["uid"])
    return created


@router.patch("/{connection_id}", response_model=McpConnectionPublic)
async def edit_mcp_connection(
    connection_id: str,
    payload: McpConnectionUpdate,
    database: SqlClient = Depends(resolve_db_client),
    user: dict = Depends(get_current_user),
):
    try:
        updated = await asyncio.to_thread(
            mcp_connections.update_connection,
            database,
            user["uid"],
            connection_id,
            payload.model_dump(exclude_unset=True),
        )
    except KeyError as error:
        raise not_found(str(error)) from error
    _invalidate_mcp_connections(user["uid"])
    return updated


@router.post("/{connection_id}/sync", response_model=McpConnectionPublic)
async def sync_mcp_connection(
    connection_id: str,
    database: SqlClient = Depends(resolve_db_client),
    user: dict = Depends(get_current_user),
):
    try:
        synced = await run_slow(mcp_connections.sync_connection, database, user["uid"], connection_id)
    except KeyError as error:
        raise not_found(str(error)) from error
    _invalidate_mcp_connections(user["uid"])
    return synced


@router.delete("/{connection_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_mcp_connection(
    connection_id: str,
    database: SqlClient = Depends(resolve_db_client),
    user: dict = Depends(get_current_user),
):
    try:
        await asyncio.to_thread(mcp_connections.delete_connection, database, user["uid"], connection_id)
    except KeyError as error:
        raise not_found(str(error)) from error
    _invalidate_mcp_connections(user["uid"])
