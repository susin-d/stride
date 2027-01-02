"""Studio sandboxed command runner — single responsibility: allowlisted shell execution."""

import json
import os
import shlex
import shutil
import subprocess
import tempfile

from app.core.config import settings
from app.repositories.workspace_files import workspace_root
from app.services.studio.constants import (
    ALLOWED_COMMAND_BASENAMES,
    DEFAULT_COMMAND_TIMEOUT_SECONDS,
    MAX_COMMAND_TIMEOUT_SECONDS,
)

_OUTPUT_CAP_CHARS = 20_000
_MAX_CHAINED_COMMANDS = 8

# Shell metacharacters rejected outright: commands run without a shell, so
# these are either inert or a sign of an injection attempt — refuse both.
_FORBIDDEN_CHARS = frozenset(";|&<>\n\r`")


class CommandNotAllowedError(ValueError):
    """Raised when a command is outside the Studio allowlist."""


def _resolve_executable(base_name: str) -> str | None:
    """Resolve a command basename to its full path (handles npm.cmd on Windows)."""
    return shutil.which(base_name)


def can_build() -> bool:
    """Whether this server can install packages and build a project."""
    return settings.studio_commands_enabled and _resolve_executable("npm") is not None


def split_command_chain(command: str) -> list[str]:
    """Split a command string on ``&&`` chains into individual segments."""
    segments: list[str] = []
    buffer = ""
    index = 0
    while index < len(command):
        if command.startswith("&&", index):
            segments.append(buffer)
            buffer = ""
            index += 2
            continue
        buffer += command[index]
        index += 1
    segments.append(buffer)
    return [segment.strip() for segment in segments if segment.strip()]


def _find_unquoted_forbidden(command: str) -> list[str]:
    """Return forbidden shell metacharacters appearing outside quotes."""
    found: set[str] = set()
    quote: str | None = None
    for char in command:
        if quote:
            if char == quote:
                quote = None
            continue
        if char in ("'", '"'):
            quote = char
        elif char in _FORBIDDEN_CHARS:
            found.add(char)
    return sorted(found)


def validate_command_chain(command: str) -> list[list[str]]:
    """Validate every chained segment against the allowlist. Returns argv lists."""
    segments = split_command_chain(command)
    if not segments:
        raise CommandNotAllowedError("Empty command.")
    if len(segments) > _MAX_CHAINED_COMMANDS:
        raise CommandNotAllowedError(
            f"Command chains are limited to {_MAX_CHAINED_COMMANDS} segments."
        )

    validated: list[list[str]] = []
    for segment in segments:
        forbidden_found = _find_unquoted_forbidden(segment)
        if forbidden_found:
            raise CommandNotAllowedError(
                "Shell metacharacters not allowed: " + " ".join(forbidden_found)
            )
        try:
            tokens = shlex.split(segment)
        except ValueError as error:
            raise CommandNotAllowedError(f"Could not parse command: {error}") from error
        if not tokens:
            raise CommandNotAllowedError("Empty command segment.")
        base_name = os.path.basename(tokens[0]).lower().strip()
        if base_name not in ALLOWED_COMMAND_BASENAMES:
            raise CommandNotAllowedError(
                f"'{tokens[0]}' is not allowed. Allowed commands: "
                + ", ".join(sorted(ALLOWED_COMMAND_BASENAMES))
            )
        resolved = _resolve_executable(tokens[0])
        validated.append([resolved or tokens[0], *tokens[1:]])
    return validated


_INSTALL_SUBCOMMANDS = frozenset({"add", "ci", "i", "install", "update", "upgrade"})
_DEV_SERVER_MESSAGE = (
    "Do not start a long-running dev server in run_studio_command (it blocks until timeout). "
    "Run the build command instead (e.g. 'npm install && npm run build') — Stride Studio serves "
    "the live preview automatically."
)


