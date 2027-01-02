"""App bootstrap & unified approvals HTTP routes."""

from fastapi import APIRouter, Depends

from app.core.auth import get_current_user
from app.db import SqlClient
from app.core.dependencies import resolve_db_client
from app.services.bootstrap import get_bootstrap, get_pending_approvals

router = APIRouter()


@router.get("/bootstrap")
async def bootstrap_session(
    database: SqlClient = Depends(resolve_db_client),
    user: dict = Depends(get_current_user),
):
    return await get_bootstrap(database, user)


@router.get("/approvals")
async def list_all_approvals(
    database: SqlClient = Depends(resolve_db_client),
    user: dict = Depends(get_current_user),
):
    return await get_pending_approvals(database, user["uid"])
