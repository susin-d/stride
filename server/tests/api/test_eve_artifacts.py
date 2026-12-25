"""API tests: documents and presentations made by Eve."""

import pytest

from app.services.artifacts.store import MAX_PREVIOUS_VERSIONS, ArtifactError
from app.services.eve.dispatcher import dispatch_tool
from app.services.eve.tools import EVE_TOOLS, READ_ONLY_TOOL_NAMES
from tests.support import TEST_USER, get_sql_client, seed_user

URL = "/api/v1/eve/artifacts"


@pytest.fixture()
def api(auth_client, db):
    seed_user()
    return auth_client


def _tool(name, **arguments):
    return dispatch_tool(get_sql_client(), TEST_USER["uid"], name, arguments)[0]


def _document(markdown="First part.", title="Report"):
    return _tool("create_document", title=title, markdown=markdown)["artifact"]


def _deck(count=3):
    slides = [{"title": f"Slide {number}", "bullets": ["a"]} for number in range(1, count + 1)]
    return _tool("create_presentation", title="Deck", slides=slides)["artifact"]


def test_document_is_created_read_and_downloaded(api):
    made = _document("# Report\n\nHello")
    url = f"{URL}/{made['id']}"
    assert [item["id"] for item in api.get(URL).json()["items"]] == [made["id"]]
    assert "content" not in api.get(URL).json()["items"][0]
    assert api.get(url).json()["content"] == {"markdown": "# Report\n\nHello"}
    word = api.get(f"{url}/download?format=docx")
    assert word.status_code == 200 and word.content.startswith(b"PK")
    assert api.get(f"{url}/download?format=md").text == "# Report\n\nHello"
    assert api.get(f"{url}/download?format=pptx").status_code == 400


def test_nobody_else_can_use_it(api, other_user_headers):
    url = f"{URL}/{_document()['id']}"
    assert api.get(URL, headers=other_user_headers).json()["items"] == []
    assert api.get(url, headers=other_user_headers).status_code == 404
    assert api.get(f"{url}/download?format=md", headers=other_user_headers).status_code == 404
    change = {"title": "Mine", "base_version": 1}
    assert api.patch(url, json=change, headers=other_user_headers).status_code == 404
    assert api.post(f"{url}/restore", json={"version": 1}, headers=other_user_headers).status_code == 404
    assert api.delete(url, headers=other_user_headers).status_code == 404


def test_edits_keep_older_versions_that_can_be_restored(api):
    url = f"{URL}/{_document('one')['id']}"
    changed = api.patch(url, json={"content": {"markdown": "two"}, "base_version": 1}).json()
    assert changed["version"] == 2 and [v["version"] for v in changed["previous_versions"]] == [1]
    assert "content" not in changed["previous_versions"][0]
    # Based on a version that is no longer the latest one
    assert api.patch(url, json={"content": {"markdown": "x"}, "base_version": 1}).status_code == 409
    restored = api.post(f"{url}/restore", json={"version": 1}).json()
    assert restored["content"] == {"markdown": "one"} and restored["version"] == 3
    assert api.post(f"{url}/restore", json={"version": 99}).status_code == 404


def test_only_the_last_versions_are_kept(api):
    made = _document()
    for number in range(MAX_PREVIOUS_VERSIONS + 3):
        _tool("update_artifact", artifact_id=made["id"], markdown=f"text {number}")
    versions = api.get(f"{URL}/{made['id']}").json()["previous_versions"]
    assert len(versions) == MAX_PREVIOUS_VERSIONS and versions[0]["version"] == MAX_PREVIOUS_VERSIONS + 3


def test_deleted_ones_are_gone(api):
    url = f"{URL}/{_document()['id']}"
    assert api.delete(url).status_code == 204
    assert api.get(url).status_code == 404 and api.get(URL).json()["items"] == []


