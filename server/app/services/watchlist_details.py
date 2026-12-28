"""Fetch full movie or series details from The Movie Database."""

import re
from typing import Literal

import httpx

from app.core.config import settings
from app.core.http import create_async_client
from app.schemas.watchlist import (
    WatchlistCastMember,
    WatchlistDetails,
    WatchlistEntity,
    WatchlistNextEpisode,
    WatchlistProvider,
    WatchlistRelatedTitle,
    WatchlistSeason,
    WatchlistWatchProviders,
)
from app.services.watchlist_catalog import CatalogError

_TMDB_API = "https://api.themoviedb.org/3"
_POSTER_BASE_URL = "https://image.tmdb.org/t/p/w500"
_BACKDROP_BASE_URL = "https://image.tmdb.org/t/p/w1280"
_PROFILE_BASE_URL = "https://image.tmdb.org/t/p/w185"
_LOGO_BASE_URL = "https://image.tmdb.org/t/p/w92"
_IMAGE_PATH = re.compile(r"/[a-zA-Z0-9_-]+\.(?:jpg|png)")
_TMDB_ID = re.compile(r"^(movie|tv):([1-9][0-9]*)$")
_RELEASE_YEAR = re.compile(r"^([0-9]{4})-")
_YOUTUBE_KEY = re.compile(r"^[a-zA-Z0-9_-]{6,32}$")
_REGION_CODE = re.compile(r"^[A-Z]{2}$")
_MAX_CAST = 8
_MAX_DIRECTORS = 3
_MAX_NETWORKS = 4
_MAX_PROVIDERS = 6
_MAX_RELATED = 8


class TitleNotFoundError(Exception):
    """No matching movie or series could be found in the catalog."""


def _normalize_title(title: str) -> str:
    return " ".join(title.lower().split())


def _normalize_region(region: str | None) -> str:
    if isinstance(region, str):
        code = region.strip().upper()
        if _REGION_CODE.fullmatch(code):
            return code
    return "US"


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


def _extract_certification(payload: dict, is_movie: bool, region: str) -> str | None:
    preferred_regions = [region] if region == "US" else [region, "US"]
    if is_movie:
        block = payload.get("release_dates")
        entries = block.get("results") if isinstance(block, dict) else None
        if not isinstance(entries, list):
            return None
        by_country = {
            e.get("iso_3166_1"): e.get("release_dates")
            for e in entries
            if isinstance(e, dict) and isinstance(e.get("iso_3166_1"), str)
        }
        for code in [*preferred_regions, *by_country.keys()]:
            dates = by_country.get(code)
            if not isinstance(dates, list):
                continue
            for item in dates:
                if isinstance(item, dict) and (cert := _clean_text(item.get("certification"))):
                    return cert
        return None

    block = payload.get("content_ratings")
    entries = block.get("results") if isinstance(block, dict) else None
    if not isinstance(entries, list):
        return None
    by_country = {
        e.get("iso_3166_1"): _clean_text(e.get("rating"))
        for e in entries
        if isinstance(e, dict) and isinstance(e.get("iso_3166_1"), str)
    }
    for code in [*preferred_regions, *by_country.keys()]:
        if rating := by_country.get(code):
            return rating
    return None


def _extract_providers_list(raw: object) -> list[WatchlistProvider]:
    if not isinstance(raw, list):
        return []
    seen: set[str] = set()
    providers: list[WatchlistProvider] = []
    for entry in raw:
        if not isinstance(entry, dict):
            continue
        name = _clean_text(entry.get("provider_name"))
        if not name or name in seen:
            continue
        seen.add(name)
        providers.append(WatchlistProvider(name=name, logo_url=_image_url(_LOGO_BASE_URL, entry.get("logo_path"))))
        if len(providers) == _MAX_PROVIDERS:
            break
    return providers


def _extract_watch_providers(payload: dict, region: str) -> WatchlistWatchProviders | None:
    block = payload.get("watch/providers")
    results = block.get("results") if isinstance(block, dict) else None
    if not isinstance(results, dict) or not results:
        return None

    candidates = [region] if region == "US" else [region, "US"]
    chosen_region = next((code for code in candidates if isinstance(results.get(code), dict)), None)
    if chosen_region is None:
        chosen_region = next((code for code, val in results.items() if isinstance(val, dict)), None)
    if chosen_region is None:
        return None

    region_data = results[chosen_region]
    stream = _extract_providers_list(region_data.get("flatrate"))
    rent = _extract_providers_list(region_data.get("rent"))
    buy = _extract_providers_list(region_data.get("buy"))
    if not (stream or rent or buy):
        return None

    raw_link = region_data.get("link")
    link = raw_link if isinstance(raw_link, str) and raw_link.startswith("https://") else None
    return WatchlistWatchProviders(region=chosen_region, link=link, stream=stream, rent=rent, buy=buy)