def _reject_long_running_server(base: str, arguments: list[str]) -> None:
    """Block forever-running dev/static server commands that would hang until timeout."""
    lower_args = [arg.lower() for arg in arguments]
    if base in {"python", "python3"} and "http.server" in lower_args:
        raise CommandNotAllowedError(_DEV_SERVER_MESSAGE)
    if base in {"npm", "pnpm", "yarn"}:
        if lower_args[:2] in (["run", "dev"], ["run", "start"], ["run", "preview"], ["run", "serve"]):
            raise CommandNotAllowedError(_DEV_SERVER_MESSAGE)
        if lower_args[:1] in (["dev"], ["start"]):
            raise CommandNotAllowedError(_DEV_SERVER_MESSAGE)
    if base == "npx" and lower_args:
        tool = lower_args[0]
        if tool == "serve":
            raise CommandNotAllowedError(_DEV_SERVER_MESSAGE)
        if tool in {"vite", "next", "astro", "nuxt", "svelte-kit"} and (
            len(lower_args) == 1 or lower_args[1] in {"dev", "preview", "start"}
        ):
            raise CommandNotAllowedError(_DEV_SERVER_MESSAGE)


def _command_env() -> dict[str, str]:
    """Only what programs need to start: the server's own variables hold its passwords and keys."""
    tmp_dir = os.environ.get("TMPDIR") or tempfile.gettempdir()
    home_dir = os.environ.get("HOME") or os.environ.get("USERPROFILE") or tmp_dir
    env = {
        "PATH": os.environ.get("PATH", ""),
        "CI": "1",
        "NO_COLOR": "1",
        "HOME": home_dir,
        "TMPDIR": tmp_dir,
        "TEMP": tmp_dir,
        "TMP": tmp_dir,
        "LANG": os.environ.get("LANG", "C.UTF-8"),
        "NODE_ENV": "development",
        "NODE_OPTIONS": os.environ.get("NODE_OPTIONS", "--max-old-space-size=384"),
        "npm_config_cache": os.path.join(tmp_dir, "stride-npm-cache"),
        "npm_config_update_notifier": "false",
        "npm_config_fund": "false",
        "npm_config_audit": "false",
    }
    if os.name == "nt" and os.environ.get("SYSTEMROOT"):
        env["SYSTEMROOT"] = os.environ["SYSTEMROOT"]
    return env


def _restricted(argv: list[str]) -> list[str]:
    """Refuse inline code, block dev servers, and keep package managers from running install scripts."""
    program, arguments = argv[0], argv[1:]
    base = os.path.splitext(os.path.basename(program).lower())[0]
    if base in {"python", "python3", "node"} and {"-c", "-e"} & set(arguments):
        raise CommandNotAllowedError("Interpreter -c/-e execution is not allowed.")
    _reject_long_running_server(base, arguments)
    # Options come before the arguments: behind them they would go to the script or tool that is run
    if base in {"npm", "npx", "yarn"}:
        return [program, "--ignore-scripts", *arguments]
    if base == "pnpm" and arguments and arguments[0] in _INSTALL_SUBCOMMANDS:
        return [program, arguments[0], "--ignore-scripts", *arguments[1:]]
    if base in {"pip", "pip3"} and "install" in arguments:
        return [*argv, "--no-build-isolation"]
    return argv


def detect_build_command(user_id: str, workspace_id: str) -> str | None:
    """Detect the install + build command for any JS/TS framework in the workspace."""
    cwd = workspace_root(user_id, workspace_id)
    pkg_path = os.path.join(cwd, "package.json")
    if not os.path.isfile(pkg_path):
        return None
    try:
        with open(pkg_path, encoding="utf-8") as handle:
            pkg = json.load(handle)
    except (OSError, ValueError):
        return None
    scripts = pkg.get("scripts") if isinstance(pkg, dict) else None
    if not isinstance(scripts, dict):
        return None
    build_script = next(
        (name for name in ("build", "generate", "export") if scripts.get(name)),
        None,
    )
    if not build_script:
        return None

    if os.path.isfile(os.path.join(cwd, "pnpm-lock.yaml")) and _resolve_executable("pnpm"):
        pm = "pnpm"
    elif os.path.isfile(os.path.join(cwd, "yarn.lock")) and _resolve_executable("yarn"):
        pm = "yarn"
    else:
        pm = "npm"

    needs_install = not os.path.isdir(os.path.join(cwd, "node_modules"))
    run_cmd = f"{pm} run {build_script}"
    return f"{pm} install && {run_cmd}" if needs_install else run_cmd


