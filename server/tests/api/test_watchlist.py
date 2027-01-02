"""Watchlist persistence, pagination, and ownership through the public API."""

from types import SimpleNamespace

import httpx
import pytest

from app.services import watchlist_catalog, watchlist_details, watchlist_entities, watchlist_recommendations

PATH = "/api/v1/watchlist"


def test_watchlist_crud_and_user_isolation(auth_client, other_user_headers):
    poster = "https://example.com/poster.jpg"
    response = auth_client.post(PATH, json={"title": "  First title  ", "kind": "movie", "poster_url": poster})
    assert response.status_code == 201
    first = response.json()
    assert first["title"] == "First title"
    assert first["poster_url"] == poster
    assert first["watched"] is False

    response = auth_client.post(PATH, json={"title": "Second title", "kind": "series"})
    assert response.status_code == 201
    latest = response.json()

    page = auth_client.get(PATH, params={"limit": 1}).json()
    assert page["items"] == [latest]
    assert page["has_more"]
    assert auth_client.get(PATH, params={"cursor": page["next_cursor"]}).json()["items"] == [first]
    assert auth_client.get(PATH, headers=other_user_headers).json()["items"] == []

    entry_path = f"{PATH}/{first['id']}"
    changes = {"title": first["title"], "kind": "movie", "poster_url": None, "watched": True, "episodes_watched": 0, "total_episodes": None}
    assert auth_client.put(entry_path, json=changes, headers=other_user_headers).status_code == 404
    assert auth_client.delete(entry_path, headers=other_user_headers).status_code == 404
    response = auth_client.put(entry_path, json=changes)
    assert response.status_code == 200
    assert response.json() == {"id": first["id"], **changes}

    ep_update = auth_client.put(
        f"{PATH}/{latest['id']}",
        json={"title": latest["title"], "kind": "series", "poster_url": None, "watched": False, "episodes_watched": 12, "total_episodes": 24},
    )
    assert ep_update.status_code == 200
    assert ep_update.json()["episodes_watched"] == 12
    assert ep_update.json()["total_episodes"] == 24
    latest = ep_update.json()

    assert auth_client.delete(entry_path).status_code == 204
    assert auth_client.get(PATH).json()["items"] == [latest]
    assert auth_client.put(entry_path, json=changes).status_code == 404


@pytest.mark.parametrize("changes", [
    {"title": "   "},
    {"kind": "podcast"},
    {"poster_url": "http://example.com/poster.jpg"},
    {"poster_url": "https://user:password@example.com/poster.jpg"},
])
def test_watchlist_rejects_invalid_entries(auth_client, changes):
    assert auth_client.post(PATH, json={"title": "Title", "kind": "movie", **changes}).status_code == 422


def test_catalog_search_maps_movies_and_series_and_saves_the_poster(auth_client, monkeypatch):
    def handle_search(request):
        assert request.url.host == "api.themoviedb.org"
        assert request.url.path == "/3/search/multi"
        assert request.url.params["query"] == "Title & Co"
        assert request.headers["Authorization"] == "Bearer test-token"
        return httpx.Response(200, json={"results": [
            {"id": 42, "media_type": "movie", "title": "Title & Co", "poster_path": "/poster.jpg", "release_date": "2021-04-01"},
            {"id": 42, "media_type": "tv", "name": "Title & Co", "first_air_date": "2024-08-12"},
            {"id": 7, "media_type": "person", "name": "Unrelated"},
            {"id": 8, "media_type": "movie", "title": "Adult result", "adult": True},
        ]})

    monkeypatch.setattr(watchlist_catalog, "settings", SimpleNamespace(tmdb_read_access_token="test-token"))
    monkeypatch.setattr(
        watchlist_catalog, "create_async_client",
        lambda **kwargs: httpx.AsyncClient(transport=httpx.MockTransport(handle_search), **kwargs),
    )

    response = auth_client.get(f"{PATH}/search", params={"q": " Title & Co "})
    assert response.status_code == 200
    movie, series = response.json()
    assert movie == {
        "id": "movie:42", "title": "Title & Co", "kind": "movie",
        "poster_url": "https://image.tmdb.org/t/p/w500/poster.jpg", "year": "2021",
        "rating": None, "overview": None,
    }
    assert series == {
        "id": "tv:42", "title": "Title & Co", "kind": "series", "poster_url": None, "year": "2024",
        "rating": None, "overview": None,
    }

    entry = {key: movie[key] for key in ("title", "kind", "poster_url")}
    saved = auth_client.post(PATH, json=entry)
    assert saved.status_code == 201
    assert auth_client.get(PATH).json()["items"][0]["poster_url"] == entry["poster_url"]


