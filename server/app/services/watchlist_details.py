"""Fetch full movie or series details from The Movie Database."""

import re
from typing import Literal

import httpx

from app.core.config import settings
from app.core.http import create_async_client
from app.schemas.watchlist import WatchlistCastMember, WatchlistDetails
from app.services.watchlist_catalog import CatalogError

_TMDB_API = "https://api.themoviedb.org/3"
_POSTER_BASE_URL = "https://image.tmdb.org/t/p/w500"
_BACKDROP_BASE_URL = "https://image.tmdb.org/t/p/w1280"
_PROFILE_BASE_URL = "https://image.tmdb.org/t/p/w185"
_IMAGE_PATH = re.compile(r"/[a-zA-Z0-9_-]+\.jpg")
_TMDB_ID = re.compile(r"^(movie|tv):([1-9][0-9]*)$")
_RELEASE_YEAR = re.compile(r"^([0-9]{4})-")
_YOUTUBE_KEY = re.compile(r"^[a-zA-Z0-9_-]{6,32}$")
_MAX_CAST = 8
_MAX_DIRECTORS = 3
_MAX_NETWORKS = 4


class TitleNotFoundError(Exception):
    """No matching movie or series could be found in the catalog."""


def _normalize_title(title: str) -> str:
    return " ".join(title.lower().split())


