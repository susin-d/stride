"""Interactive browser automation service for Eve tools, backed by headless Playwright.

One shared Chromium instance is launched lazily; each Eve user gets one page
that persists across tool calls so navigate → click → type → extract flows work.
Playwright is imported lazily so the server still boots without it installed.
"""

import logging

from app.core.public_http import HttpRequestError
from app.core.public_proxy import start_public_proxy
from app.services.http_requests import assert_public_url

logger = logging.getLogger(__name__)

DEFAULT_TIMEOUT_MS = 15000
NAVIGATION_TIMEOUT_MS = 30000
EXTRACT_MAX_CHARS = 12000

_pages: dict[str, object] = {}
_playwright = None
_browser = None
_proxy_url: str | None = None
# Web pages can open direct connections for calls, which would go past the proxy
_BROWSER_ARGS = ["--force-webrtc-ip-handling-policy=disable_non_proxied_udp"]


class BrowserAutomationError(RuntimeError):
    """Raised when Playwright is unavailable or a browser action fails."""


def _ensure_browser():
    global _playwright, _browser, _proxy_url
    if _browser and _browser.is_connected():
        return _browser
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise BrowserAutomationError(
            "Playwright is not installed on the server. Run `pip install playwright && playwright install chromium`."
        ) from exc
    try:
        _proxy_url = _proxy_url or start_public_proxy()
        _playwright = sync_playwright().start()
        # Without this bypass rule Chromium would contact addresses of this computer directly
        proxy = {"server": _proxy_url, "bypass": "<-loopback>"}
        _browser = _playwright.chromium.launch(headless=True, proxy=proxy, args=_BROWSER_ARGS)
    except Exception as exc:
        raise BrowserAutomationError(f"Could not launch headless Chromium: {exc}") from exc
    return _browser


def _only_public(route) -> None:
    """Redirects, links and scripts of a page must not reach the server's own network either.

    This gives a clear refusal early. The proxy is what a changed DNS answer cannot get around.
    """
    url = route.request.url
    try:
        if url.startswith(("http:", "https:")):
            assert_public_url(url)
    except HttpRequestError:
        route.abort("blockedbyclient")
        return
    route.continue_()


def _get_page(user_id: str):
    page = _pages.get(user_id)
    if page and not page.is_closed():
        return page
    page = _ensure_browser().new_page()
    page.set_default_timeout(DEFAULT_TIMEOUT_MS)
    page.route("**/*", _only_public)
    _pages[user_id] = page
    return page


def close_user_page(user_id: str) -> None:
    page = _pages.pop(user_id, None)
    if page and not page.is_closed():
        page.close()


def browser_navigate(user_id: str, url: str) -> dict:
    # Block SSRF to private ranges / metadata before navigating
    try:
        assert_public_url(url)
    except HttpRequestError as exc:
        raise BrowserAutomationError(str(exc)) from exc
    page = _get_page(user_id)
    try:
        response = page.goto(url, timeout=NAVIGATION_TIMEOUT_MS, wait_until="domcontentloaded")
    except Exception as exc:
        raise BrowserAutomationError(f"Navigation to {url} failed: {exc}") from exc
    status = response.status if response else None
    title = page.title()
    return {"url": page.url, "status": status, "title": title}


def browser_click(user_id: str, selector: str) -> dict:
    page = _get_page(user_id)
    try:
        page.click(selector, timeout=DEFAULT_TIMEOUT_MS)
    except Exception as exc:
        raise BrowserAutomationError(f"Click on '{selector}' failed: {exc}") from exc
    return {"clicked": selector, "url": page.url, "title": page.title()}


def browser_type(user_id: str, selector: str, text: str, submit: bool = False) -> dict:
    page = _get_page(user_id)
    try:
        page.fill(selector, text, timeout=DEFAULT_TIMEOUT_MS)
        if submit:
            page.press(selector, "Enter")
            page.wait_for_load_state("domcontentloaded", timeout=NAVIGATION_TIMEOUT_MS)
    except Exception as exc:
        raise BrowserAutomationError(f"Typing into '{selector}' failed: {exc}") from exc
    return {"typed": selector, "url": page.url, "title": page.title()}


def browser_extract_text(user_id: str, selector: str | None = None) -> dict:
    page = _get_page(user_id)
    try:
        if selector:
            content = page.inner_text(selector, timeout=DEFAULT_TIMEOUT_MS)
        else:
            content = page.inner_text("body", timeout=DEFAULT_TIMEOUT_MS)
    except Exception as exc:
        raise BrowserAutomationError(f"Text extraction failed: {exc}") from exc
    truncated = len(content) > EXTRACT_MAX_CHARS
    return {
        "url": page.url,
        "title": page.title(),
        "text": content[:EXTRACT_MAX_CHARS],
        "truncated": truncated,
    }


def browser_screenshot(user_id: str, full_page: bool = False) -> bytes:
    page = _get_page(user_id)
    try:
        return page.screenshot(full_page=full_page, type="png")
    except Exception as exc:
        raise BrowserAutomationError(f"Screenshot failed: {exc}") from exc