def test_catalog_requires_sign_in(client):
    assert client.get(f"{PATH}/search", params={"q": "Title"}).status_code == 401


def test_unconfigured_catalog_preserves_manual_entry(auth_client, monkeypatch):
    monkeypatch.setattr(watchlist_catalog, "settings", SimpleNamespace(tmdb_read_access_token=""))
    assert auth_client.get(f"{PATH}/search", params={"q": "Title"}).status_code == 503
    assert auth_client.post(PATH, json={"title": "Title", "kind": "movie"}).status_code == 201


def test_catalog_search_with_filters_and_filter_only_discover(auth_client, monkeypatch):
    def handle_filtered(request):
        if request.url.path == "/3/search/movie":
            return httpx.Response(200, json={"results": [
                {"id": 1, "title": "Old Action", "genre_ids": [28], "release_date": "1999-05-01", "vote_average": 8.2, "vote_count": 500, "popularity": 50},
                {"id": 2, "title": "New Action Hit", "genre_ids": [28], "release_date": "2023-06-01", "vote_average": 7.9, "vote_count": 300, "popularity": 90, "overview": "Explosive."},
                {"id": 3, "title": "New Action Flop", "genre_ids": [28], "release_date": "2023-07-01", "vote_average": 5.1, "vote_count": 200, "popularity": 80},
                {"id": 4, "title": "New Comedy", "genre_ids": [35], "release_date": "2023-08-01", "vote_average": 8.5, "vote_count": 400, "popularity": 70},
            ]})
        if request.url.path == "/3/discover/tv":
            assert request.url.params["with_genres"] == "16"
            assert request.url.params["vote_average.gte"] == "8.0"
            assert request.url.params["sort_by"] == "vote_average.desc"
            return httpx.Response(200, json={"results": [
                {"id": 99, "name": "Top Anime", "first_air_date": "2025-04-06", "vote_average": 8.6, "vote_count": 250, "popularity": 120},
            ]})
        return httpx.Response(404)

    monkeypatch.setattr(watchlist_catalog, "settings", SimpleNamespace(tmdb_read_access_token="test-token"))
    monkeypatch.setattr(
        watchlist_catalog, "create_async_client",
        lambda **kwargs: httpx.AsyncClient(transport=httpx.MockTransport(handle_filtered), **kwargs),
    )

    text_filtered = auth_client.get(
        f"{PATH}/search",
        params={"q": "Action", "kind": "movie", "genre": "action", "year_from": 2020, "year_to": 2025, "min_rating": 7},
    )
    assert text_filtered.status_code == 200
    assert [m["title"] for m in text_filtered.json()] == ["New Action Hit"]
    assert text_filtered.json()[0]["rating"] == 7.9
    assert text_filtered.json()[0]["overview"] == "Explosive."

    discover = auth_client.get(
        f"{PATH}/search",
        params={"kind": "series", "genre": "animation", "min_rating": 8, "sort": "rating"},
    )
    assert discover.status_code == 200
    assert [m["title"] for m in discover.json()] == ["Top Anime"]

    assert auth_client.get(f"{PATH}/search").status_code == 400
    assert auth_client.get(f"{PATH}/search", params={"genre": "unknown"}).status_code == 400


