"""What is asked of GitHub's GraphQL API."""

import re

import httpx
import pytest

from app.services import github

VIEWER = {
    "login": "octo",
    "url": "https://github.com/octo",
    "repositories": {"totalCount": 0, "nodes": [], "pageInfo": {"hasNextPage": False, "endCursor": None}},
}


@pytest.mark.parametrize("include_stats", [True, False])
async def test_every_required_variable_is_sent(monkeypatch, include_stats):
    sent = {}

    def answer(request: httpx.Request) -> httpx.Response:
        import json

        sent.update(json.loads(request.content))
        return httpx.Response(200, json={"data": {"viewer": VIEWER}})

    monkeypatch.setattr(
        github, "create_async_client", lambda **_: httpx.AsyncClient(transport=httpx.MockTransport(answer))
    )
    data = await github.fetch_github_data("token", include_stats=include_stats)
    required = re.findall(r"\$(\w+): \w+!", github.GITHUB_QUERY)
    assert set(required) <= set(sent["variables"])
    assert sent["variables"]["includeStats"] is include_stats
    assert data["github"]["username"] == "octo"
