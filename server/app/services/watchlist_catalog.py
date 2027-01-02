"""Search and discover movies and series via The Movie Database."""

import asyncio
import re
from dataclasses import dataclass
from typing import Literal

import httpx

from app.core.config import settings
from app.core.http import create_async_client
from app.schemas.watchlist import WatchlistMatch

_TMDB_API = "https://api.themoviedb.org/3"
_POSTER_BASE_URL = "https://image.tmdb.org/t/p/w500"
_POSTER_PATH = re.compile(r"/[a-zA-Z0-9_-]+\.jpg")
_RELEASE_YEAR = re.compile(r"^([0-9]{4})-")
_RESULT_LIMIT = 18
_MAX_OVERVIEW_CHARS = 180

# Canonical genre slugs mapped to (movie_genre_ids, tv_genre_ids).
_GENRE_MAP: dict[str, tuple[tuple[int, ...], tuple[int, ...]]] = {
    "action": ((28,), (10759,)),
    "adventure": ((12,), (10759,)),
    "animation": ((16,), (16,)),
    "comedy": ((35,), (35,)),
    "crime": ((80,), (80,)),
    "documentary": ((99,), (99,)),
    "drama": ((18,), (18,)),
    "family": ((10751,), (10751,)),
    "fantasy": ((14,), (10765,)),
    "history": ((36,), ()),
    "horror": ((27,), ()),
    "music": ((10402,), ()),
    "mystery": ((9648,), (9648,)),
    "romance": ((10749,), ()),
    "sci-fi": ((878,), (10765,)),
    "thriller": ((53,), ()),
    "war": ((10752,), (10768,)),
    "western": ((37,), (37,)),
}


class CatalogError(Exception):
    """The catalog could not answer a search."""


@dataclass
class _ParsedMatch:
    match: WatchlistMatch
    popularity: float
    release_date: str


