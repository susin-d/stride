"""Install custom Eve skills from SKILL.md markdown content or a public URL."""

from __future__ import annotations

import re
from typing import Any

from app.core.public_http import HttpRequestError, create_public_client
from app.db import SqlClient
from app.services.eve import skills as eve_skills

_MAX_SKILL_BYTES = 100_000
_FRONTMATTER_RE = re.compile(r"^---\s*\r?\n(.*?)\r?\n---\s*(?:\r?\n|$)", re.DOTALL)


def _slugify_command(raw: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", raw.lower()).strip("-")
    slug = re.sub(r"-{2,}", "-", slug)
    return (slug or "custom-skill")[:40].strip("-") or "custom-skill"


def _parse_frontmatter(block: str) -> dict[str, str]:
    parsed: dict[str, str] = {}
    for line in block.splitlines():
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        k = key.strip().lower()
        v = value.strip().strip('"').strip("'")
        if k in ("name", "command", "description") and v:
            parsed[k] = v
    return parsed


def parse_skill_markdown(raw_text: str, *, fallback_name: str | None = None) -> dict[str, str]:
    """Parse standard SKILL.md (YAML frontmatter + markdown body) into EveSkillCreate fields."""
    text = (raw_text or "").strip()
    if not text:
        raise eve_skills.SkillError("Skill file is empty.")

    meta: dict[str, str] = {}
    body = text
    match = _FRONTMATTER_RE.match(text)
    if match:
        meta = _parse_frontmatter(match.group(1))
        body = text[match.end():].strip()

    if not body:
        raise eve_skills.SkillError("Skill instructions body is empty.")

    # Derive title from frontmatter -> first markdown heading -> fallback filename -> default
    name = meta.get("name", "").strip()
    if not name:
        heading = re.search(r"^#\s+(.+)$", body, re.MULTILINE)
        if heading:
            name = heading.group(1).strip()
        elif fallback_name:
            name = re.sub(r"\.(md|markdown|txt)$", "", fallback_name, flags=re.IGNORECASE).strip()
        else:
            name = "Custom skill"

    command = _slugify_command(meta.get("command") or name)
    description = (meta.get("description") or "").strip()[:300]
    instructions = body[:8000]
    return {
        "name": name[:80],
        "command": command,
        "description": description,
        "instructions": instructions,
    }


def fetch_skill_from_url(url: str) -> tuple[str, str]:
    """Safely fetch a public SKILL.md file over HTTP(S) with SSRF and size protections."""
    cleaned = url.strip()
    if not cleaned.startswith(("http://", "https://")):
        raise eve_skills.SkillError("Skill URL must start with http:// or https://.")
    try:
        with create_public_client(timeout=15.0) as client:
            response = client.get(cleaned)
    except HttpRequestError as error:
        raise eve_skills.SkillError(str(error)) from error
    except Exception as error:
        raise eve_skills.SkillError(f"Could not download skill: {error}") from error

    if response.status_code >= 400:
        raise eve_skills.SkillError(f"Skill URL returned HTTP {response.status_code}.")
    if len(response.content) > _MAX_SKILL_BYTES:
        raise eve_skills.SkillError("Skill file is too large (max 100 KB).")
    filename = cleaned.rstrip("/").rsplit("/", 1)[-1]
    return response.text, filename


def install_skill(
    database: SqlClient,
    user_id: str,
    *,
    content: str | None = None,
    url: str | None = None,
    filename: str | None = None,
    command_override: str | None = None,
) -> dict[str, Any]:
    if url:
        raw_text, url_name = fetch_skill_from_url(url)
        fallback = filename or (None if url_name.lower() == "skill.md" else url_name)
    elif content:
        raw_text = content
        fallback = None if (filename or "").lower() == "skill.md" else filename
    else:
        raise eve_skills.SkillError("Provide either skill markdown content or a URL.")

    parsed = parse_skill_markdown(raw_text, fallback_name=fallback)
    if command_override:
        parsed["command"] = _slugify_command(command_override)
    return eve_skills.create_skill(database, user_id, parsed)
