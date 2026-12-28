"""Watchlist persistence, pagination, and ownership through the public API."""

from types import SimpleNamespace

import httpx
import pytest

from app.services import watchlist_catalog, watchlist_recommendations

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
    changes = {"title": first["title"], "kind": "movie", "poster_url": None, "watched": True}
    assert auth_client.put(entry_path, json=changes, headers=other_user_headers).status_code == 404
    assert auth_client.delete(entry_path, headers=other_user_headers).status_code == 404
    response = auth_client.put(entry_path, json=changes)
    assert response.status_code == 200
    assert response.json() == {"id": first["id"], **changes}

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
    }
    assert series == {
        "id": "tv:42", "title": "Title & Co", "kind": "series", "poster_url": None, "year": "2024",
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


def test_recommendations_fall_back_to_trending_when_watchlist_empty(auth_client, monkeypatch):
    def handle_trending(request):
        assert request.url.path == "/3/trending/tv/week"
        return httpx.Response(200, json={"results": [
            {"id": 500, "media_type": "tv", "name": "Severance", "poster_path": "/sev.jpg", "first_air_date": "2022-02-18", "vote_average": 8.4, "vote_count": 1200},
        ]})

    monkeypatch.setattr(watchlist_recommendations, "settings", SimpleNamespace(tmdb_read_access_token="test-token"))
    monkeypatch.setattr(
        watchlist_recommendations, "create_async_client",
        lambda **kwargs: httpx.AsyncClient(transport=httpx.MockTransport(handle_trending), **kwargs),
    )

    response = auth_client.get(f"{PATH}/recommendations", params={"kind": "series"})
    assert response.status_code == 200
    assert response.json() == [{
        "id": "tv:500",
        "title": "Severance",
        "kind": "series",
        "poster_url": "https://image.tmdb.org/t/p/w500/sev.jpg",
        "year": "2022",
        "reason": "Trending this week",
        "rating": 8.4,
        "overview": None,
    }]


def test_recommendations_require_sign_in(client):
    assert client.get(f"{PATH}/recommendations").status_code == 401


def test_unconfigured_recommendations_return_503(auth_client, monkeypatch):
    monkeypatch.setattr(watchlist_recommendations, "settings", SimpleNamespace(tmdb_read_access_token=""))
    assert auth_client.get(f"{PATH}/recommendations").status_code == 503


def test_recommendations_shuffle_returns_random_discover_picks(auth_client, monkeypatch):
    def handle_discover(request):
        assert request.url.path == "/3/discover/tv"
        return httpx.Response(200, json={"results": [
            {"id": 601, "name": "Dark", "poster_path": "/dark.jpg", "first_air_date": "2017-12-01", "vote_average": 8.4, "vote_count": 6000},
        ]})

    monkeypatch.setattr(watchlist_recommendations, "settings", SimpleNamespace(tmdb_read_access_token="test-token"))
    monkeypatch.setattr(
        watchlist_recommendations, "create_async_client",
        lambda **kwargs: httpx.AsyncClient(transport=httpx.MockTransport(handle_discover), **kwargs),
    )

    response = auth_client.get(f"{PATH}/recommendations", params={"kind": "series", "shuffle": "true"})
    assert response.status_code == 200
    assert response.json() == [{
        "id": "tv:601",
        "title": "Dark",
        "kind": "series",
        "poster_url": "https://image.tmdb.org/t/p/w500/dark.jpg",
        "year": "2017",
        "reason": "Random pick",
        "rating": 8.4,
        "overview": None,
    }]
