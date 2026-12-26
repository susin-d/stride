"""Search The Movie Database for movies and series."""

import re

import httpx

from app.core.config import settings
from app.core.http import create_async_client
from app.schemas.watchlist import WatchlistMatch

_SEARCH_URL = "https://api.themoviedb.org/3/search/multi"
_POSTER_BASE_URL = "https://image.tmdb.org/t/p/w500"
_POSTER_PATH = re.compile(r"/[a-zA-Z0-9_-]+\.jpg")
_RELEASE_YEAR = re.compile(r"^([0-9]{4})-")
_RESULT_LIMIT = 12


class CatalogError(Exception):
    """The catalog could not answer a search."""


def _map_match(result: dict) -> WatchlistMatch | None:
    media_type = result.get("media_type")
    if media_type not in ("movie", "tv") or result.get("adult"):
        return None
    movie = media_type == "movie"
    title = result.get("title" if movie else "name")
    item_id = result.get("id")
    if not isinstance(title, str) or not title.strip() or len(title.strip()) > 200 or type(item_id) is not int:
        return None
    poster = result.get("poster_path")
    poster_url = _POSTER_BASE_URL + poster if isinstance(poster, str) and _POSTER_PATH.fullmatch(poster) else None
    released = result.get("release_date" if movie else "first_air_date")
    year = _RELEASE_YEAR.match(released) if isinstance(released, str) else None
    return WatchlistMatch(
        id=f"{media_type}:{item_id}",
        title=title.strip(),
        kind="movie" if movie else "series",
        poster_url=poster_url,
        year=year[1] if year else None,
    )


async def search_catalog(query: str) -> list[WatchlistMatch]:
    token = settings.tmdb_read_access_token
    if not token:
        raise CatalogError("Title search is not configured. You can still add a title manually.")

    try:
        async with create_async_client(
            timeout=5.0,
            headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
            follow_redirects=False,
        ) as client:
            response = await client.get(_SEARCH_URL, params={"query": query, "include_adult": "false"})
            response.raise_for_status()
            payload = response.json()
    except (httpx.HTTPError, ValueError) as error:
        raise CatalogError("Title search is temporarily unavailable. Try again or add a title manually.") from error

    results = payload.get("results") if isinstance(payload, dict) else None
    if not isinstance(results, list):
        raise CatalogError("Title search returned an unexpected response. Try again.")

    matches = []
    for result in results:
        match = _map_match(result) if isinstance(result, dict) else None
        if match:
            matches.append(match)
        if len(matches) == _RESULT_LIMIT:
            break
    return matches
