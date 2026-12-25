"""API tests: approving a plan, writing files, previewing and downloading a website."""

import io
import zipfile

import pytest

from app.core.config import settings
from app.services.eve.dispatcher import dispatch_tool
from app.services.eve.tools import EVE_TOOLS
from app.services.prompts.studio import studio_instructions
from app.services.studio import git_ops
from tests.support import TEST_USER, get_sql_client, seed_user

PROJECTS = "/api/v1/studio/projects"


@pytest.fixture()
def api(auth_client, db, tmp_path, monkeypatch):
    seed_user()
    monkeypatch.setattr(git_ops, "is_available", lambda: False)
    before = settings.workspace_storage_path
    object.__setattr__(settings, "workspace_storage_path", str(tmp_path))
    yield auth_client
    object.__setattr__(settings, "workspace_storage_path", before)


def _tool(name, /, **arguments):
    return dispatch_tool(get_sql_client(), TEST_USER["uid"], name, arguments)[0]


def _site(api, files):
    project = _tool("create_studio_project", name="Bakery")["project"]
    plan = _tool("submit_build_plan", workspace_id=project["id"], title="Bakery site", files=[{"path": "index.html"}])
    assert plan["plan"] == {"project_id": project["id"], "title": "Bakery site"}
    api.post(f"{PROJECTS}/{project['id']}/plan/status", json={"status": "approved"})
    written = _tool("write_studio_files", workspace_id=project["id"], files=files)
    assert written["project"] == {"id": project["id"], "name": "Bakery"}
    return project["id"]


def _preview(api, project_id, path="index.html"):
    preview = api.post(f"{PROJECTS}/{project_id}/preview").json()
    return preview, api.get(preview["preview_url"].replace("index.html", path), headers={"Authorization": ""})


def test_eve_cannot_build_before_the_user_approves(api, other_user_headers):
    project_id = _tool("create_studio_project", name="Bakery")["project"]["id"]
    files = [{"path": "index.html", "content": "<p>hi</p>"}]
    _tool("submit_build_plan", workspace_id=project_id, title="Bakery site")
    with pytest.raises(ValueError, match="not approved"):
        _tool("write_studio_files", workspace_id=project_id, files=files)
    decision = {"status": "approved"}
    assert api.post(f"{PROJECTS}/{project_id}/plan/status", json=decision, headers=other_user_headers).status_code == 404
    assert api.post(f"{PROJECTS}/{project_id}/plan/status", json=decision).json()["plan_status"] == "approved"
    assert _tool("write_studio_files", workspace_id=project_id, files=files)["written"] == 1
    # A new plan needs a new approval
    _tool("submit_build_plan", workspace_id=project_id, title="Bigger site")
    with pytest.raises(ValueError, match="not approved"):
        _tool("write_studio_files", workspace_id=project_id, files=files)


def test_eve_has_no_tool_to_approve(api):
    names = {tool["name"] for tool in EVE_TOOLS}
    assert not {name for name in names if "approve" in name or "plan_status" in name}


def test_preview_is_sandboxed_and_its_scripts_load(api):
    page = "<!doctype html><html><head><title>x</title></head><body></body></html>"
    files = [{"path": "index.html", "content": page}, {"path": "js/app.js", "content": "1"}, {"path": "about/index.html", "content": "About"}]
    project_id = _site(api, files)
    info, response = _preview(api, project_id)
    policy = response.headers["content-security-policy"]
    assert policy.startswith("sandbox allow-scripts") and "allow-same-origin" not in policy
    assert response.headers["referrer-policy"] == "no-referrer"
    # Before the page's own code runs there is a storage it can use
    assert response.text.index("localStorage") < response.text.index("<title>")
    assert not info["needs_build"]
    script = _preview(api, project_id, "js/app.js")[1]
    assert script.headers["content-type"].startswith("text/javascript")
    assert script.headers["access-control-allow-origin"] == "*" and script.text == "1"
    assert _preview(api, project_id, "about/")[1].text.endswith("About")


def test_react_project_says_that_it_needs_a_build(api):
    files = [
        {"path": "index.html", "content": "<div id=root></div>"},
        {"path": "package.json", "content": '{"scripts": {"build": "vite build"}}'},
    ]
    project_id = _site(api, files)
    assert _preview(api, project_id)[0]["needs_build"]
    _tool("write_studio_files", workspace_id=project_id, files=[{"path": "dist/index.html", "content": "built"}])
    info, response = _preview(api, project_id)
    assert not info["needs_build"] and response.text.endswith("built")


def test_download_leaves_out_dependencies_and_secrets(api, other_user_headers):
    names = ["index.html", "css/style.css", ".env", ".env.local", ".env.example", "node_modules/a/index.js"]
    project_id = _site(api, [{"path": name, "content": name} for name in names])
    response = api.get(f"{PROJECTS}/{project_id}/archive")
    with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
        assert set(archive.namelist()) == {"index.html", "css/style.css", ".env.example"}
        assert archive.read("css/style.css") == b"css/style.css"
    assert api.get(f"{PROJECTS}/{project_id}/archive", headers=other_user_headers).status_code == 404


def test_eve_knows_what_the_server_can_run():
    assert "npm run build" in studio_instructions(can_build=True)
    assert "do not call run_studio_command" in studio_instructions(can_build=False)