def _clean_text(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    cleaned = " ".join(value.split())
    return cleaned or None


def _image_url(base_url: str, path: object) -> str | None:
    if isinstance(path, str) and _IMAGE_PATH.fullmatch(path):
        return f"{base_url}{path}"
    return None


def _parse_tmdb_id(tmdb_id: str) -> tuple[str, int]:
    match = _TMDB_ID.fullmatch(tmdb_id.strip())
    if not match:
        raise ValueError("Invalid catalog identifier.")
    return match[1], int(match[2])


def _extract_trailer_url(videos: object) -> str | None:
    if not isinstance(videos, dict):
        return None
    results = videos.get("results")
    if not isinstance(results, list):
        return None

    def rank(video: dict) -> tuple[int, int]:
        vtype = video.get("type")
        official = 1 if video.get("official") else 0
        type_score = 2 if vtype == "Trailer" else 1 if vtype == "Teaser" else 0
        return (type_score, official)

    youtube = [
        v for v in results
        if isinstance(v, dict)
        and v.get("site") == "YouTube"
        and v.get("type") in ("Trailer", "Teaser")
        and isinstance(v.get("key"), str)
        and _YOUTUBE_KEY.fullmatch(v["key"])
    ]
    if not youtube:
        return None
    best = max(youtube, key=rank)
    return f"https://www.youtube.com/watch?v={best['key']}"


def _extract_directors(payload: dict, is_movie: bool) -> list[str]:
    names: list[str] = []
    if is_movie:
        credits = payload.get("credits")
        crew = credits.get("crew") if isinstance(credits, dict) else None
        if isinstance(crew, list):
            for member in crew:
                if not isinstance(member, dict) or member.get("job") != "Director":
                    continue
                name = _clean_text(member.get("name"))
                if name and name not in names:
                    names.append(name)
                if len(names) == _MAX_DIRECTORS:
                    break
    else:
        creators = payload.get("created_by")
        if isinstance(creators, list):
            for creator in creators:
                if not isinstance(creator, dict):
                    continue
                name = _clean_text(creator.get("name"))
                if name and name not in names:
                    names.append(name)
                if len(names) == _MAX_DIRECTORS:
                    break
    return names


def _extract_cast(payload: dict) -> list[WatchlistCastMember]:
    credits = payload.get("credits")
    raw_cast = credits.get("cast") if isinstance(credits, dict) else None
    if not isinstance(raw_cast, list):
        return []
    members: list[WatchlistCastMember] = []
    for entry in raw_cast:
        if not isinstance(entry, dict):
            continue
        name = _clean_text(entry.get("name"))
        if not name:
            continue
        members.append(
            WatchlistCastMember(
                name=name,
                character=_clean_text(entry.get("character")),
                profile_url=_image_url(_PROFILE_BASE_URL, entry.get("profile_path")),
            )
        )
        if len(members) == _MAX_CAST:
            break
    return members


def _map_details(media_type: str, numeric_id: int, payload: dict) -> WatchlistDetails:
    is_movie = media_type == "movie"
    title = _clean_text(payload.get("title" if is_movie else "name")) or "Untitled"
    released = _clean_text(payload.get("release_date" if is_movie else "first_air_date"))
    year_match = _RELEASE_YEAR.match(released) if released else None

    vote_avg = payload.get("vote_average")
    vote_count_raw = payload.get("vote_count")
    vote_count = vote_count_raw if type(vote_count_raw) is int and vote_count_raw > 0 else None
    rating = round(float(vote_avg), 1) if isinstance(vote_avg, (int, float)) and vote_avg > 0 and vote_count else None

    raw_genres = payload.get("genres")
    genres = [
        name for g in (raw_genres if isinstance(raw_genres, list) else [])
        if isinstance(g, dict) and (name := _clean_text(g.get("name")))
    ]

    runtime_raw = payload.get("runtime") if is_movie else None
    runtime_minutes = runtime_raw if type(runtime_raw) is int and runtime_raw > 0 else None

    seasons_raw = payload.get("number_of_seasons") if not is_movie else None
    seasons_count = seasons_raw if type(seasons_raw) is int and seasons_raw > 0 else None

    episodes_raw = payload.get("number_of_episodes") if not is_movie else None
    episodes_count = episodes_raw if type(episodes_raw) is int and episodes_raw > 0 else None

    ep_runtimes = payload.get("episode_run_time") if not is_movie else None
    episode_runtime_minutes = next(
        (rt for rt in (ep_runtimes if isinstance(ep_runtimes, list) else []) if type(rt) is int and rt > 0),
        None,
    )

    raw_networks = payload.get("networks") if not is_movie else None
    networks: list[str] = []
    if isinstance(raw_networks, list):
        for net in raw_networks:
            if isinstance(net, dict) and (name := _clean_text(net.get("name"))) and name not in networks:
                networks.append(name)
            if len(networks) == _MAX_NETWORKS:
                break

    lang = _clean_text(payload.get("original_language"))

    return WatchlistDetails(
        id=f"{media_type}:{numeric_id}",
        title=title,
        kind="movie" if is_movie else "series",
        tagline=_clean_text(payload.get("tagline")),
        overview=_clean_text(payload.get("overview")),
        poster_url=_image_url(_POSTER_BASE_URL, payload.get("poster_path")),
        backdrop_url=_image_url(_BACKDROP_BASE_URL, payload.get("backdrop_path")),
        release_date=released,
        year=year_match[1] if year_match else None,
        rating=rating,
        vote_count=vote_count,
        genres=genres,
        status=_clean_text(payload.get("status")),
        original_language=lang.upper() if lang else None,
        runtime_minutes=runtime_minutes,
        seasons_count=seasons_count,
        episodes_count=episodes_count,
        episode_runtime_minutes=episode_runtime_minutes,
        networks=networks,
        directors=_extract_directors(payload, is_movie),
        cast=_extract_cast(payload),
        trailer_url=_extract_trailer_url(payload.get("videos")),
        tmdb_url=f"https://www.themoviedb.org/{media_type}/{numeric_id}",
    )


async def _resolve_by_title(client: httpx.AsyncClient, title: str, kind: Literal["movie", "series"]) -> tuple[str, int]:
    media_type = "movie" if kind == "movie" else "tv"
    response = await client.get(
        f"{_TMDB_API}/search/{media_type}",
        params={"query": title, "include_adult": "false"},
    )
    response.raise_for_status()
    payload = response.json()
    results = payload.get("results") if isinstance(payload, dict) else None
    if not isinstance(results, list) or not results:
        raise TitleNotFoundError("No matching title found in the catalog.")

    target = _normalize_title(title)
    title_key = "title" if media_type == "movie" else "name"
    for item in results:
        if not isinstance(item, dict) or item.get("adult"):
            continue
        item_title = item.get(title_key)
        item_id = item.get("id")
        if isinstance(item_title, str) and _normalize_title(item_title) == target and type(item_id) is int:
            return media_type, item_id

    for item in results:
        if isinstance(item, dict) and not item.get("adult") and type(item.get("id")) is int:
            return media_type, item["id"]

    raise TitleNotFoundError("No matching title found in the catalog.")


async def get_title_details(
    *,
    tmdb_id: str | None = None,
    title: str | None = None,
    kind: Literal["movie", "series"] | None = None,
) -> WatchlistDetails:
    if tmdb_id:
        media_type, numeric_id = _parse_tmdb_id(tmdb_id)
    elif title and title.strip() and kind in ("movie", "series"):
        media_type, numeric_id = "", 0
    else:
        raise ValueError("Provide a catalog ID or both a title and kind.")

    token = settings.tmdb_read_access_token
    if not token:
        raise CatalogError("Title details are not configured yet.")

    try:
        async with create_async_client(
            timeout=6.0,
            headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
            follow_redirects=False,
        ) as client:
            if not media_type:
                media_type, numeric_id = await _resolve_by_title(client, title.strip(), kind)  # type: ignore[arg-type]

            response = await client.get(
                f"{_TMDB_API}/{media_type}/{numeric_id}",
                params={"append_to_response": "credits,videos"},
            )
            if response.status_code == 404:
                raise TitleNotFoundError("Title details were not found in the catalog.")
            response.raise_for_status()
            payload = response.json()
    except TitleNotFoundError:
        raise
    except (httpx.HTTPError, ValueError) as error:
        raise CatalogError("Title details are temporarily unavailable. Try again shortly.") from error

    if not isinstance(payload, dict):
        raise CatalogError("Title details returned an unexpected response.")

    return _map_details(media_type, numeric_id, payload)
