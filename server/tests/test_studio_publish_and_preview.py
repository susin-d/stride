"""Unit tests for Studio multi-framework build/preview and subdomain publishing."""

import json
import os

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.db.session import Base
from app.db.sql.client import SqlClient
from app.models.user import User
from app.repositories import studio as studio_repo
from app.repositories import workspace_files as ws_repo
from app.services.studio import commands as studio_commands
from app.services.studio import preview as studio_preview
from app.services.studio import publish as studio_publish


@pytest.fixture
def studio_env(tmp_path):
    before_storage = settings.workspace_storage_path
    before_domain = settings.studio_publish_domain
    object.__setattr__(settings, "workspace_storage_path", str(tmp_path))
    object.__setattr__(settings, "studio_publish_domain", "sites.stride.test")

    engine = create_engine("sqlite:///:memory:", future=True)
    Base.metadata.create_all(bind=engine)
    db = SqlClient(engine)

    with db.transaction() as session:
        session.add(User(id="user-1", email="u1@test.local", name="User 1"))
        session.add(User(id="user-2", email="u2@test.local", name="User 2"))

    try:
        yield db, tmp_path
    finally:
        object.__setattr__(settings, "workspace_storage_path", before_storage)
        object.__setattr__(settings, "studio_publish_domain", before_domain)


def test_command_runner_blocks_dev_servers_and_keeps_npm_run_build():
    with pytest.raises(studio_commands.CommandNotAllowedError, match="dev server"):
        studio_commands._restricted(["python", "-m", "http.server", "8765"])
    with pytest.raises(studio_commands.CommandNotAllowedError, match="dev server"):
        studio_commands._restricted(["npm", "run", "dev"])
    with pytest.raises(studio_commands.CommandNotAllowedError, match="dev server"):
        studio_commands._restricted(["npx", "vite"])

    assert studio_commands._restricted(["npm", "install"]) == ["npm", "--ignore-scripts", "install"]
    assert studio_commands._restricted(["npm", "run", "build"]) == ["npm", "--ignore-scripts", "run", "build"]


def test_preview_supports_any_framework_dirs_spa_routes_and_asset_rewrite(studio_env):
    _, _ = studio_env
    project = studio_repo.create_studio_project("user-1", "Vue App", stack="vue")
    ws_id = project["id"]
    ws_repo.write_file(
        "user-1",
        ".output/public/index.html",
        '<!doctype html><html><head><link rel="stylesheet" href="/assets/app.css">'
        '<script type="module" src="/assets/app.js"></script></head><body><h1>Nuxt</h1></body></html>',
        workspace_id=ws_id,
    )
    ws_repo.write_file("user-1", ".output/public/assets/app.js", "console.log('ok')", workspace_id=ws_id)

    assert studio_preview.has_build_output("user-1", ws_id) is True

    # Path-based preview rewrites root-relative /assets/... to the preview prefix
    html_bytes, media = studio_preview.read_preview_file(
        "user-1", ws_id, "index.html", path_prefix="/api/v1/studio/preview/tok123"
    )
    assert media == "text/html"
    html = html_bytes.decode("utf-8")
    assert 'href="/api/v1/studio/preview/tok123/assets/app.css"' in html
    assert 'src="/api/v1/studio/preview/tok123/assets/app.js"' in html

    # Subdomain preview (empty path_prefix) keeps root-relative paths untouched
    sub_bytes, _ = studio_preview.read_preview_file("user-1", ws_id, "index.html", path_prefix="")
    assert 'src="/assets/app.js"' in sub_bytes.decode("utf-8")

    # SPA route fallback serves index.html for extensionless paths like /dashboard/settings
    spa_bytes, spa_media = studio_preview.read_preview_file("user-1", ws_id, "dashboard/settings")
    assert spa_media == "text/html"
    assert "Nuxt" in spa_bytes.decode("utf-8")


def test_detect_build_command_supports_multiple_scripts(studio_env):
    _, _ = studio_env
    project = studio_repo.create_studio_project("user-1", "Nuxt Site", stack="nuxt")
    ws_id = project["id"]
    ws_repo.write_file(
        "user-1",
        "package.json",
        json.dumps({"name": "nuxt-site", "scripts": {"generate": "nuxt generate"}}),
        workspace_id=ws_id,
    )
    assert studio_preview.needs_build("user-1", ws_id) is True
    assert studio_commands.detect_build_command("user-1", ws_id) == "npm install && npm run generate"


def test_publish_subdomain_lifecycle_and_conflict(studio_env):
    db, _ = studio_env
    p1 = studio_repo.create_studio_project("user-1", "Hello Me", stack="html")
    ws_repo.write_file("user-1", "index.html", "<h1>Hello Me</h1>", workspace_id=p1["id"])

    p2 = studio_repo.create_studio_project("user-2", "Other Site", stack="html")
    ws_repo.write_file("user-2", "index.html", "<h1>Other</h1>", workspace_id=p2["id"])

    # Reserved slug rejected
    with pytest.raises(ValueError, match="reserved"):
        studio_publish.validate_slug("api")

    # Publish p1
    info = studio_publish.publish_project(db, "user-1", p1["id"], "hello-me")
    assert info["published"] is True
    assert info["slug"] == "hello-me"
    assert info["subdomain_url"] == "https://hello-me.sites.stride.test/"
    assert info["url"] == "https://hello-me.sites.stride.test/"

    # Serve published file publicly
    data, media = studio_publish.read_published_file(db, "hello-me", "")
    assert media == "text/html"
    assert b"Hello Me" in data

    # Another user cannot steal the same subdomain
    with pytest.raises(studio_publish.SlugConflictError):
        studio_publish.publish_project(db, "user-2", p2["id"], "hello-me")

    # Unpublish releases the slug
    res = studio_publish.unpublish_project(db, "user-1", p1["id"])
    assert res["ok"] is True
    with pytest.raises(FileNotFoundError):
        studio_publish.read_published_file(db, "hello-me", "")

    # Now user-2 can claim it
    info2 = studio_publish.publish_project(db, "user-2", p2["id"], "hello-me")
    assert info2["slug"] == "hello-me"
