"""Studio subdomain publishing service — single responsibility: publish, unpublish & serve sites."""

import re
from datetime import datetime, timezone

from sqlalchemy.exc import IntegrityError

from app.core.cache import cache_delete, cache_get, cache_set
from app.core.config import settings
from app.db import SqlClient
from app.repositories import studio as studio_repo
from app.repositories import studio_publications as pub_repo
from app.services.studio import commands as studio_commands
from app.services.studio import preview as studio_preview
from app.services.studio.constants import RESERVED_SUBDOMAINS, studio_publish_domain

_SLUG_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]{1,46}[a-z0-9])?$")


class SlugConflictError(ValueError):
    """Raised when a requested subdomain slug is already taken by another project."""


class PublishBuildError(ValueError):
    """Raised when auto-building a project before publishing fails."""


def normalize_slug(raw: str) -> str:
    """Turn a project name or user input into a DNS-safe lowercase subdomain label."""
    cleaned = re.sub(r"[^a-z0-9]+", "-", (raw or "").strip().lower()).strip("-")
    cleaned = re.sub(r"-{2,}", "-", cleaned)
    return cleaned[:48].rstrip("-")


def validate_slug(raw: str) -> str:
    """Validate and return a clean subdomain slug, or raise ValueError."""
    slug = normalize_slug(raw)
    if len(slug) < 3:
        raise ValueError("Subdomain must be at least 3 characters (letters, numbers, hyphens).")
    if not _SLUG_RE.match(slug):
        raise ValueError("Subdomain must start and end with a letter or number, using only a-z, 0-9, and hyphens.")
    if slug in RESERVED_SUBDOMAINS:
        raise ValueError(f"Subdomain '{slug}' is reserved. Choose another name.")
    return slug


def suggest_slug(project_name: str, workspace_id: str) -> str:
    """Build a friendly default subdomain slug from the project name."""
    candidate = normalize_slug(project_name)
    if len(candidate) >= 3 and candidate not in RESERVED_SUBDOMAINS and _SLUG_RE.match(candidate):
        return candidate
    suffix = re.sub(r"[^a-z0-9]", "", workspace_id.lower())[:6] or "site"
    base = candidate or "site"
    return f"{base}-{suffix}"[:48].rstrip("-")


def build_site_urls(slug: str) -> dict[str, str | None]:
    """Return the primary URL, optional subdomain URL, and API path fallback URL for a slug."""
    domain = studio_publish_domain()
    fallback_url = f"{settings.api_v1_prefix}/studio/sites/{slug}/"
    subdomain_url = f"https://{slug}.{domain}/" if domain else None
    return {
        "url": subdomain_url or fallback_url,
        "subdomain_url": subdomain_url,
        "fallback_url": fallback_url,
        "publish_domain": domain,
    }


def get_publish_status(database: SqlClient, user_id: str, workspace_id: str) -> dict:
    """Return current publish state, suggested slug, and configured publish domain."""
    project = studio_repo.get_studio_project(user_id, workspace_id)
    row = pub_repo.get_by_workspace(database, user_id, workspace_id)
    domain = studio_publish_domain()
    suggested = suggest_slug(project["name"], workspace_id)
    if not row:
        return {
            "published": False,
            "slug": None,
            "suggested_slug": suggested,
            "url": None,
            "subdomain_url": None,
            "fallback_url": None,
            "publish_domain": domain,
            "published_at": None,
        }
    urls = build_site_urls(row["slug"])
    return {
        "published": True,
        "slug": row["slug"],
        "suggested_slug": suggested,
        "published_at": row["published_at"],
        **urls,
    }