def _extract_seasons(payload: dict) -> list[WatchlistSeason]:
    raw_seasons = payload.get("seasons")
    if not isinstance(raw_seasons, list):
        return []
    regular: list[WatchlistSeason] = []
    specials: list[WatchlistSeason] = []
    for entry in raw_seasons:
        if not isinstance(entry, dict):
            continue
        number = entry.get("season_number")
        name = _clean_text(entry.get("name"))
        if type(number) is not int or not name:
            continue
        ep_count = entry.get("episode_count")
        air_date = _clean_text(entry.get("air_date"))
        year_match = _RELEASE_YEAR.match(air_date) if air_date else None
        vote_avg = entry.get("vote_average")
        season = WatchlistSeason(
            season_number=number,
            name=name,
            episode_count=ep_count if type(ep_count) is int and ep_count >= 0 else None,
            air_date=air_date,
            year=year_match[1] if year_match else None,
            overview=_clean_text(entry.get("overview")),
            poster_url=_image_url(_POSTER_BASE_URL, entry.get("poster_path")),
            rating=round(float(vote_avg), 1) if isinstance(vote_avg, (int, float)) and vote_avg > 0 else None,
        )
        (specials if number == 0 else regular).append(season)
    return regular + specials


def _extract_recommendations(payload: dict, fallback_media_type: str) -> list[WatchlistRelatedTitle]:
    block = payload.get("recommendations")
    results = block.get("results") if isinstance(block, dict) else None
    if not isinstance(results, list):
        return []
    related: list[WatchlistRelatedTitle] = []
    for entry in results:
        if not isinstance(entry, dict) or entry.get("adult"):
            continue
        mtype = entry.get("media_type") or fallback_media_type
        if mtype not in ("movie", "tv"):
            continue
        is_movie = mtype == "movie"
        title = _clean_text(entry.get("title" if is_movie else "name"))
        raw_id = entry.get("id")
        if not title or type(raw_id) is not int:
            continue
        released = _clean_text(entry.get("release_date" if is_movie else "first_air_date"))
        year_match = _RELEASE_YEAR.match(released) if released else None
        vote_avg = entry.get("vote_average")
        vote_count = entry.get("vote_count")
        rating = (
            round(float(vote_avg), 1)
            if isinstance(vote_avg, (int, float)) and vote_avg > 0 and type(vote_count) is int and vote_count >= 10
            else None
        )
        related.append(
            WatchlistRelatedTitle(
                id=f"{mtype}:{raw_id}",
                title=title,
                kind="movie" if is_movie else "series",
                poster_url=_image_url(_POSTER_BASE_URL, entry.get("poster_path")),
                year=year_match[1] if year_match else None,
                rating=rating,
            )
        )
        if len(related) == _MAX_RELATED:
            break
    return related


def _extract_directors(payload: dict, is_movie: bool) -> tuple[list[str], list[WatchlistEntity]]:
    names: list[str] = []
    links: list[WatchlistEntity] = []
    raw_list: list = []
    if is_movie:
        credits = payload.get("credits")
        crew = credits.get("crew") if isinstance(credits, dict) else None
        if isinstance(crew, list):
            raw_list = [m for m in crew if isinstance(m, dict) and m.get("job") == "Director"]
    else:
        creators = payload.get("created_by")
        if isinstance(creators, list):
            raw_list = [c for c in creators if isinstance(c, dict)]

    for person in raw_list:
        name = _clean_text(person.get("name"))
        if not name or name in names:
            continue
        names.append(name)
        pid = person.get("id")
        if type(pid) is int and pid > 0:
            links.append(WatchlistEntity(id=pid, name=name, image_url=_image_url(_PROFILE_BASE_URL, person.get("profile_path"))))
        if len(names) == _MAX_DIRECTORS:
            break
    return names, links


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
        pid = entry.get("id")
        members.append(
            WatchlistCastMember(
                id=pid if type(pid) is int and pid > 0 else None,
                name=name,
                character=_clean_text(entry.get("character")),
                profile_url=_image_url(_PROFILE_BASE_URL, entry.get("profile_path")),
            )
        )
        if len(members) == _MAX_CAST:
            break
    return members


