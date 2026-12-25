"""Unit tests for custom SKILL.md parser/installer and external MCP JSON-RPC parser."""

import pytest

from app.services.eve.skill_installer import parse_skill_markdown
from app.services.eve.skills import SkillError
from app.services.mcp.client import McpClientError, _parse_rpc_body


def test_parse_skill_markdown_with_frontmatter():
    raw = """---
name: Code Reviewer
description: Audit PR diffs for security and edge cases.
---

1. Read the diff carefully.
2. Flag security issues first.
"""
    parsed = parse_skill_markdown(raw)
    assert parsed["name"] == "Code Reviewer"
    assert parsed["command"] == "code-reviewer"
    assert parsed["description"] == "Audit PR diffs for security and edge cases."
    assert "Read the diff carefully." in parsed["instructions"]


def test_parse_skill_markdown_without_frontmatter_uses_heading():
    raw = "# Release Notes Writer\n\nGroup commits by user-facing impact."
    parsed = parse_skill_markdown(raw)
    assert parsed["name"] == "Release Notes Writer"
    assert parsed["command"] == "release-notes-writer"
    assert "Group commits" in parsed["instructions"]


def test_parse_skill_markdown_rejects_empty():
    with pytest.raises(SkillError):
        parse_skill_markdown("   ")


def test_parse_rpc_body_handles_json_and_sse():
    as_json = _parse_rpc_body("application/json", '{"jsonrpc":"2.0","id":1,"result":{"tools":[]}}')
    assert as_json["result"] == {"tools": []}

    sse = "event: message\ndata: {\"jsonrpc\":\"2.0\",\"id\":2,\"result\":{\"tools\":[{\"name\":\"ping\"}]}}\n\n"
    as_sse = _parse_rpc_body("text/event-stream", sse)
    assert as_sse["result"]["tools"][0]["name"] == "ping"

    with pytest.raises(McpClientError):
        _parse_rpc_body("application/json", "not-json")
