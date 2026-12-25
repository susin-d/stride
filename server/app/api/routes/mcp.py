"""MCP endpoint for AI clients, and the tokens they sign in with."""

import asyncio
import json

from fastapi import APIRouter, Request, Response, status
from fastapi.responses import JSONResponse

from app.core.auth import create_mcp_token
from app.core.cors import is_trusted_origin
from app.core.dependencies import CurrentUser, DbClient, McpUserId
from app.core.errors import forbidden
from app.schemas.mcp import McpTokenCreate, McpTokenResponse
from app.services import mcp

router = APIRouter(prefix="/mcp")


@router.post("/tokens", response_model=McpTokenResponse, status_code=status.HTTP_201_CREATED)
async def create_token(payload: McpTokenCreate, request: Request, user: CurrentUser):
    token, expires_at = await asyncio.to_thread(
        create_mcp_token, user["uid"], payload.name, request.client.host if request.client else None
    )
    return {"token": token, "expires_at": expires_at}


@router.post("", include_in_schema=False)
async def handle_mcp_message(request: Request, database: DbClient, user_id: McpUserId):
    origin = request.headers.get("origin")
    if origin and not is_trusted_origin(origin):
        raise forbidden("This origin may not use the MCP server.")
    try:
        message = json.loads(await request.body())
    except ValueError:
        error = mcp.RpcError(mcp.PARSE_ERROR, "The body is not valid JSON.")
        return JSONResponse(mcp.error_body(error), status_code=error.status)

    reply = await asyncio.to_thread(mcp.handle_message, database, user_id, message, request.headers)
    if reply.outcome:
        await mcp.announce_change(user_id, reply.outcome)
    if reply.body is None:
        return Response(status_code=reply.status)
    return JSONResponse(reply.body, status_code=reply.status)
