"""Document handlers — single responsibility: Eve's tools for documents, presentations and code files."""

from typing import Any

from app.db import SqlClient
from app.services.artifacts import store
from app.services.artifacts.editing import clean_slides, edited_content

_MAX_LISTED = 30
_CONTENT_ARGUMENTS = ("markdown", "code", "sources", "slides", "slide_number", "theme")


def _saved(artifact: dict[str, Any]) -> tuple[dict, None, None]:
    """What the model and the card in the chat need to know; the content is not repeated."""
    result: dict[str, Any] = {"artifact": {key: artifact[key] for key in ("id", "kind", "title", "version")}}
    content = artifact["content"]
    if artifact["kind"] == "presentation":
        result["slide_count"] = len(content["slides"])
    elif artifact["kind"] == "code":
        result["line_count"] = len(content["code"].splitlines())
    else:
        result["word_count"] = len(content["markdown"].split())
    return result, None, None


def handle_create_document(database: SqlClient, user_id: str, arguments: dict) -> tuple[dict, None, None]:
    content = {"markdown": arguments["markdown"], "sources": arguments.get("sources") or []}
    return _saved(store.create_artifact(database, user_id, "document", arguments["title"], content))


def handle_create_code(database: SqlClient, user_id: str, arguments: dict) -> tuple[dict, None, None]:
    content = {"language": arguments.get("language") or "text", "code": arguments["code"]}
    return _saved(store.create_artifact(database, user_id, "code", arguments["title"], content))


def handle_create_presentation(database: SqlClient, user_id: str, arguments: dict) -> tuple[dict, None, None]:
    content = {"slides": clean_slides(arguments["slides"])}
    if arguments.get("theme"):
        content["theme"] = arguments["theme"]
    return _saved(store.create_artifact(database, user_id, "presentation", arguments["title"], content))


def handle_list_artifacts(database: SqlClient, user_id: str, arguments: dict) -> tuple[dict, None, None]:
    items, _, has_more = store.list_artifacts(database, user_id, None, _MAX_LISTED)
    return {"items": items, "has_more": has_more}, None, None


def handle_read_artifact(database: SqlClient, user_id: str, arguments: dict) -> tuple[dict, None, None]:
    artifact = store.get_artifact(database, user_id, arguments["artifact_id"])
    content = artifact["content"]
    if artifact["kind"] == "presentation":
        slides = [{"slide_number": number, **slide} for number, slide in enumerate(content["slides"], start=1)]
        content = {**content, "slides": slides}
    return {"title": artifact["title"], "kind": artifact["kind"], **content}, None, None


def handle_update_artifact(database: SqlClient, user_id: str, arguments: dict) -> tuple[dict, None, None]:
    artifact = store.get_artifact(database, user_id, arguments["artifact_id"])
    append = bool(arguments.get("append"))
    content = None
    if any(arguments.get(name) is not None for name in _CONTENT_ARGUMENTS) or not arguments.get("title"):
        content = edited_content(artifact["kind"], artifact["content"], arguments, append)
    changed = store.change_artifact(
        database, user_id, artifact, title=arguments.get("title") or None, content=content, only_adds=append
    )
    return _saved(changed)