def auto_build_project(user_id: str, workspace_id: str) -> dict:
    """Auto-detect and run the framework build command for a Studio project."""
    command = detect_build_command(user_id, workspace_id)
    if not command:
        return {
            "command": "",
            "exit_code": 0,
            "stdout": "No build step required.",
            "stderr": "",
            "timed_out": False,
        }
    return run_workspace_command(user_id, workspace_id, command, timeout_seconds=DEFAULT_COMMAND_TIMEOUT_SECONDS)


def _wrap_in_docker_sandbox(argv: list[str], cwd: str) -> list[str]:
    """Run the validated command inside an ephemeral, locked-down Docker container."""
    docker = _resolve_executable("docker")
    if not docker:
        raise CommandNotAllowedError("Docker sandbox mode is enabled, but docker is not available.")
    # Replace host-resolved absolute binary path with its container basename
    container_cmd = [os.path.basename(argv[0]), *argv[1:]]
    network = settings.studio_sandbox_network or "none"
    return [
        docker,
        "run",
        "--rm",
        "--init",
        f"--network={network}",
        f"--memory={settings.studio_sandbox_memory}",
        f"--cpus={settings.studio_sandbox_cpus}",
        "--pids-limit=128",
        "--cap-drop=ALL",
        "--security-opt=no-new-privileges",
        "-v",
        f"{os.path.abspath(cwd)}:/workspace",
        "-w",
        "/workspace",
        settings.studio_sandbox_image,
        *container_cmd,
    ]


def run_workspace_command(
    user_id: str,
    workspace_id: str,
    command: str,
    timeout_seconds: int = DEFAULT_COMMAND_TIMEOUT_SECONDS,
) -> dict:
    """Run an allowlisted command inside the studio workspace. Never uses a shell.

    Chained segments (``a && b``) run sequentially and stop at the first failure.
    When ``STUDIO_SANDBOX_MODE=docker``, each command runs in an ephemeral container.
    """
    timeout = min(max(timeout_seconds, 5), MAX_COMMAND_TIMEOUT_SECONDS)
    if not settings.studio_commands_enabled:
        raise CommandNotAllowedError("Running commands is turned off on this server.")
    chain = [_restricted(argv) for argv in validate_command_chain(command)]
    cwd = workspace_root(user_id, workspace_id)
    os.makedirs(cwd, exist_ok=True)
    use_docker = settings.studio_sandbox_mode == "docker"

    stdout_parts: list[str] = []
    stderr_parts: list[str] = []
    timed_out = False
    exit_code = 0

    for argv in chain:
        exec_argv = _wrap_in_docker_sandbox(argv, cwd) if use_docker else argv
        try:
            result = subprocess.run(
                exec_argv,
                cwd=cwd,
                capture_output=True,
                text=True,
                timeout=timeout,
                env=_command_env(),
            )
        except subprocess.TimeoutExpired as error:
            timed_out = True
            exit_code = 124
            stdout_parts.append(error.stdout or "" if isinstance(error.stdout, str) else "")
            stderr_parts.append(error.stderr or "" if isinstance(error.stderr, str) else "")
            stderr_parts.append(f"\n[Timed out after {timeout}s]")
            break
        except OSError as error:
            exit_code = 127
            stderr_parts.append(f"[Failed to start {argv[0]}: {error}]")
            break
        stdout_parts.append(result.stdout or "")
        stderr_parts.append(result.stderr or "")
        exit_code = result.returncode
        if result.returncode != 0:
            break

    return {
        "command": command,
        "exit_code": exit_code,
        "stdout": "".join(stdout_parts)[:_OUTPUT_CAP_CHARS],
        "stderr": "".join(stderr_parts)[:_OUTPUT_CAP_CHARS],
        "timed_out": timed_out,
    }
