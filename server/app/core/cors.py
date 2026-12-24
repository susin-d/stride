"""CORS origin allowlist — shared to avoid circular imports between app.main and routes."""
import re

from app.core.config import settings

ALLOWED_ORIGIN_REGEX = (
    r"^https?://(localhost|127\.0\.0\.1|\[::1\])(:\d+)?$"
    r"|^capacitor://localhost$"
    r"|^tauri://localhost$"
    r"|^https://tauri\.localhost$"
    r"|^com\.stride\.app://.*$"
    r"|^app\.stride\.workspace://.*$"
    r"|^https://([a-zA-Z0-9-]+\.)*susindran\.in$"
    r"|^https://([a-zA-Z0-9-]+\.)*vercel\.app$"
)


# Anybody can publish a site there, so such an origin may call the API but is not one of ours.
_SHARED_HOSTING = re.compile(r"^https://([a-zA-Z0-9-]+\.)*vercel\.app$")


def is_trusted_origin(origin: str | None) -> bool:
    """Whether a login token may be handed to this origin.

    A preview deployment has to be listed in CORS_ORIGINS, for example ``https://stride-*.vercel.app``.
    """
    if not origin:
        return False
    if _SHARED_HOSTING.match(origin):
        return _is_configured_origin(origin)
    return is_allowed_origin(origin)


def is_allowed_origin(origin: str | None) -> bool:
    if not origin:
        return False
    return re.match(ALLOWED_ORIGIN_REGEX, origin) is not None or _is_configured_origin(origin)


def _is_configured_origin(origin: str) -> bool:
    """Entries in CORS_ORIGINS may contain ``*``, for example ``https://*.example.com``."""
    return any(
        re.fullmatch(re.escape(allowed).replace(r"\*", ".*"), origin) for allowed in settings.cors_origins
    )
