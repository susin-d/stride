"""Authenticated, user-scoped watchlist endpoints."""

import asyncio
from typing import Annotated, Literal

from fastapi import APIRouter, Query, Response, status

from app.core.dependencies import CurrentUserId, DbClient
from app.core.errors import bad_request, not_found, service_unavailable
from app.core.pagination import MAX_PAGE_SIZE, PageResponse
from app.core.sync import broadcast_data_change
from app.repositories.watchlist import WatchlistRepository
from app.schemas.watchlist import (
    WatchlistDetails,
    WatchlistEntityCatalog,
    WatchlistEntry,
    WatchlistItemResponse,
    WatchlistMatch,
    WatchlistRecommendation,
)
from app.services.watchlist_catalog import CatalogError, search_catalog
from app.services.watchlist_details import TitleNotFoundError, get_title_details
from app.services.watchlist_entities import get_entity_catalog
from app.services.watchlist_recommendations import get_recommendations

router = APIRouter(prefix="/watchlist")


@router.get("", response_model=PageResponse[WatchlistItemResponse])
def list_watchlist(
    database: DbClient,
    user_id: CurrentUserId,
    cursor: str | None = None,
    limit: Annotated[int, Query(ge=1, le=MAX_PAGE_SIZE)] = MAX_PAGE_SIZE,
):
    items, next_cursor, has_more = WatchlistRepository(database, user_id).page(cursor, limit)
    return {"items": items, "next_cursor": next_cursor, "has_more": has_more}


@router.get("/search", response_model=list[WatchlistMatch])
async def search_watchlist_catalog(
    _user_id: CurrentUserId,
    q: Annotated[str | None, Query(max_length=200)] = None,
    kind: Literal["all", "movie", "series"] = "all",
    genre: Annotated[str | None, Query(max_length=40)] = None,
    year_from: Annotated[int | None, Query(ge=1900, le=2100)] = None,
    year_to: Annotated[int | None, Query(ge=1900, le=2100)] = None,
    min_rating: Annotated[float | None, Query(ge=0.0, le=10.0)] = None,
    sort: Literal["relevance", "popularity", "rating", "newest"] = "relevance",
    page: Annotated[int, Query(ge=1, le=50)] = 1,
):
    try:
        return await search_catalog(
            q,
            kind=kind,
            genre=genre,
            year_from=year_from,
            year_to=year_to,
            min_rating=min_rating,
            sort=sort,
            page=page,
        )
    except ValueError as error:
        raise bad_request(str(error)) from error
    except CatalogError as error:
        raise service_unavailable(str(error)) from error


@router.get("/recommendations", response_model=list[WatchlistRecommendation])
async def list_watchlist_recommendations(
    database: DbClient,
    user_id: CurrentUserId,
    kind: Literal["all", "movie", "series"] = "all",
    limit: Annotated[int, Query(ge=1, le=24)] = 18,
    page: Annotated[int, Query(ge=1, le=50)] = 1,
    seed: Annotated[int | None, Query(ge=1, le=100000)] = None,
):
    items, _, _ = await asyncio.to_thread(WatchlistRepository(database, user_id).page, None, MAX_PAGE_SIZE)
    try:
        return await get_recommendations(items, kind=kind, limit=limit, page=page, seed=seed)
    except CatalogError as error:
        raise service_unavailable(str(error)) from error


@router.get("/details", response_model=WatchlistDetails)
async def get_watchlist_title_details(
    _user_id: CurrentUserId,
    tmdb_id: Annotated[str | None, Query(max_length=40)] = None,
    title: Annotated[str | None, Query(max_length=200)] = None,
    kind: Literal["movie", "series"] | None = None,
    region: Annotated[str | None, Query(max_length=5)] = None,
):
    try:
        return await get_title_details(tmdb_id=tmdb_id, title=title, kind=kind, region=region)
    except ValueError as error:
        raise bad_request(str(error)) from error
    except TitleNotFoundError as error:
        raise not_found(str(error)) from error
    except CatalogError as error:
        raise service_unavailable(str(error)) from error


@router.get("/entity/{entity_type}/{entity_id}", response_model=WatchlistEntityCatalog)
async def get_watchlist_entity_catalog(
    _user_id: CurrentUserId,
    entity_type: Literal["person", "network"],
    entity_id: int,
):
    try:
        return await get_entity_catalog(entity_type, entity_id)
    except ValueError as error:
        raise bad_request(str(error)) from error
    except TitleNotFoundError as error:
        raise not_found(str(error)) from error
    except CatalogError as error:
        raise service_unavailable(str(error)) from error


@router.post("", response_model=WatchlistItemResponse, status_code=status.HTTP_201_CREATED)
async def create_watchlist_item(entry: WatchlistEntry, database: DbClient, user_id: CurrentUserId):
    item = await asyncio.to_thread(WatchlistRepository(database, user_id).create, entry.model_dump())
    await broadcast_data_change(user_id, "watchlist", "create", item["id"])
    return item


@router.put("/{item_id}", response_model=WatchlistItemResponse)
async def update_watchlist_item(item_id: str, entry: WatchlistEntry, database: DbClient, user_id: CurrentUserId):
    item = await asyncio.to_thread(WatchlistRepository(database, user_id).update, item_id, entry.model_dump())
    if item is None:
        raise not_found("Watchlist title not found.")
    await broadcast_data_change(user_id, "watchlist", "update", item_id)
    return item


@router.delete("/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_watchlist_item(item_id: str, database: DbClient, user_id: CurrentUserId):
    if not await asyncio.to_thread(WatchlistRepository(database, user_id).soft_delete, item_id):
        raise not_found("Watchlist title not found.")
    await broadcast_data_change(user_id, "watchlist", "delete", item_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