def _trim_overview(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    cleaned = " ".join(value.split())
    if not cleaned:
        return None
    if len(cleaned) <= _MAX_OVERVIEW_CHARS:
        return cleaned
    return cleaned[: _MAX_OVERVIEW_CHARS - 1].rsplit(" ", 1)[0] + "…"


def _genre_ids_for(genre: str | None, media_type: str) -> tuple[int, ...] | None:
    if not genre:
        return None
    entry = _GENRE_MAP.get(genre.strip().lower())
    if entry is None:
        return None
    return entry[0] if media_type == "movie" else entry[1]


def _parse_match(
    result: dict,
    *,
    fallback_media_type: str | None = None,
    genre: str | None = None,
    year_from: int | None = None,
    year_to: int | None = None,
    min_rating: float | None = None,
) -> _ParsedMatch | None:
    media_type = result.get("media_type") or fallback_media_type
    if media_type not in ("movie", "tv") or result.get("adult"):
        return None
    movie = media_type == "movie"
    title = result.get("title" if movie else "name")
    item_id = result.get("id")
    if not isinstance(title, str) or not title.strip() or len(title.strip()) > 200 or type(item_id) is not int:
        return None

    if genre:
        required_ids = _genre_ids_for(genre, media_type)
        raw_genres = result.get("genre_ids")
        if not required_ids or not isinstance(raw_genres, list):
            return None
        if not any(gid in raw_genres for gid in required_ids):
            return None

    released = result.get("release_date" if movie else "first_air_date")
    year_match = _RELEASE_YEAR.match(released) if isinstance(released, str) else None
    year_str = year_match[1] if year_match else None
    if year_from is not None or year_to is not None:
        if not year_str:
            return None
        year_num = int(year_str)
        if year_from is not None and year_num < year_from:
            return None
        if year_to is not None and year_num > year_to:
            return None

    vote_avg = result.get("vote_average")
    vote_count = result.get("vote_count")
    rating = (
        round(float(vote_avg), 1)
        if isinstance(vote_avg, (int, float)) and vote_avg > 0 and isinstance(vote_count, int) and vote_count >= 1
        else None
    )
    if min_rating is not None and (rating is None or rating < min_rating):
        return None

    poster = result.get("poster_path")
    poster_url = _POSTER_BASE_URL + poster if isinstance(poster, str) and _POSTER_PATH.fullmatch(poster) else None
    popularity = float(result.get("popularity") or 0.0) if isinstance(result.get("popularity"), (int, float)) else 0.0

    return _ParsedMatch(
        match=WatchlistMatch(
            id=f"{media_type}:{item_id}",
            title=title.strip(),
            kind="movie" if movie else "series",
            poster_url=poster_url,
            year=year_str,
            rating=rating,
            overview=_trim_overview(result.get("overview")),
        ),
        popularity=popularity,
        release_date=released if isinstance(released, str) else "",
    )


def _sort_matches(items: list[_ParsedMatch], sort: str) -> list[WatchlistMatch]:
    if sort == "popularity":
        ordered = sorted(items, key=lambda x: x.popularity, reverse=True)
    elif sort == "rating":
        ordered = sorted(items, key=lambda x: (x.match.rating or 0.0, x.popularity), reverse=True)
    elif sort == "newest":
        ordered = sorted(items, key=lambda x: (x.release_date, x.popularity), reverse=True)
    else:
        ordered = items
    return [entry.match for entry in ordered[:_RESULT_LIMIT]]


async def _fetch_results(client: httpx.AsyncClient, path: str, params: dict) -> list[dict]:
    response = await client.get(f"{_TMDB_API}{path}", params=params)
    response.raise_for_status()
    payload = response.json()
    results = payload.get("results") if isinstance(payload, dict) else None
    if not isinstance(results, list):
        raise CatalogError("Title search returned an unexpected response. Try again.")
    return [r for r in results if isinstance(r, dict)]


def _discover_params(
    media_type: str,
    *,
    genre: str | None,
    year_from: int | None,
    year_to: int | None,
    min_rating: float | None,
    sort: str,
    page: int = 1,
) -> dict | None:
    params: dict[str, str] = {"include_adult": "false", "page": str(page)}
    if genre:
        genre_ids = _genre_ids_for(genre, media_type)
        if not genre_ids:
            return None
        params["with_genres"] = ",".join(str(gid) for gid in genre_ids)

    date_key = "primary_release_date" if media_type == "movie" else "first_air_date"
    if year_from is not None:
        params[f"{date_key}.gte"] = f"{year_from}-01-01"
    if year_to is not None:
        params[f"{date_key}.lte"] = f"{year_to}-12-31"
    if min_rating is not None:
        params["vote_average.gte"] = str(min_rating)
        params["vote_count.gte"] = "25"
    elif sort == "rating":
        params["vote_count.gte"] = "100"

    if sort == "rating":
        params["sort_by"] = "vote_average.desc"
    elif sort == "newest":
        params["sort_by"] = f"{date_key}.desc"
    else:
        params["sort_by"] = "popularity.desc"
    return params


async def search_catalog(
    query: str | None = None,
    *,
    kind: Literal["all", "movie", "series"] = "all",
    genre: str | None = None,
    year_from: int | None = None,
    year_to: int | None = None,
    min_rating: float | None = None,
    sort: Literal["relevance", "popularity", "rating", "newest"] = "relevance",
    page: int = 1,
) -> list[WatchlistMatch]:
    cleaned_query = query.strip() if isinstance(query, str) else ""
    cleaned_genre = genre.strip().lower() if isinstance(genre, str) and genre.strip() else None
    if cleaned_genre and cleaned_genre not in _GENRE_MAP:
        raise ValueError("Unsupported genre filter.")
    if year_from is not None and year_to is not None and year_from > year_to:
        raise ValueError("Start year cannot be after end year.")

    has_filters = any([cleaned_genre, year_from is not None, year_to is not None, min_rating is not None, sort != "relevance"])
    if not cleaned_query and not has_filters:
        raise ValueError("Enter a movie or series title, or select a filter.")

    token = settings.tmdb_read_access_token
    if not token:
        raise CatalogError("Title search is not configured. You can still add a title manually.")

    try:
        async with create_async_client(
            timeout=6.0,
            headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
            follow_redirects=False,
        ) as client:
            parsed: list[_ParsedMatch] = []
            seen_ids: set[str] = set()

            if cleaned_query:
                if kind == "movie":
                    path, fallback = "/search/movie", "movie"
                elif kind == "series":
                    path, fallback = "/search/tv", "tv"
                else:
                    path, fallback = "/search/multi", None
                raw_results = await _fetch_results(
                    client, path, {"query": cleaned_query, "include_adult": "false", "page": str(page)},
                )
                for result in raw_results:
                    entry = _parse_match(
                        result,
                        fallback_media_type=fallback,
                        genre=cleaned_genre,
                        year_from=year_from,
                        year_to=year_to,
                        min_rating=min_rating,
                    )
                    if entry and entry.match.id not in seen_ids:
                        seen_ids.add(entry.match.id)
                        parsed.append(entry)
                return _sort_matches(parsed, sort)

            media_types = ["movie", "tv"] if kind == "all" else ["movie" if kind == "movie" else "tv"]
            requests_to_run: list[tuple[str, dict]] = []
            for mtype in media_types:
                params = _discover_params(
                    mtype,
                    genre=cleaned_genre,
                    year_from=year_from,
                    year_to=year_to,
                    min_rating=min_rating,
                    sort=sort,
                    page=page,
                )
                if params is not None:
                    requests_to_run.append((mtype, params))

            if not requests_to_run:
                return []

            batches = await asyncio.gather(
                *(_fetch_results(client, f"/discover/{mtype}", params) for mtype, params in requests_to_run),
            )
            for (mtype, _), raw_list in zip(requests_to_run, batches):
                for result in raw_list:
                    entry = _parse_match(
                        result,
                        fallback_media_type=mtype,
                        year_from=year_from,
                        year_to=year_to,
                        min_rating=min_rating,
                    )
                    if entry and entry.match.id not in seen_ids:
                        seen_ids.add(entry.match.id)
                        parsed.append(entry)
            effective_sort = "popularity" if sort == "relevance" else sort
            return _sort_matches(parsed, effective_sort)
    except CatalogError:
        raise
    except (httpx.HTTPError, ValueError) as error:
        raise CatalogError("Title search is temporarily unavailable. Try again or add a title manually.") from error
