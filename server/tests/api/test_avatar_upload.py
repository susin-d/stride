"""Uploading an avatar model, loading it and deleting it again."""

import base64
import io
import json
import zipfile

import pytest

from app.core.cache import cache_clear
from app.repositories.settings import load_setting, save_setting
from tests.support.auth import override_settings
from tests.support.db import get_sql_client

MODEL = b"glTF-binary-model"


@pytest.fixture(autouse=True)
def storage(tmp_path):
    with override_settings(workspace_storage_path=str(tmp_path / "files")):
        yield tmp_path


def _upload(client, name, data):
    body = {"filename": name, "content_base64": base64.b64encode(data).decode()}
    return client.post("/api/v1/eve/avatar/upload", json=body)


LIVE2D = {
    "Eve/eve one.model3.json": json.dumps({"FileReferences": {"Moc": "eve.moc3", "Textures": ["tex/0.png"]}}),
    "Eve/eve.moc3": "MOC3",
    "Eve/tex/0.png": "png",
    "Eve/page.html": "<script>",
}


def _zip(files):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, content in files.items():
            archive.writestr(name, content)
    return buffer.getvalue()


def _without(name):
    return {key: value for key, value in LIVE2D.items() if key != name}


def test_an_uploaded_model_can_be_loaded_until_it_is_deleted(auth_client, client, db):
    uploaded = _upload(auth_client, "../my eve.vrm", MODEL).json()["preferences"]
    file = client.get(uploaded["modelUrl"], headers={"Authorization": ""})
    assert (file.status_code, file.content) == (200, MODEL)
    assert file.headers["content-type"] == "application/octet-stream"
    models = auth_client.get("/api/v1/eve/avatar/models").json()["models"]
    assert models[-1]["label"] == "my_eve.vrm"

    assert auth_client.delete(f"/api/v1/eve/avatar/models/{uploaded['modelId']}").status_code == 200
    assert client.get(uploaded["modelUrl"]).status_code == 404
    assert auth_client.get("/api/v1/eve/avatar/preferences").json()["preferences"]["modelUrl"] is None


def test_a_live2d_model_loads_with_its_files(auth_client, client, db):
    url = _upload(auth_client, "eve.zip", _zip(LIVE2D)).json()["preferences"]["modelUrl"]
    assert url.endswith(".zip/Eve/eve%20one.model3.json")
    assert client.get(url).json()["FileReferences"]["Moc"] == "eve.moc3"
    folder = url.rpartition("/")[0]
    texture = client.get(f"{folder}/tex/0.png")
    assert (texture.content, texture.headers["content-type"]) == (b"png", "image/png")
    for other in ("page.html", "missing.png", "..%2F..%2Fx.json"):
        assert client.get(f"{folder}/{other}").status_code == 404


def test_a_zip_uploaded_before_can_be_loaded_now(auth_client, db):
    uploaded = _upload(auth_client, "eve.zip", _zip(LIVE2D)).json()["preferences"]
    raw = load_setting(get_sql_client(), "user-1", "ui-preferences")
    old_url = uploaded["modelUrl"].partition(".zip")[0] + ".zip"
    raw["eve_avatar"]["modelUrl"] = raw["eve_avatar_uploads"][0]["url"] = old_url
    save_setting(get_sql_client(), "user-1", "ui-preferences", raw)
    cache_clear()
    preferences = auth_client.get("/api/v1/eve/avatar/preferences").json()["preferences"]
    models = auth_client.get("/api/v1/eve/avatar/models").json()["models"]
    assert preferences["modelUrl"] == models[-1]["url"] == uploaded["modelUrl"]


def test_only_avatar_files_are_served(client, db, storage):
    (storage / "files" / "user-1" / "default").mkdir(parents=True)
    (storage / "files" / "user-1" / "default" / "notes.txt").write_text("private")
    for path in ("user-1/notes.txt", "..%2Fuser-1%2Fdefault/notes.txt", "x/..%2F..%2Fuser-1%2Fdefault%2Fnotes.txt"):
        assert client.get(f"/api/v1/eve/avatar/files/{path}").status_code == 404


@pytest.mark.parametrize(
    ("name", "data", "status"),
    [
        ("a.model3.json", json.dumps({"Version": 3}).encode(), 400),  # nothing to draw without its other files
        ("a.zip", _zip(LIVE2D), 200),
        ("a.zip", _zip(_without("Eve/eve.moc3")), 400),
        ("a.zip", _zip({"eve.model3.json": "{}"}), 400),
        ("a.zip", _zip({"eve.model3.json": "{"}), 400),
        ("a.zip", _zip({"readme.txt": "{}"}), 400),
        ("a.zip", _zip(LIVE2D | {"../x": ""}), 400),
        ("a.zip", _zip(LIVE2D | {"big.png": bytes(65 * 1024 * 1024)}), 400),
        ("a.zip", b"no zip", 400),
        ("a.exe", b"x", 400),
    ],
)
def test_what_can_be_uploaded(auth_client, db, name, data, status):
    assert _upload(auth_client, name, data).status_code == status
