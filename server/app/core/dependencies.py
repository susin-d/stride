"""Reusable FastAPI dependency aliases — single source for auth/DB DI.

Replaces 40+ repetitions of user: dict = Depends(get_current_user) with
typed Annotated aliases, and centralizes DB client injection.
"""

import inspect
from typing import Annotated

from fastapi import Depends, Request

from app.core.auth import get_current_user, get_mcp_user
from app.db import SqlClient, get_db_client

CurrentUser = Annotated[dict, Depends(get_current_user)]


# Async dependencies run directly on the event loop instead of hopping onto the
# AnyIO worker threadpool on every HTTP request.
async def _get_current_user_id(user: CurrentUser) -> str:
    return user["uid"]


CurrentUserId = Annotated[str, Depends(_get_current_user_id)]


async def _get_mcp_user_id(user: Annotated[dict, Depends(get_mcp_user)]) -> str:
    return user["uid"]


# The user of an MCP token, which no other route accepts
McpUserId = Annotated[str, Depends(_get_mcp_user_id)]


async def resolve_db_client(request: Request) -> SqlClient:
    """Provide the shared SqlClient on the event loop without a threadpool hop.

    Honors ``app.dependency_overrides[get_db_client]`` so tests overriding the
    canonical sync factory keep working unchanged.
    """
    override = request.app.dependency_overrides.get(get_db_client)
    if override is not None:
        result = override()
        return await result if inspect.isawaitable(result) else result
    return get_db_client()


# DB client alias — direct SQL database client
DbClient = Annotated[SqlClient, Depends(resolve_db_client)]