def test_eve_changes_parts_of_a_document(api):
    made = _document("Alpha beta. Gamma.")
    _tool("update_artifact", artifact_id=made["id"], append=True, markdown="## More")
    _tool("update_artifact", artifact_id=made["id"], find="beta", markdown="delta")
    saved = api.get(f"{URL}/{made['id']}").json()
    assert saved["content"]["markdown"] == "Alpha delta. Gamma.\n\n## More"
    # Adding replaces nothing, so it needs no older version
    assert [v["version"] for v in saved["previous_versions"]] == [2]
    with pytest.raises(ArtifactError, match="2 times"):
        _tool("update_artifact", artifact_id=made["id"], find="a.", markdown="x")


def test_eve_changes_single_slides(api):
    made = _deck()
    identity = {"artifact_id": made["id"]}
    _tool("update_artifact", **identity, append=True, slides=[{"title": "Last"}])
    _tool("update_artifact", **identity, slide_number=2, slides=[{"slide_number": 2, "title": "New", "quote": None}])
    _tool("update_artifact", **identity, slide_number=1)
    _tool("update_artifact", **identity, theme="ink", title="Dark deck")
    saved = api.get(f"{URL}/{made['id']}").json()
    assert [slide["title"] for slide in saved["content"]["slides"]] == ["New", "Slide 3", "Last"]
    assert saved["title"] == "Dark deck" and saved["design"]["colors"]["background"] == "#12161D"
    assert len(saved["design"]["slides"]) == 3
    assert _tool("read_artifact", **identity)["slides"][2] == {"slide_number": 3, "title": "Last"}
    with pytest.raises(ArtifactError, match="no slide 9"):
        _tool("update_artifact", **identity, slide_number=9, slides=[{"title": "x"}])


def test_content_that_does_not_fit_is_explained(api):
    slides = [{"title": "Both", "bullets": ["a"], "table": {"columns": ["x"], "rows": []}}]
    with pytest.raises(ArtifactError, match="slides.0: a slide shows only one of"):
        _tool("create_presentation", title="Deck", slides=slides)
    url = f"{URL}/{_deck()['id']}"
    assert api.patch(url, json={"content": {"slides": []}, "base_version": 1}).status_code == 400


def test_whatsapp_contacts_cannot_reach_documents():
    names = {tool["name"] for tool in EVE_TOOLS}
    documents = {"create_document", "create_presentation", "read_artifact", "update_artifact", "list_artifacts"}
    assert documents <= names and not documents & READ_ONLY_TOOL_NAMES


def test_code_can_be_changed_and_html_runs_in_a_sandbox(api):
    page = "<!doctype html><title>Quiz</title><script>localStorage.a = 1</script>"
    made = _tool("create_code", title="Quiz", language="HTML", code=page)
    assert made["line_count"] == 1
    url = f"{URL}/{made['artifact']['id']}"
    saved = api.get(url).json()
    assert saved["content"] == {"language": "html", "code": page}
    assert saved["preview_html"].startswith("<!doctype html><script>") and saved["preview_html"].endswith(page[15:])
    _tool("update_artifact", artifact_id=made["artifact"]["id"], find="Quiz", code="Test")
    assert "<title>Test</title>" in api.get(url).json()["content"]["code"]
    script = _tool("create_code", title="Sum", language="python", code="print(1)")["artifact"]
    assert api.get(f"{URL}/{script['id']}").json()["preview_html"] is None


def test_report_lists_its_sources(api):
    first, second = ({"title": f"Page [{n}]", "url": f"https://example.com/{n}"} for n in (1, 2))
    made = _tool("create_document", title="Report", markdown="True [1].", sources=[first])["artifact"]
    _tool("update_artifact", artifact_id=made["id"], append=True, markdown="Also [2].", sources=[second])
    text = api.get(f"{URL}/{made['id']}/download?format=md").text
    assert text.endswith("## Sources\n\n1. [Page (1)](https://example.com/1)\n2. [Page (2)](https://example.com/2)\n")
    with pytest.raises(ArtifactError, match="sources.0.url"):
        _tool("create_document", title="x", markdown="x", sources=[{"title": "a", "url": "javascript:alert(1)"}])
