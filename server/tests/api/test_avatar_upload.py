"""Uploading an avatar model, loading it and deleting it again."""

import base64
import io
import json
import zipfile

import pytest

from tests.support.auth import override_settings

MODEL = b"glTF-binary-model"


@pytest.fixture(autouse=True)
def storage(tmp_path):
    with override_settings(workspace_storage_path=str(tmp_path / "files")):
        yield tmp_path


def _upload(client, name, data):
    body = {"filename": name, "content_base64": base64.b64encode(data).decode()}
    return client.post("/api/v1/eve/avatar/upload", json=body)


def _zip(*names):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name in names:
            archive.writestr(name, "{}")
    return buffer.getvalue()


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


def test_only_avatar_files_are_served(client, db, storage):
    (storage / "files" / "user-1" / "default").mkdir(parents=True)
    (storage / "files" / "user-1" / "default" / "notes.txt").write_text("private")
    for path in ("user-1/notes.txt", "..%2Fuser-1%2Fdefault/notes.txt", "x/..%2F..%2Fuser-1%2Fdefault%2Fnotes.txt"):
        assert client.get(f"/api/v1/eve/avatar/files/{path}").status_code == 404


@pytest.mark.parametrize(
    ("name", "data", "status"),
    [
        ("a.model3.json", json.dumps({"Version": 3}).encode(), 200),
        ("a.model3.json", b"{", 400),
        ("a.zip", _zip("eve.model3.json"), 200),
        ("a.zip", _zip("readme.txt"), 400),
        ("a.zip", _zip("eve.model3.json", "../x"), 400),
        ("a.zip", b"no zip", 400),
        ("a.exe", b"x", 400),
    ],
)
def test_what_can_be_uploaded(auth_client, db, name, data, status):
    assert _upload(auth_client, name, data).status_code == status
