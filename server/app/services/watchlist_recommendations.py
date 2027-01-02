"""Personalized TMDB recommendation engine based on a user's watchlist."""

import asyncio
import math
import random
import re
from dataclasses import dataclass, field
from typing import Literal

import httpx

from app.core.cache import cache_get, cache_set
from app.core.config import settings
from app.core.http import create_async_client
from app.schemas.watchlist import WatchlistRecommendation
from app.services.watchlist_catalog import CatalogError

_TMDB_API = "https://api.themoviedb.org/3"
_POSTER_BASE_URL = "https://image.tmdb.org/t/p/w500"
_POSTER_PATH = re.compile(r"/[a-zA-Z0-9_-]+\.jpg")
_RELEASE_YEAR = re.compile(r"^([0-9]{4})-")
_MAX_SEEDS = 5
_MIN_VOTES_FOR_RATING = 10
_MAX_OVERVIEW_CHARS = 180


@dataclass
class _Candidate:
    item_id: str
    title: str
    kind: Literal["movie", "series"]
    poster_url: str | None
    year: str | None
    rating: float | None
    overview: str | None
    base_score: float
    reasons: list[tuple[str, bool]] = field(default_factory=list)


def _media_type(kind: str) -> str:
    return "movie" if kind == "movie" else "tv"


def _normalize_title(title: str) -> str:
    return " ".join(title.lower().split())


