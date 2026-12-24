"""Arbitrary HTTP request service for Eve tools; ``core/public_http.py`` keeps it off private networks."""

from urllib.parse import urljoin, urlparse

from app.core.public_http import HttpRequestError, create_public_client, resolve_public_address

ALLOWED_METHODS = ("GET", "POST", "PUT", "PATCH", "DELETE")
MAX_RESPONSE_CHARS = 30000
REQUEST_TIMEOUT_SECONDS = 30


def assert_public_url(url: str) -> None:
    """Reject non-HTTP(S) schemes, localhost names, and private/reserved IP targets."""
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        raise HttpRequestError("Only http and https URLs are allowed.")
    hostname = parsed.hostname or ""
    if not hostname or hostname.lower() == "localhost":
        raise HttpRequestError("Requests to localhost are not allowed.")
    resolve_public_address(hostname)


def perform_request(
    method: str,
    url: str,
    body: dict | None = None,
    headers: dict[str, str] | None = None,
) -> dict:
    """Execute an outbound HTTP request and return a truncated JSON/text summary."""
    method = method.upper()
    if method not in ALLOWED_METHODS:
        raise HttpRequestError(f"Method must be one of {ALLOWED_METHODS}.")
    assert_public_url(url)
    try:
        with create_public_client(timeout=REQUEST_TIMEOUT_SECONDS, follow_redirects=False) as http:
            response = http.request(
                method,
                url,
                json=body if method != "GET" else None,
                headers=headers,
            )
            # Check redirect target if any
            if 300 <= response.status_code < 400:
                loc = response.headers.get("location")
                if loc:
                    assert_public_url(urljoin(url, loc))
    except HttpRequestError:
        raise
    except Exception as exc:
        raise HttpRequestError(f"Request failed: {exc}") from exc

    content_type = response.headers.get("content-type", "")
    if "application/json" in content_type:
        try:
            payload: object = response.json()
        except ValueError:
            payload = response.text[:MAX_RESPONSE_CHARS]
    else:
        payload = response.text[:MAX_RESPONSE_CHARS]
    return {
        "status_code": response.status_code,
        "content_type": content_type,
        "body": payload,
        "truncated": len(response.text) > MAX_RESPONSE_CHARS,
    }
