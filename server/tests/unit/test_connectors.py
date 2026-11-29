"""Unit tests for SSRF-guarded ICS feed validation and connector helpers."""

import pytest

from app.services.connectors.ics_feed import validate_public_url


def test_validate_public_url_blocks_localhost_and_private_ips():
    with pytest.raises(ValueError):
        validate_public_url("http://localhost:8080/cal.ics")
    with pytest.raises(ValueError):
        validate_public_url("http://127.0.0.1/cal.ics")
    with pytest.raises(ValueError):
        validate_public_url("http://192.168.1.10/cal.ics")
    with pytest.raises(ValueError):
        validate_public_url("ftp://example.com/cal.ics")

    assert validate_public_url("https://calendar.example.com/feed.ics") == "https://calendar.example.com/feed.ics"