def test_catalog_search_and_recommendations_support_pagination(auth_client, monkeypatch):
    seen_search_pages: list[str] = []
    seen_discover_pages: list[str] = []

    def handle_search(request):
        seen_search_pages.append(request.url.params["page"])
        page_num = int(request.url.params["page"])
        return httpx.Response(200, json={"results": [
            {"id": page_num, "media_type": "movie", "title": f"Movie Page {page_num}", "release_date": "2024-01-01"},
        ]})

    def handle_discover(request):
        seen_discover_pages.append(request.url.params["page"])
        page_num = int(request.url.params["page"])
        return httpx.Response(200, json={"results": [
            {"id": 1000 + page_num, "name": f"Series Page {page_num}", "first_air_date": "2024-02-01", "vote_average": 8.0, "vote_count": 300},
        ]})

    monkeypatch.setattr(watchlist_catalog, "settings", SimpleNamespace(tmdb_read_access_token="test-token"))
    monkeypatch.setattr(
        watchlist_catalog, "create_async_client",
        lambda **kwargs: httpx.AsyncClient(transport=httpx.MockTransport(handle_search), **kwargs),
    )
    page1 = auth_client.get(f"{PATH}/search", params={"q": "Movie", "page": 1})
    page2 = auth_client.get(f"{PATH}/search", params={"q": "Movie", "page": 2})
    assert page1.status_code == 200 and [m["title"] for m in page1.json()] == ["Movie Page 1"]
    assert page2.status_code == 200 and [m["title"] for m in page2.json()] == ["Movie Page 2"]
    assert seen_search_pages == ["1", "2"]

    monkeypatch.setattr(watchlist_recommendations, "settings", SimpleNamespace(tmdb_read_access_token="test-token"))
    monkeypatch.setattr(
        watchlist_recommendations, "create_async_client",
        lambda **kwargs: httpx.AsyncClient(transport=httpx.MockTransport(handle_discover), **kwargs),
    )
    rec1 = auth_client.get(f"{PATH}/recommendations", params={"kind": "series", "page": 1, "seed": 42})
    rec2 = auth_client.get(f"{PATH}/recommendations", params={"kind": "series", "page": 2, "seed": 42})
    assert rec1.status_code == 200 and rec2.status_code == 200
    assert seen_discover_pages[0] != seen_discover_pages[1]
    assert rec1.json()[0]["id"] != rec2.json()[0]["id"]


def test_recommendations_rank_overlap_and_exclude_existing(auth_client, monkeypatch):
    auth_client.post(PATH, json={"title": "Inception", "kind": "movie", "watched": True})
    auth_client.post(PATH, json={"title": "Interstellar", "kind": "movie", "watched": True})

    def handle_tmdb(request):
        path = request.url.path
        if path == "/3/search/movie":
            q = request.url.params["query"]
            if q == "Inception":
                return httpx.Response(200, json={"results": [{"id": 100, "title": "Inception"}]})
            if q == "Interstellar":
                return httpx.Response(200, json={"results": [{"id": 200, "title": "Interstellar"}]})
        if path == "/3/movie/100/recommendations":
            return httpx.Response(200, json={"results": [
                {"id": 200, "media_type": "movie", "title": "Interstellar", "vote_average": 8.6, "vote_count": 30000},
                {"id": 300, "media_type": "movie", "title": "The Prestige", "poster_path": "/prestige.jpg", "release_date": "2006-10-19", "vote_average": 8.2, "vote_count": 15000, "overview": "Two rival magicians."},
                {"id": 301, "media_type": "movie", "title": "Memento", "release_date": "2000-10-11", "vote_average": 8.2, "vote_count": 14000},
            ]})
        if path == "/3/movie/200/recommendations":
            return httpx.Response(200, json={"results": [
                {"id": 300, "media_type": "movie", "title": "The Prestige", "poster_path": "/prestige.jpg", "release_date": "2006-10-19", "vote_average": 8.2, "vote_count": 15000, "overview": "Two rival magicians."},
                {"id": 302, "media_type": "movie", "title": "Arrival", "release_date": "2016-11-10", "vote_average": 7.6, "vote_count": 17000},
            ]})
        return httpx.Response(404)

    monkeypatch.setattr(watchlist_recommendations, "settings", SimpleNamespace(tmdb_read_access_token="test-token"))
    monkeypatch.setattr(
        watchlist_recommendations, "create_async_client",
        lambda **kwargs: httpx.AsyncClient(transport=httpx.MockTransport(handle_tmdb), **kwargs),
    )

    response = auth_client.get(f"{PATH}/recommendations")
    assert response.status_code == 200
    items = response.json()
    titles = [item["title"] for item in items]
    assert "Interstellar" not in titles
    assert titles[0] == "The Prestige"
    assert items[0]["rating"] == 8.2
    assert items[0]["year"] == "2006"
    assert items[0]["poster_url"] == "https://image.tmdb.org/t/p/w500/prestige.jpg"
    assert "Because you watched" in items[0]["reason"]
    assert "&" in items[0]["reason"]