def _trim_overview(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    cleaned = " ".join(value.split())
    if not cleaned:
        return None
    if len(cleaned) <= _MAX_OVERVIEW_CHARS:
        return cleaned
    return cleaned[: _MAX_OVERVIEW_CHARS - 1].rsplit(" ", 1)[0] + "…"


def _parse_candidate(raw: dict, fallback_media_type: str | None = None) -> _Candidate | None:
    media_type = raw.get("media_type") or fallback_media_type
    if media_type not in ("movie", "tv") or raw.get("adult"):
        return None
    is_movie = media_type == "movie"
    title = raw.get("title" if is_movie else "name")
    raw_id = raw.get("id")
    if not isinstance(title, str) or not title.strip() or len(title.strip()) > 200 or type(raw_id) is not int:
        return None

    poster = raw.get("poster_path")
    poster_url = _POSTER_BASE_URL + poster if isinstance(poster, str) and _POSTER_PATH.fullmatch(poster) else None
    released = raw.get("release_date" if is_movie else "first_air_date")
    year_match = _RELEASE_YEAR.match(released) if isinstance(released, str) else None

    vote_avg = raw.get("vote_average")
    vote_count = raw.get("vote_count")
    popularity = raw.get("popularity")
    rating = None
    if isinstance(vote_avg, (int, float)) and isinstance(vote_count, int) and vote_count >= _MIN_VOTES_FOR_RATING and vote_avg > 0:
        rating = round(float(vote_avg), 1)

    quality = (float(vote_avg) if isinstance(vote_avg, (int, float)) else 5.0)
    confidence = math.log10(max(int(vote_count) if isinstance(vote_count, int) else 0, 1) + 1)
    pop_boost = min(math.log10(max(float(popularity) if isinstance(popularity, (int, float)) else 1.0, 1.0) + 1), 3.0)
    base_score = quality * 0.6 + confidence * 1.4 + pop_boost * 0.5

    return _Candidate(
        item_id=f"{media_type}:{raw_id}",
        title=title.strip(),
        kind="movie" if is_movie else "series",
        poster_url=poster_url,
        year=year_match[1] if year_match else None,
        rating=rating,
        overview=_trim_overview(raw.get("overview")),
        base_score=base_score,
    )


def _select_seeds(items: list[dict], kind: Literal["all", "movie", "series"]) -> list[dict]:
    """Pick up to _MAX_SEEDS diverse titles, preferring watched items and matching kind."""
    watched_same, unwatched_same, watched_other, unwatched_other = [], [], [], []
    seen: set[tuple[str, str]] = set()
    for item in items:
        title = item.get("title")
        item_kind = item.get("kind")
        if not isinstance(title, str) or not title.strip() or item_kind not in ("movie", "series"):
            continue
        key = (_normalize_title(title), item_kind)
        if key in seen:
            continue
        seen.add(key)
        same_kind = kind == "all" or item_kind == kind
        watched = bool(item.get("watched"))
        if same_kind and watched:
            watched_same.append(item)
        elif same_kind:
            unwatched_same.append(item)
        elif watched:
            watched_other.append(item)
        else:
            unwatched_other.append(item)
    ordered = watched_same + unwatched_same + watched_other + unwatched_other
    return ordered[:_MAX_SEEDS]


async def _tmdb_get(client: httpx.AsyncClient, path: str, params: dict | None = None) -> list[dict]:
    response = await client.get(f"{_TMDB_API}{path}", params=params)
    response.raise_for_status()
    payload = response.json()
    results = payload.get("results") if isinstance(payload, dict) else None
    return [r for r in results if isinstance(r, dict)] if isinstance(results, list) else []


async def _resolve_seed(client: httpx.AsyncClient, seed: dict) -> tuple[dict, int] | None:
    mtype = _media_type(seed["kind"])
    target = _normalize_title(seed["title"])
    cache_key = f"tmdb:seed:{mtype}:{target}"
    cached_id = cache_get(cache_key)
    if type(cached_id) is int:
        return seed, cached_id
    results = await _tmdb_get(client, f"/search/{mtype}", {"query": seed["title"], "include_adult": "false"})
    if not results:
        return None
    title_key = "title" if mtype == "movie" else "name"
    for result in results:
        if isinstance(result.get(title_key), str) and _normalize_title(result[title_key]) == target and type(result.get("id")) is int:
            cache_set(cache_key, result["id"], ttl=3600)
            return seed, result["id"]
    first_id = results[0].get("id")
    if type(first_id) is int:
        cache_set(cache_key, first_id, ttl=3600)
        return seed, first_id
    return None


async def _fetch_for_seed(
    client: httpx.AsyncClient,
    seed: dict,
    tmdb_id: int,
    *,
    page: int = 1,
) -> tuple[dict, list[dict]]:
    mtype = _media_type(seed["kind"])
    results = await _tmdb_get(client, f"/{mtype}/{tmdb_id}/recommendations", {"page": page})
    if not results:
        results = await _tmdb_get(client, f"/{mtype}/{tmdb_id}/similar", {"page": page})
    return seed, results


def _format_reason(reasons: list[tuple[str, bool]]) -> str:
    if not reasons:
        return "Trending this week"
    watched_titles = [title for title, watched in reasons if watched]
    titles = watched_titles if watched_titles else [title for title, _ in reasons]
    verb = "Because you watched" if watched_titles else "Based on"
    if len(titles) == 1:
        return f"{verb} {titles[0]}"
    return f"{verb} {titles[0]} & {titles[1]}"


async def _fetch_random_discover(
    client: httpx.AsyncClient,
    kind: Literal["all", "movie", "series"],
    *,
    page: int = 1,
    seed: int | None = None,
) -> list[tuple[str, list[dict]]]:
    """Fetch high-rated pages from TMDB discover for fresh shows and movies."""
    types = ["movie", "tv"] if kind == "all" else [_media_type(kind)]
    if seed is not None:
        tmdb_page = ((seed + page - 1) % 50) + 1
        pages = [(mtype, tmdb_page) for mtype in types]
    elif page == 1:
        pages = [(mtype, random.randint(1, 10)) for mtype in types]
    else:
        tmdb_page = ((page - 1) % 50) + 1
        pages = [(mtype, tmdb_page) for mtype in types]
    batches = await asyncio.gather(
        *(
            _tmdb_get(
                client,
                f"/discover/{mtype}",
                {
                    "include_adult": "false",
                    "sort_by": "popularity.desc",
                    "vote_count.gte": "100",
                    "vote_average.gte": "6.5",
                    "page": discover_page,
                },
            )
            for mtype, discover_page in pages
        ),
        return_exceptions=True,
    )
    output: list[tuple[str, list[dict]]] = []
    for (mtype, _), batch in zip(pages, batches):
        if isinstance(batch, list):
            output.append((mtype, batch))
    return output


async def get_recommendations(
    items: list[dict],
    *,
    kind: Literal["all", "movie", "series"] = "all",
    limit: int = 18,
    page: int = 1,
    seed: int | None = None,
) -> list[WatchlistRecommendation]:
    token = settings.tmdb_read_access_token
    if not token:
        raise CatalogError("Recommendations are not configured yet.")

    existing = {
        (_normalize_title(item["title"]), item["kind"])
        for item in items
        if isinstance(item.get("title"), str) and item.get("kind") in ("movie", "series")
    }
    seeds = _select_seeds(items, kind)
    used_random = False

    try:
        async with create_async_client(
            timeout=6.0,
            headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
            follow_redirects=False,
        ) as client:
            candidates: dict[str, _Candidate] = {}

            if seeds:
                resolved_raw = await asyncio.gather(
                    *(_resolve_seed(client, s) for s in seeds),
                    return_exceptions=True,
                )
                resolved = [entry for entry in resolved_raw if isinstance(entry, tuple)]
                if resolved:
                    seed_batches = await asyncio.gather(
                        *(_fetch_for_seed(client, s, tid, page=page) for s, tid in resolved),
                        return_exceptions=True,
                    )
                    for batch in seed_batches:
                        if not isinstance(batch, tuple):
                            continue
                        seed, raw_list = batch
                        fallback_type = _media_type(seed["kind"])
                        for raw in raw_list:
                            cand = _parse_candidate(raw, fallback_media_type=fallback_type)
                            if not cand:
                                continue
                            if kind != "all" and cand.kind != kind:
                                continue
                            if (_normalize_title(cand.title), cand.kind) in existing:
                                continue
                            existing_cand = candidates.get(cand.item_id)
                            reason_pair = (seed["title"], bool(seed.get("watched")))
                            if existing_cand:
                                if reason_pair not in existing_cand.reasons:
                                    existing_cand.reasons.append(reason_pair)
                            else:
                                cand.reasons.append(reason_pair)
                                candidates[cand.item_id] = cand

            if not candidates:
                used_random = True
                for mtype, raw_list in await _fetch_random_discover(client, kind, page=page, seed=seed):
                    for raw in raw_list:
                        cand = _parse_candidate(raw, fallback_media_type=mtype)
                        if not cand:
                            continue
                        if kind != "all" and cand.kind != kind:
                            continue
                        if (_normalize_title(cand.title), cand.kind) in existing:
                            continue
                        candidates.setdefault(cand.item_id, cand)

            if not candidates and page == 1:
                used_random = False
                trending_type = "all" if kind == "all" else _media_type(kind)
                trending = await _tmdb_get(client, f"/trending/{trending_type}/week")
                fallback_type = None if trending_type == "all" else trending_type
                for raw in trending:
                    cand = _parse_candidate(raw, fallback_media_type=fallback_type)
                    if not cand:
                        continue
                    if kind != "all" and cand.kind != kind:
                        continue
                    if (_normalize_title(cand.title), cand.kind) in existing:
                        continue
                    candidates.setdefault(cand.item_id, cand)
    except (httpx.HTTPError, ValueError) as error:
        raise CatalogError("Recommendations are temporarily unavailable. Try again shortly.") from error

    if used_random:
        pool = list(candidates.values())
        shuffler = random.Random(seed * 1000 + page) if seed is not None else random
        shuffler.shuffle(pool)
        ranked = pool[:limit]
    else:
        ranked = sorted(
            candidates.values(),
            key=lambda c: (len(c.reasons) * 5.0 + c.base_score, c.rating or 0.0),
            reverse=True,
        )[:limit]

    default_reason = "Random pick" if used_random else "Trending this week"
    return [
        WatchlistRecommendation(
            id=c.item_id,
            title=c.title,
            kind=c.kind,
            poster_url=c.poster_url,
            year=c.year,
            reason=_format_reason(c.reasons) if c.reasons else default_reason,
            rating=c.rating,
            overview=c.overview,
        )
        for c in ranked
    ]
