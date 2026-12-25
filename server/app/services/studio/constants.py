"""Studio service constants — single responsibility: limits, allowlists, preview config."""

from app.core.config import settings

# Commands Eve/the user may run inside a Studio workspace (argv[0] basename).
ALLOWED_COMMAND_BASENAMES = frozenset(
    {
        "npm",
        "npx",
        "pnpm",
        "yarn",
        "node",
        "git",
        "python",
        "python3",
        "pip",
        "pip3",
    }
)

DEFAULT_COMMAND_TIMEOUT_SECONDS = 300
MAX_COMMAND_TIMEOUT_SECONDS = 600

# Batch file writes per request (mirrors workspace-files sync cap for e2-micro).
MAX_BATCH_FILES = 50
MAX_BATCH_TOTAL_BYTES = 10 * 1024 * 1024
MAX_FILE_CONTENT_BYTES = 2 * 1024 * 1024

# Signed preview tokens stay valid for one week; regenerate on demand.
PREVIEW_TOKEN_MAX_AGE_SECONDS = 7 * 24 * 3600
PREVIEW_TOKEN_SALT = "studio-preview"

GIT_AUTHOR_NAME = "Stride Studio"
GIT_AUTHOR_EMAIL = "studio@stride.susindran.in"

# Build output directories checked in order when serving previews & published sites.
PREVIEW_BUILD_DIRS = (
    "dist",
    "build",
    "out",
    ".output/public",
    "frontend/dist",
    "client/dist",
    "web/dist",
    "_site",
    "site",
    "public",
)
PREVIEW_ENTRY_FILE = "index.html"

RESERVED_SUBDOMAINS = frozenset(
    {
        "admin",
        "api",
        "app",
        "auth",
        "blog",
        "build",
        "cdn",
        "dashboard",
        "dev",
        "docs",
        "eve",
        "ftp",
        "help",
        "localhost",
        "mail",
        "ns1",
        "ns2",
        "preview",
        "root",
        "sites",
        "smtp",
        "staging",
        "static",
        "status",
        "stride",
        "studio",
        "support",
        "test",
        "www",
    }
)


def studio_preview_domain() -> str:
    """Optional wildcard domain for {token}.build previews (empty = path URLs only)."""
    return (getattr(settings, "studio_preview_domain", "") or "").strip().rstrip("/")


def studio_publish_domain() -> str:
    """Optional wildcard domain for {slug}.<domain> published sites."""
    explicit = (getattr(settings, "studio_publish_domain", "") or "").strip().rstrip("/")
    return explicit or studio_preview_domain()
