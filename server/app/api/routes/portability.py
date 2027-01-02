"""Workspace data export and import routes."""

from __future__ import annotations

import asyncio
from typing import Any

from fastapi import APIRouter, Query, Response
from pydantic import BaseModel, Field

from app.core.dependencies import CurrentUserId, DbClient
from app.core.errors import bad_request
from app.services import data_portability

router = APIRouter()


class CsvImportRequest(BaseModel):
    csv_text: str = Field(..., min_length=1, max_length=2_000_000)


@router.get("/export")
async def export_workspace(database: DbClient, user_id: CurrentUserId):
    return await asyncio.to_thread(data_portability.export_workspace_bundle, database, user_id)


@router.get("/export/csv")
async def export_csv(
    database: DbClient,
    user_id: CurrentUserId,
    resource: str = Query(default="todos"),
):
    try:
        csv_body = await asyncio.to_thread(
            data_portability.export_resource_csv, database, user_id, resource
        )
    except ValueError as err:
        raise bad_request(str(err)) from err
    return Response(
        content=csv_body,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="stride-{resource}.csv"'},
    )


@router.post("/import")
async def import_workspace(bundle: dict[str, Any], database: DbClient, user_id: CurrentUserId):
    imported = await asyncio.to_thread(
        data_portability.import_workspace_bundle, database, user_id, bundle
    )
    return {"imported": imported, "total": sum(imported.values())}


@router.post("/import/csv")
async def import_csv(payload: CsvImportRequest, database: DbClient, user_id: CurrentUserId):
    count = await asyncio.to_thread(data_portability.import_csv_todos, database, user_id, payload.csv_text)
    return {"imported": {"todos": count}, "total": count}