def publish_project(
    database: SqlClient,
    user_id: str,
    workspace_id: str,
    slug: str | None = None,
) -> dict:
    """Build (if needed) and publish a Studio project to a public subdomain."""
    project = studio_repo.get_studio_project(user_id, workspace_id)
    existing = pub_repo.get_by_workspace(database, user_id, workspace_id)

    if slug and slug.strip():
        clean_slug = validate_slug(slug)
    elif existing:
        clean_slug = existing["slug"]
    else:
        clean_slug = validate_slug(suggest_slug(project["name"], workspace_id))

    taken = pub_repo.get_by_slug(database, clean_slug)
    if taken and not (taken["user_id"] == user_id and taken["workspace_id"] == workspace_id):
        raise SlugConflictError(f"Subdomain '{clean_slug}' is already taken. Try another name.")

    if studio_preview.needs_build(user_id, workspace_id):
        if not studio_commands.can_build():
            raise PublishBuildError(
                "This project requires a build step (npm run build), but builds are disabled or Node.js is not installed on this server."
            )
        build_result = studio_commands.auto_build_project(user_id, workspace_id)
        if build_result.get("exit_code", 0) != 0:
            detail = (build_result.get("stderr") or build_result.get("stdout") or "Build failed.").strip()
            raise PublishBuildError(f"Build failed before publish: {detail[:600]}")

    if not studio_preview.has_build_output(user_id, workspace_id):
        raise ValueError("Nothing to publish yet. Create an index.html or build your app first.")

    try:
        row = pub_repo.upsert_publication(database, user_id, workspace_id, clean_slug, project["name"])
    except IntegrityError as error:
        raise SlugConflictError(f"Subdomain '{clean_slug}' is already taken. Try another name.") from error
    cache_delete(f"studio:pub:{clean_slug}")
    if existing and existing["slug"] != clean_slug:
        cache_delete(f"studio:pub:{existing['slug']}")

    urls = build_site_urls(row["slug"])
    studio_repo.update_studio_project(
        user_id,
        workspace_id,
        {
            "build_status": "ready",
            "published_slug": row["slug"],
            "published_url": urls["url"],
            "last_activity": {
                "type": "published",
                "label": f"Published to {row['slug']}",
                "occurred_at": datetime.now(timezone.utc).isoformat(),
            },
        },
    )
    return {
        "published": True,
        "slug": row["slug"],
        "suggested_slug": suggest_slug(project["name"], workspace_id),
        "published_at": row["published_at"],
        **urls,
    }


def unpublish_project(database: SqlClient, user_id: str, workspace_id: str) -> dict:
    """Take a published Studio site offline."""
    studio_repo.get_studio_project(user_id, workspace_id)
    existing = pub_repo.get_by_workspace(database, user_id, workspace_id)
    removed = pub_repo.delete_by_workspace(database, user_id, workspace_id)
    if existing:
        cache_delete(f"studio:pub:{existing['slug']}")
    studio_repo.update_studio_project(
        user_id,
        workspace_id,
        {
            "published_slug": "",
            "published_url": "",
            "last_activity": {
                "type": "unpublished",
                "label": "Site unpublished",
                "occurred_at": datetime.now(timezone.utc).isoformat(),
            },
        },
    )
    return {"ok": True, "detail": "Site unpublished." if removed else "Site was not published."}


def read_published_file(
    database: SqlClient,
    slug: str,
    file_path: str,
    *,
    path_prefix: str = "",
) -> tuple[bytes, str]:
    """Resolve a published subdomain slug and return (bytes, media_type)."""
    clean_slug = normalize_slug(slug)
    cache_key = f"studio:pub:{clean_slug}"
    row = cache_get(cache_key)
    if row is None:
        row = pub_repo.get_by_slug(database, clean_slug)
        if not row:
            raise FileNotFoundError(f"Published site '{slug}' not found.")
        cache_set(cache_key, {"user_id": row["user_id"], "workspace_id": row["workspace_id"]}, ttl=120)
    return studio_preview.read_preview_file(
        row["user_id"],
        row["workspace_id"],
        file_path,
        path_prefix=path_prefix,
        inject_page_storage=bool(path_prefix),
    )