def test_recommendations_fall_back_to_random_discover_when_watchlist_empty(auth_client, monkeypatch):
    def handle_discover(request):
        assert request.url.path == "/3/discover/tv"
        return httpx.Response(200, json={"results": [
            {"id": 500, "name": "Severance", "poster_path": "/sev.jpg", "first_air_date": "2022-02-18", "vote_average": 8.4, "vote_count": 1200},
        ]})

    monkeypatch.setattr(watchlist_recommendations, "settings", SimpleNamespace(tmdb_read_access_token="test-token"))
    monkeypatch.setattr(
        watchlist_recommendations, "create_async_client",
        lambda **kwargs: httpx.AsyncClient(transport=httpx.MockTransport(handle_discover), **kwargs),
    )

    response = auth_client.get(f"{PATH}/recommendations", params={"kind": "series"})
    assert response.status_code == 200
    assert response.json() == [{
        "id": "tv:500",
        "title": "Severance",
        "kind": "series",
        "poster_url": "https://image.tmdb.org/t/p/w500/sev.jpg",
        "year": "2022",
        "reason": "Random pick",
        "rating": 8.4,
        "overview": None,
    }]


def test_recommendations_require_sign_in(client):
    assert client.get(f"{PATH}/recommendations").status_code == 401


def test_unconfigured_recommendations_return_503(auth_client, monkeypatch):
    monkeypatch.setattr(watchlist_recommendations, "settings", SimpleNamespace(tmdb_read_access_token=""))
    assert auth_client.get(f"{PATH}/recommendations").status_code == 503


def test_title_details_by_tmdb_id_maps_movie_credits_and_trailer(auth_client, monkeypatch):
    def handle_details(request):
        assert request.url.path == "/3/movie/566525"
        assert request.url.params["append_to_response"] == "credits,videos,watch/providers,recommendations,release_dates"
        return httpx.Response(200, json={
            "id": 566525,
            "title": "Shang-Chi",
            "tagline": "You can't outrun your destiny.",
            "overview": "Full synopsis here.",
            "poster_path": "/poster.jpg",
            "backdrop_path": "/backdrop.jpg",
            "release_date": "2021-09-01",
            "vote_average": 7.54,
            "vote_count": 9000,
            "genres": [{"id": 28, "name": "Action"}, {"id": 14, "name": "Fantasy"}],
            "status": "Released",
            "original_language": "en",
            "runtime": 132,
            "budget": 150000000,
            "revenue": 432243292,
            "release_dates": {
                "results": [
                    {"iso_3166_1": "US", "release_dates": [{"certification": "PG-13"}]},
                    {"iso_3166_1": "IN", "release_dates": [{"certification": "UA"}]},
                ],
            },
            "watch/providers": {
                "results": {
                    "IN": {
                        "link": "https://www.themoviedb.org/movie/566525/watch?locale=IN",
                        "flatrate": [{"provider_name": "Disney+ Hotstar", "logo_path": "/hotstar.png"}],
                        "rent": [{"provider_name": "Apple TV", "logo_path": "/apple.jpg"}],
                    },
                },
            },
            "recommendations": {
                "results": [
                    {"id": 284054, "media_type": "movie", "title": "Black Panther", "poster_path": "/bp.jpg", "release_date": "2018-02-13", "vote_average": 7.4, "vote_count": 21000},
                ],
            },
            "credits": {
                "crew": [
                    {"id": 1001, "name": "Destin Daniel Cretton", "job": "Director", "profile_path": "/ddc.jpg"},
                    {"id": 1002, "name": "Someone Else", "job": "Producer"},
                ],
                "cast": [
                    {"id": 2001, "name": "Simu Liu", "character": "Shaun / Shang-Chi", "profile_path": "/simu.jpg"},
                    {"name": "Awkwafina", "character": "Katy"},
                ],
            },
            "videos": {
                "results": [
                    {"site": "YouTube", "type": "Teaser", "official": True, "key": "teaserKey1"},
                    {"site": "YouTube", "type": "Trailer", "official": True, "key": "trailerKey1"},
                ],
            },
        })

    monkeypatch.setattr(watchlist_details, "settings", SimpleNamespace(tmdb_read_access_token="test-token"))
    monkeypatch.setattr(
        watchlist_details, "create_async_client",
        lambda **kwargs: httpx.AsyncClient(transport=httpx.MockTransport(handle_details), **kwargs),
    )

    response = auth_client.get(f"{PATH}/details", params={"tmdb_id": "movie:566525", "region": "in"})
    assert response.status_code == 200
    assert response.json() == {
        "id": "movie:566525",
        "title": "Shang-Chi",
        "kind": "movie",
        "tagline": "You can't outrun your destiny.",
        "overview": "Full synopsis here.",
        "poster_url": "https://image.tmdb.org/t/p/w500/poster.jpg",
        "backdrop_url": "https://image.tmdb.org/t/p/w1280/backdrop.jpg",
        "release_date": "2021-09-01",
        "year": "2021",
        "certification": "UA",
        "rating": 7.5,
        "vote_count": 9000,
        "genres": ["Action", "Fantasy"],
        "status": "Released",
        "original_language": "EN",
        "runtime_minutes": 132,
        "budget": 150000000,
        "revenue": 432243292,
        "seasons_count": None,
        "episodes_count": None,
        "episode_runtime_minutes": None,
        "networks": [],
        "network_links": [],
        "directors": ["Destin Daniel Cretton"],
        "director_links": [
            {"id": 1001, "name": "Destin Daniel Cretton", "image_url": "https://image.tmdb.org/t/p/w185/ddc.jpg"},
        ],
        "cast": [
            {"id": 2001, "name": "Simu Liu", "character": "Shaun / Shang-Chi", "profile_url": "https://image.tmdb.org/t/p/w185/simu.jpg"},
            {"id": None, "name": "Awkwafina", "character": "Katy", "profile_url": None},
        ],
        "watch_providers": {
            "region": "IN",
            "link": "https://www.themoviedb.org/movie/566525/watch?locale=IN",
            "stream": [{"name": "Disney+ Hotstar", "logo_url": "https://image.tmdb.org/t/p/w92/hotstar.png"}],
            "rent": [{"name": "Apple TV", "logo_url": "https://image.tmdb.org/t/p/w92/apple.jpg"}],
            "buy": [],
        },
        "seasons": [],
        "next_episode_to_air": None,
        "recommendations": [
            {
                "id": "movie:284054",
                "title": "Black Panther",
                "kind": "movie",
                "poster_url": "https://image.tmdb.org/t/p/w500/bp.jpg",
                "year": "2018",
                "rating": 7.4,
            },
        ],
        "trailer_url": "https://www.youtube.com/watch?v=trailerKey1",
        "tmdb_url": "https://www.themoviedb.org/movie/566525",
    }


