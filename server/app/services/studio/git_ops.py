"""Studio git operations — single responsibility: local git init/status/commit/remote/push."""

import base64
import os
import subprocess

from app.services.studio.constants import GIT_AUTHOR_EMAIL, GIT_AUTHOR_NAME
from app.services.studio.templates import ensure_gitignore
from app.repositories.workspace_files import workspace_root

_GIT_TIMEOUT = 60


class GitUnavailableError(RuntimeError):
    """Raised when the git binary is missing or a git operation fails."""


# A repository can name programs for git to run. The user decides what is in it, so those stay off.
_SAFE_OPTIONS = ("-c", f"core.hooksPath={os.devnull}", "-c", "core.fsmonitor=false")
_ENV_NAMES = ("PATH", "HOME", "LANG", "TMPDIR", "SYSTEMROOT", "USERPROFILE")


def _git_env(token: str | None) -> dict[str, str]:
    """The server's own variables stay out. A token goes in here, so that no process list or file shows it."""
    env = {name: os.environ[name] for name in _ENV_NAMES if name in os.environ}
    env["GIT_TERMINAL_PROMPT"] = "0"
    if token:
        login = base64.b64encode(f"x-access-token:{token}".encode()).decode()
        env |= {
            "GIT_CONFIG_COUNT": "1",
            "GIT_CONFIG_KEY_0": "http.https://github.com/.extraheader",
            "GIT_CONFIG_VALUE_0": f"Authorization: Basic {login}",
        }
    return env


def _run_git(
    user_id: str, workspace_id: str, *args: str, check: bool = True, token: str | None = None
) -> subprocess.CompletedProcess:
    root = workspace_root(user_id, workspace_id)
    try:
        result = subprocess.run(
            ["git", *_SAFE_OPTIONS, *args],
            cwd=root,
            env=_git_env(token),
            capture_output=True,
            text=True,
            timeout=_GIT_TIMEOUT,
        )
    except FileNotFoundError as error:
        raise GitUnavailableError("git is not installed on the server.") from error
    except subprocess.TimeoutExpired as error:
        raise GitUnavailableError(f"git {args[0]} timed out.") from error
    if check and result.returncode != 0:
        detail = (result.stderr or result.stdout or "").strip()
        raise GitUnavailableError(f"git {args[0]} failed: {detail[:300]}")
    return result


def is_available() -> bool:
    try:
        subprocess.run(["git", "--version"], capture_output=True, timeout=10)
        return True
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return False


def ensure_initialized(user_id: str, workspace_id: str) -> bool:
    """Init repo + identity + main branch + .gitignore. Returns True when initialized."""
    if not is_available():
        return False
    _run_git(user_id, workspace_id, "init", "-b", "main", check=False)
    _run_git(
        user_id,
        workspace_id,
        "config",
        "user.name",
        GIT_AUTHOR_NAME,
        check=False,
    )
    _run_git(
        user_id,
        workspace_id,
        "config",
        "user.email",
        GIT_AUTHOR_EMAIL,
        check=False,
    )
    ensure_gitignore(user_id, workspace_id)
    return True


def status(user_id: str, workspace_id: str) -> dict:
    """Porcelain status summary: branch, changed files, remote."""
    root = workspace_root(user_id, workspace_id)
    initialized = os.path.isdir(os.path.join(root, ".git"))
    if not initialized:
        return {"initialized": False, "branch": None, "changed_files": [], "ahead": 0, "remote_url": None}

    branch = None
    branch_result = _run_git(user_id, workspace_id, "rev-parse", "--abbrev-ref", "HEAD", check=False)
    if branch_result.returncode == 0:
        branch = branch_result.stdout.strip() or None

    changed = []
    status_result = _run_git(user_id, workspace_id, "status", "--porcelain", check=False)
    if status_result.returncode == 0:
        changed = [line[3:].strip() for line in status_result.stdout.splitlines() if line.strip()]

    ahead = 0
    ahead_result = _run_git(
        user_id, workspace_id, "rev-list", "--count", "@{upstream}..HEAD", check=False
    )
    if ahead_result.returncode == 0 and ahead_result.stdout.strip().isdigit():
        ahead = int(ahead_result.stdout.strip())

    remote_url = None
    remote_result = _run_git(user_id, workspace_id, "remote", "get-url", "origin", check=False)
    if remote_result.returncode == 0:
        remote_url = remote_result.stdout.strip() or None

    return {
        "initialized": True,
        "branch": branch,
        "changed_files": changed[:100],
        "ahead": ahead,
        "remote_url": remote_url,
    }


def commit_all(user_id: str, workspace_id: str, message: str) -> dict:
    """Stage every change and commit. Returns commit summary."""
    ensure_initialized(user_id, workspace_id)
    _run_git(user_id, workspace_id, "add", "-A")
    result = _run_git(user_id, workspace_id, "commit", "-m", message, check=False)
    if result.returncode == 0:
        return {"committed": True, "detail": result.stdout.strip()[:200]}
    if "nothing to commit" in (result.stdout or ""):
        return {"committed": False, "detail": "Nothing to commit — working tree clean."}
    raise GitUnavailableError(f"git commit failed: {(result.stderr or '').strip()[:300]}")


def set_remote(user_id: str, workspace_id: str, repo_url: str) -> None:
    """Point origin at the given repository URL."""
    existing = _run_git(user_id, workspace_id, "remote", "get-url", "origin", check=False)
    if existing.returncode == 0:
        _run_git(user_id, workspace_id, "remote", "set-url", "origin", repo_url)
    else:
        _run_git(user_id, workspace_id, "remote", "add", "origin", repo_url)


def push(user_id: str, workspace_id: str, token: str | None = None) -> dict:
    """Push current branch to origin, logged in to GitHub with the OAuth token when given."""
    remote_result = _run_git(user_id, workspace_id, "remote", "get-url", "origin", check=False)
    if remote_result.returncode != 0:
        raise GitUnavailableError("No GitHub repository connected for this project.")

    result = _run_git(user_id, workspace_id, "push", "-u", "origin", "HEAD", check=False, token=token)
    if result.returncode != 0:
        detail = (result.stderr or result.stdout or "").strip()
        raise GitUnavailableError(f"git push failed: {detail[:400]}")
    return {"pushed": True, "detail": result.stdout.strip()[-200:] or "Pushed to origin."}