def _extract_next_episode(payload: dict) -> WatchlistNextEpisode | None:
    raw = payload.get("next_episode_to_air")
    if not isinstance(raw, dict):
        return None
    air_date = _clean_text(raw.get("air_date"))
    season_num = raw.get("season_number")
    ep_num = raw.get("episode_number")
    name = _clean_text(raw.get("name"))
    if not any([air_date, name, type(season_num) is int]):
        return None
    return WatchlistNextEpisode(
        air_date=air_date,
        season_number=season_num if type(season_num) is int else None,
        episode_number=ep_num if type(ep_num) is int else None,
        name=name,
    )


def _positive_int(value: object) -> int | None:
    return value if type(value) is int and value > 0 else None


def _map_details(media_type: str, numeric_id: int, payload: dict, region: str) -> WatchlistDetails:
    is_movie = media_type == "movie"
    title = _clean_text(payload.get("title" if is_movie else "name")) or "Untitled"
    released = _clean_text(payload.get("release_date" if is_movie else "first_air_date"))
    year_match = _RELEASE_YEAR.match(released) if released else None

    vote_avg = payload.get("vote_average")
    vote_count = _positive_int(payload.get("vote_count"))
    rating = round(float(vote_avg), 1) if isinstance(vote_avg, (int, float)) and vote_avg > 0 and vote_count else None

    raw_genres = payload.get("genres")
    genres = [
        name for g in (raw_genres if isinstance(raw_genres, list) else [])
        if isinstance(g, dict) and (name := _clean_text(g.get("name")))
    ]

    ep_runtimes = payload.get("episode_run_time") if not is_movie else None
    episode_runtime_minutes = next(
        (rt for rt in (ep_runtimes if isinstance(ep_runtimes, list) else []) if type(rt) is int and rt > 0),
        None,
    )

    raw_networks = payload.get("networks") if not is_movie else None
    networks: list[str] = []
    network_links: list[WatchlistEntity] = []
    if isinstance(raw_networks, list):
        for net in raw_networks:
            if not isinstance(net, dict):
                continue
            name = _clean_text(net.get("name"))
            if not name or name in networks:
                continue
            networks.append(name)
            nid = net.get("id")
            if type(nid) is int and nid > 0:
                network_links.append(WatchlistEntity(id=nid, name=name, image_url=_image_url(_LOGO_BASE_URL, net.get("logo_path"))))
            if len(networks) == _MAX_NETWORKS:
                break

    directors, director_links = _extract_directors(payload, is_movie)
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
        certification=_extract_certification(payload, is_movie, region),
        rating=rating,
        vote_count=vote_count,
        genres=genres,
        status=_clean_text(payload.get("status")),
        original_language=lang.upper() if lang else None,
        runtime_minutes=_positive_int(payload.get("runtime")) if is_movie else None,
        budget=_positive_int(payload.get("budget")) if is_movie else None,
        revenue=_positive_int(payload.get("revenue")) if is_movie else None,
        seasons_count=_positive_int(payload.get("number_of_seasons")) if not is_movie else None,
        episodes_count=_positive_int(payload.get("number_of_episodes")) if not is_movie else None,
        episode_runtime_minutes=episode_runtime_minutes,
        networks=networks,
        network_links=network_links,
        directors=directors,
        director_links=director_links,
        cast=_extract_cast(payload),
        watch_providers=_extract_watch_providers(payload, region),
        seasons=[] if is_movie else _extract_seasons(payload),
        next_episode_to_air=None if is_movie else _extract_next_episode(payload),
        recommendations=_extract_recommendations(payload, media_type),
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
    region: str | None = None,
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

    normalized_region = _normalize_region(region)
    try:
        async with create_async_client(
            timeout=6.0,
            headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
            follow_redirects=False,
        ) as client:
            if not media_type:
                media_type, numeric_id = await _resolve_by_title(client, title.strip(), kind)  # type: ignore[arg-type]

            extra = "release_dates" if media_type == "movie" else "content_ratings"
            response = await client.get(
                f"{_TMDB_API}/{media_type}/{numeric_id}",
                params={"append_to_response": f"credits,videos,watch/providers,recommendations,{extra}"},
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

    return _map_details(media_type, numeric_id, payload, normalized_region)
