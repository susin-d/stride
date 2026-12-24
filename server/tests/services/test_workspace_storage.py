"""Workspaces on disk, and running git and other programs in them."""

import os
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor

import pytest

from app.repositories import studio as studio_repo
from app.repositories import workspace_files
from app.repositories.workspace_files import paths, registry
from app.services.studio import commands, git_ops, preview
from tests.support.auth import override_settings

UID = "user-1"
needs_git = pytest.mark.skipif(shutil.which("git") is None, reason="git is not installed")


@pytest.fixture(autouse=True)
def storage(tmp_path):
    with override_settings(workspace_storage_path=str(tmp_path / "workspaces")):
        workspace_files.list_workspaces(UID)
        yield tmp_path


def _link(target, name):
    try:
        os.symlink(target, os.path.join(workspace_files.workspace_root(UID), name))
    except OSError:
        pytest.skip("this system does not allow symbolic links")


def test_links_do_not_show_files_outside(storage):
    secret = storage / "secret.html"
    secret.write_text("needle")
    _link(secret, "index.html")
    _link(storage / "missing", "broken.txt")
    assert workspace_files.list_tree(UID) == []
    assert workspace_files.search_files(UID, "needle") == []
    assert b"needle" not in preview.read_preview_file(UID, "default", "")[0]


@pytest.mark.parametrize("path", [".git/hooks/pre-commit", ".git/config", "sub/.git/config", ".GIT/config", ".git"])
def test_the_git_folder_is_closed(path):
    with pytest.raises(ValueError, match="denied"):
        workspace_files.write_file(UID, path, "x")


def test_files_that_git_uses_can_still_be_edited():
    assert workspace_files.write_file(UID, ".gitignore", "dist/") == 5
    assert workspace_files.write_file(UID, ".github/workflows/ci.yml", "on: push") == 8


def test_a_failed_write_keeps_the_old_file(monkeypatch):
    workspace_files.write_file(UID, "a.txt", "old")

    def fail(*_):
        raise OSError("disk is full")

    with monkeypatch.context() as patch:
        patch.setattr(paths.os, "replace", fail)
        with pytest.raises(OSError):
            workspace_files.write_file(UID, "a.txt", "new")
    assert workspace_files.read_file(UID, "a.txt")[0] == "old"
    assert [node["path"] for node in workspace_files.list_tree(UID)] == ["a.txt"]


def test_folders_and_files_in_the_way():
    workspace_files.write_file(UID, "folder/a.txt", "x")
    with pytest.raises(ValueError):
        workspace_files.write_file(UID, "folder", "x")
    with pytest.raises(ValueError):
        workspace_files.write_file(UID, "folder/a.txt/b.txt", "x")


def test_too_large_a_text_is_refused():
    with pytest.raises(ValueError, match="too large"):
        workspace_files.write_file(UID, "big.txt", "x" * (10 * 1024 * 1024 + 1))


def test_workspaces_created_at_the_same_time_are_all_kept():
    with ThreadPoolExecutor(8) as pool:
        list(pool.map(lambda number: workspace_files.create_workspace(UID, f"ws {number}"), range(20)))
    assert len(workspace_files.list_workspaces(UID)) == 21


def test_a_damaged_list_is_kept_for_repair():
    path = registry._registry_path(UID)
    with open(path, "w") as file:
        file.write('[{"id": "default", "na')
    assert [entry["id"] for entry in workspace_files.list_workspaces(UID)] == ["default"]
    assert any(".damaged-" in name for name in os.listdir(os.path.dirname(path)))


def test_studio_projects_share_the_list():
    project = studio_repo.create_studio_project(UID, "App")
    assert studio_repo.update_studio_project(UID, project["id"], {"stack": "react"})["stack"] == "react"
    with pytest.raises(FileNotFoundError):
        studio_repo.update_studio_project(UID, "other", {"stack": "x"})
    assert studio_repo.delete_studio_project(UID, project["id"]) is True
    assert studio_repo.delete_studio_project(UID, project["id"]) is False
    assert [entry["id"] for entry in workspace_files.list_workspaces(UID)] == ["default"]


def test_commands_can_be_turned_off():
    with override_settings(studio_commands_enabled=False), pytest.raises(commands.CommandNotAllowedError):
        commands.run_workspace_command(UID, "default", "node app.js")


def test_a_refused_command_is_a_client_error(auth_client, db):
    answer = auth_client.post("/api/v1/studio/projects/default/commands", json={"command": "rm -rf /"})
    assert answer.status_code == 400


@pytest.mark.parametrize(
    ("argv", "expected"),
    [
        (["npx", "vite", "build"], ["npx", "--ignore-scripts", "vite", "build"]),
        (["npm", "run", "x", "--", "y"], ["npm", "--ignore-scripts", "run", "x", "--", "y"]),
        (["pnpm", "install"], ["pnpm", "install", "--ignore-scripts"]),
        (["pnpm", "build"], ["pnpm", "build"]),
        (["git", "status"], ["git", "status"]),
    ],
)
def test_the_scripts_option_does_not_reach_the_tool(argv, expected):
    assert commands._restricted(argv) == expected


@needs_git
def test_git_runs_no_hooks_and_knows_no_secrets(monkeypatch, storage):
    monkeypatch.setenv("DATABASE_URL", "secret-url")
    git_ops.ensure_initialized(UID, "default")
    marker = storage / "hook-ran"
    hook = os.path.join(workspace_files.workspace_root(UID), ".git", "hooks", "pre-commit")
    with open(hook, "w", newline="\n") as file:
        file.write(f'#!/bin/sh\ntouch "{marker.as_posix()}"\n')
    os.chmod(hook, 0o755)
    workspace_files.write_file(UID, "a.txt", "x")
    assert git_ops.commit_all(UID, "default", "first")["committed"] is True
    assert not marker.exists()
    assert "DATABASE_URL" not in git_ops._git_env(None)


@needs_git
def test_the_github_token_is_not_stored(monkeypatch):
    git_ops.ensure_initialized(UID, "default")
    workspace_files.write_file(UID, "a.txt", "x")
    git_ops.commit_all(UID, "default", "first")
    git_ops.set_remote(UID, "default", "https://github.com/octo/repo.git")
    seen = []
    real_run = subprocess.run

    def run(argv, **options):
        if "push" in argv:
            seen.append((argv, options["env"]))
            return subprocess.CompletedProcess(argv, 0, "", "")
        return real_run(argv, **options)

    monkeypatch.setattr(git_ops.subprocess, "run", run)
    git_ops.push(UID, "default", "gho_secret")
    ((argv, env),) = seen
    assert "gho_secret" not in " ".join(argv)
    assert env["GIT_CONFIG_KEY_0"] == "http.https://github.com/.extraheader"
    with open(os.path.join(workspace_files.workspace_root(UID), ".git", "config")) as file:
        assert "gho_secret" not in file.read()
