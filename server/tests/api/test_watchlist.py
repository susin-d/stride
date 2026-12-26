"""Watchlist persistence, pagination, and ownership through the public API."""

import pytest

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
