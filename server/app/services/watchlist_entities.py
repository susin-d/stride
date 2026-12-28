"""Fetch all movies and series for a TMDB person (creator/director/cast) or TV network."""

import asyncio
import re
from typing import Literal

import httpx

from app.core.config import settings
from app.core.http import create_async_client
from app.schemas.watchlist import WatchlistEntityCatalog, WatchlistMatch
from app.services.watchlist_catalog import CatalogError
from app.services.watchlist_details import TitleNotFoundError

_TMDB_API = "https://api.themoviedb.org/3"
_POSTER_BASE_URL = "https://image.tmdb.org/t/p/w500"
_PROFILE_BASE_URL = "https://image.tmdb.org/t/p/w185"
_LOGO_BASE_URL = "https://image.tmdb.org/t/p/w185"
_IMAGE_PATH = re.compile(r"/[a-zA-Z0-9_-]+\.(?:jpg|png)")
_RELEASE_YEAR = re.compile(r"^([0-9]{4})-")
_MAX_OVERVIEW_CHARS = 180
_MAX_ITEMS = 36


def _clean_text(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    cleaned = " ".join(value.split())
    return cleaned or None


def _trim_overview(value: object) -> str | None:
    cleaned = _clean_text(value)
    if not cleaned:
        return None
    if len(cleaned) <= _MAX_OVERVIEW_CHARS:
        return cleaned
    return cleaned[: _MAX_OVERVIEW_CHARS - 1].rsplit(" ", 1)[0] + "…"


def _image_url(base_url: str, path: object) -> str | None:
    if isinstance(path, str) and _IMAGE_PATH.fullmatch(path):
        return f"{base_url}{path}"
    return None


def _parse_item(raw: dict, fallback_media_type: str | None = None) -> tuple[WatchlistMatch, float] | None:
    mtype = raw.get("media_type") or fallback_media_type
    if mtype not in ("movie", "tv") or raw.get("adult"):
        return None
    is_movie = mtype == "movie"
    title = _clean_text(raw.get("title" if is_movie else "name"))
    raw_id = raw.get("id")
    if not title or len(title) > 200 or type(raw_id) is not int:
        return None

    released = _clean_text(raw.get("release_date" if is_movie else "first_air_date"))
    year_match = _RELEASE_YEAR.match(released) if released else None
    vote_avg = raw.get("vote_average")
    vote_count = raw.get("vote_count")
    rating = (
        round(float(vote_avg), 1)
        if isinstance(vote_avg, (int, float)) and vote_avg > 0 and isinstance(vote_count, int) and vote_count >= 1
        else None
    )
    popularity = float(raw.get("popularity") or 0.0) if isinstance(raw.get("popularity"), (int, float)) else 0.0
    match = WatchlistMatch(
        id=f"{mtype}:{raw_id}",
        title=title,
        kind="movie" if is_movie else "series",
        poster_url=_image_url(_POSTER_BASE_URL, raw.get("poster_path")),
        year=year_match[1] if year_match else None,
        rating=rating,
        overview=_trim_overview(raw.get("overview")),
    )
    return match, popularity


async def _fetch_person(client: httpx.AsyncClient, person_id: int) -> WatchlistEntityCatalog:
    response = await client.get(
        f"{_TMDB_API}/person/{person_id}",
        params={"append_to_response": "combined_credits"},
    )
    if response.status_code == 404:
        raise TitleNotFoundError("Creator or person was not found in the catalog.")
    response.raise_for_status()
    payload = response.json()
    if not isinstance(payload, dict):
        raise CatalogError("Catalog returned an unexpected response.")

    credits = payload.get("combined_credits")
    crew = credits.get("crew") if isinstance(credits, dict) and isinstance(credits.get("crew"), list) else []
    cast = credits.get("cast") if isinstance(credits, dict) and isinstance(credits.get("cast"), list) else []

    by_id: dict[str, tuple[WatchlistMatch, float]] = {}
    for entry in [*crew, *cast]:
        if not isinstance(entry, dict):
            continue
        parsed = _parse_item(entry)
        if not parsed:
            continue
        match, pop = parsed
        existing = by_id.get(match.id)
        if existing is None or pop > existing[1]:
            by_id[match.id] = (match, pop)

    ordered = [m for m, _ in sorted(by_id.values(), key=lambda pair: (pair[1], pair[0].rating or 0.0), reverse=True)]
    return WatchlistEntityCatalog(
        entity_type="person",
        id=person_id,
        name=_clean_text(payload.get("name")) or "Unknown",
        subtitle=_clean_text(payload.get("known_for_department")),
        description=_clean_text(payload.get("biography")),
        image_url=_image_url(_PROFILE_BASE_URL, payload.get("profile_path")),
        items=ordered[:_MAX_ITEMS],
    )


async def _fetch_network(client: httpx.AsyncClient, network_id: int) -> WatchlistEntityCatalog:
    info_resp, page1_resp, page2_resp = await asyncio.gather(
        client.get(f"{_TMDB_API}/network/{network_id}"),
        client.get(
            f"{_TMDB_API}/discover/tv",
            params={"with_networks": str(network_id), "sort_by": "popularity.desc", "include_adult": "false", "page": 1},
        ),
        client.get(
            f"{_TMDB_API}/discover/tv",
            params={"with_networks": str(network_id), "sort_by": "popularity.desc", "include_adult": "false", "page": 2},
        ),
    )
    if info_resp.status_code == 404:
        raise TitleNotFoundError("Network was not found in the catalog.")
    info_resp.raise_for_status()
    page1_resp.raise_for_status()
    info = info_resp.json()
    if not isinstance(info, dict):
        raise CatalogError("Catalog returned an unexpected response.")

    raw_items: list[dict] = []
    for resp in (page1_resp, page2_resp):
        if resp.status_code != 200:
            continue
        data = resp.json()
        results = data.get("results") if isinstance(data, dict) else None
        if isinstance(results, list):
            raw_items.extend(r for r in results if isinstance(r, dict))

    seen: set[str] = set()
    items: list[WatchlistMatch] = []
    for raw in raw_items:
        parsed = _parse_item(raw, fallback_media_type="tv")
        if parsed and parsed[0].id not in seen:
            seen.add(parsed[0].id)
            items.append(parsed[0])
        if len(items) == _MAX_ITEMS:
            break

    country = _clean_text(info.get("origin_country"))
    hq = _clean_text(info.get("headquarters"))
    subtitle = " · ".join(part for part in (hq, country) if part) or "TV Network"
    return WatchlistEntityCatalog(
        entity_type="network",
        id=network_id,
        name=_clean_text(info.get("name")) or "Network",
        subtitle=subtitle,
        description=None,
        image_url=_image_url(_LOGO_BASE_URL, info.get("logo_path")),
        items=items,
    )


async def get_entity_catalog(
    entity_type: Literal["person", "network"],
    entity_id: int,
) -> WatchlistEntityCatalog:
    if entity_id <= 0:
        raise ValueError("Invalid catalog identifier.")
    token = settings.tmdb_read_access_token
    if not token:
        raise CatalogError("Catalog browsing is not configured yet.")

    try:
        async with create_async_client(
            timeout=6.0,
            headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
            follow_redirects=False,
        ) as client:
            if entity_type == "person":
                return await _fetch_person(client, entity_id)
            return await _fetch_network(client, entity_id)
    except TitleNotFoundError:
        raise
    except (httpx.HTTPError, ValueError) as error:
        raise CatalogError("Catalog browsing is temporarily unavailable. Try again shortly.") from error