def test_title_details_by_title_resolves_series(auth_client, monkeypatch):
    def handle_tmdb(request):
        if request.url.path == "/3/search/tv":
            assert request.url.params["query"] == "Severance"
            return httpx.Response(200, json={"results": [{"id": 95396, "name": "Severance"}]})
        if request.url.path == "/3/tv/95396":
            assert request.url.params["append_to_response"] == "credits,videos,watch/providers,recommendations,content_ratings"
            return httpx.Response(200, json={
                "id": 95396,
                "name": "Severance",
                "overview": "Mark leads a team of office workers.",
                "first_air_date": "2022-02-17",
                "vote_average": 8.4,
                "vote_count": 1500,
                "number_of_seasons": 2,
                "number_of_episodes": 19,
                "episode_run_time": [50],
                "networks": [{"id": 2552, "name": "Apple TV+", "logo_path": "/appletv.png"}],
                "created_by": [{"id": 777, "name": "Dan Erickson"}],
                "next_episode_to_air": {"air_date": "2027-01-15", "season_number": 3, "episode_number": 1, "name": "Premiere"},
                "content_ratings": {"results": [{"iso_3166_1": "US", "rating": "TV-MA"}]},
                "seasons": [
                    {"season_number": 0, "name": "Specials", "episode_count": 1},
                    {"season_number": 1, "name": "Season 1", "episode_count": 9, "air_date": "2022-02-17", "vote_average": 8.5},
                ],
                "credits": {"cast": [{"name": "Adam Scott", "character": "Mark Scout"}]},
            })
        return httpx.Response(404)

    monkeypatch.setattr(watchlist_details, "settings", SimpleNamespace(tmdb_read_access_token="test-token"))
    monkeypatch.setattr(
        watchlist_details, "create_async_client",
        lambda **kwargs: httpx.AsyncClient(transport=httpx.MockTransport(handle_tmdb), **kwargs),
    )

    response = auth_client.get(f"{PATH}/details", params={"title": "Severance", "kind": "series"})
    assert response.status_code == 200
    body = response.json()
    assert body["id"] == "tv:95396"
    assert body["certification"] == "TV-MA"
    assert body["seasons_count"] == 2
    assert body["episodes_count"] == 19
    assert body["episode_runtime_minutes"] == 50
    assert body["networks"] == ["Apple TV+"]
    assert body["network_links"] == [{"id": 2552, "name": "Apple TV+", "image_url": "https://image.tmdb.org/t/p/w92/appletv.png"}]
    assert body["directors"] == ["Dan Erickson"]
    assert body["director_links"] == [{"id": 777, "name": "Dan Erickson", "image_url": None}]
    assert body["next_episode_to_air"] == {"air_date": "2027-01-15", "season_number": 3, "episode_number": 1, "name": "Premiere"}
    assert [s["season_number"] for s in body["seasons"]] == [1, 0]
    assert body["seasons"][0]["air_date"] == "2022-02-17"
    assert body["seasons"][0]["year"] == "2022"
    assert body["seasons"][0]["rating"] == 8.5


def test_title_details_requires_sign_in(client):
    assert client.get(f"{PATH}/details", params={"tmdb_id": "movie:1"}).status_code == 401


def test_title_details_validation_and_errors(auth_client, monkeypatch):
    assert auth_client.get(f"{PATH}/details").status_code == 400
    assert auth_client.get(f"{PATH}/details", params={"tmdb_id": "bad-id"}).status_code == 400

    monkeypatch.setattr(watchlist_details, "settings", SimpleNamespace(tmdb_read_access_token=""))
    assert auth_client.get(f"{PATH}/details", params={"tmdb_id": "movie:1"}).status_code == 503

    monkeypatch.setattr(watchlist_details, "settings", SimpleNamespace(tmdb_read_access_token="test-token"))
    monkeypatch.setattr(
        watchlist_details, "create_async_client",
        lambda **kwargs: httpx.AsyncClient(transport=httpx.MockTransport(lambda _r: httpx.Response(404)), **kwargs),
    )
    assert auth_client.get(f"{PATH}/details", params={"tmdb_id": "movie:999999"}).status_code == 404


def test_entity_catalog_for_person_and_network(auth_client, monkeypatch):
    def handle_entity(request):
        if request.url.path == "/3/person/123":
            return httpx.Response(200, json={
                "id": 123,
                "name": "Li Haoling",
                "known_for_department": "Directing",
                "biography": "Chinese animation director.",
                "profile_path": "/lh.jpg",
                "combined_credits": {
                    "crew": [
                        {"id": 10, "media_type": "tv", "name": "Link Click", "first_air_date": "2021-04-30", "vote_average": 8.7, "vote_count": 300, "popularity": 95},
                        {"id": 11, "media_type": "tv", "name": "TO BE HERO X", "first_air_date": "2025-04-06", "vote_average": 8.5, "vote_count": 155, "popularity": 120},
                    ],
                    "cast": [],
                },
            })
        if request.url.path == "/3/network/1605":
            return httpx.Response(200, json={"id": 1605, "name": "bilibili", "origin_country": "CN", "logo_path": "/bili.png"})
        if request.url.path == "/3/discover/tv":
            if request.url.params.get("page") == "1":
                return httpx.Response(200, json={"results": [
                    {"id": 11, "name": "TO BE HERO X", "first_air_date": "2025-04-06", "vote_average": 8.5, "vote_count": 155, "popularity": 120},
                ]})
            return httpx.Response(200, json={"results": []})
        return httpx.Response(404)

    monkeypatch.setattr(watchlist_entities, "settings", SimpleNamespace(tmdb_read_access_token="test-token"))
    monkeypatch.setattr(
        watchlist_entities, "create_async_client",
        lambda **kwargs: httpx.AsyncClient(transport=httpx.MockTransport(handle_entity), **kwargs),
    )

    person = auth_client.get(f"{PATH}/entity/person/123")
    assert person.status_code == 200
    assert person.json()["name"] == "Li Haoling"
    assert [i["title"] for i in person.json()["items"]] == ["TO BE HERO X", "Link Click"]

    network = auth_client.get(f"{PATH}/entity/network/1605")
    assert network.status_code == 200
    assert network.json()["name"] == "bilibili"
    assert [i["title"] for i in network.json()["items"]] == ["TO BE HERO X"]

    assert auth_client.get(f"{PATH}/entity/network/999999").status_code == 404


def test_entity_catalog_requires_sign_in(client):
    assert client.get(f"{PATH}/entity/person/123").status_code == 401
