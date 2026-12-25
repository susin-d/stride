"""Eve document tool definitions — single responsibility: documents and presentations."""
from app.services.prompts.artifacts import ARTIFACT_DESCRIPTIONS as D

_THEME = {"type": "string", "enum": ["paper", "ink", "forest", "clay"], "description": D["create_presentation.theme"]}
_TEXTS = {"type": "array", "items": {"type": "string"}}
_SLIDES = {
    "type": "array",
    "description": D["slides"],
    "items": {
        "type": "object",
        "properties": {
            "title": {"type": "string", "description": D["slide.title"]},
            "subtitle": {"type": "string", "description": D["slide.subtitle"]},
            "bullets": {**_TEXTS, "description": D["slide.bullets"]},
            "columns": {
                "type": "array",
                "description": D["slide.columns"],
                "items": {
                    "type": "object",
                    "properties": {"heading": {"type": "string"}, "bullets": _TEXTS},
                    "required": ["bullets"],
                },
            },
            "table": {
                "type": "object",
                "description": D["slide.table"],
                "properties": {"columns": _TEXTS, "rows": {"type": "array", "items": _TEXTS}},
                "required": ["columns", "rows"],
            },
            "quote": {"type": "string"},
            "quote_author": {"type": "string"},
            "notes": {"type": "string", "description": D["slide.notes"]},
        },
        "required": ["title"],
    },
}


def _tool(name: str, properties: dict, required: list[str]) -> dict:
    return {
        "type": "function",
        "name": name,
        "description": D[name],
        "parameters": {"type": "object", "properties": properties, "required": required, "additionalProperties": False},
        "strict": False,
    }


_SOURCES = {
    "type": "array",
    "description": D["create_document.sources"],
    "items": {
        "type": "object",
        "properties": {"title": {"type": "string"}, "url": {"type": "string"}},
        "required": ["title", "url"],
    },
}
_ID = {"type": "string", "minLength": 1}

ARTIFACT_TOOLS = [
    _tool(
        "create_document",
        {
            "title": {"type": "string", "description": D["create_document.title"]},
            "markdown": {"type": "string", "description": D["create_document.markdown"]},
            "sources": _SOURCES,
        },
        ["title", "markdown"],
    ),
    _tool(
        "create_presentation",
        {
            "title": {"type": "string", "description": D["create_presentation.title"]},
            "theme": _THEME,
            "slides": _SLIDES,
        },
        ["title", "slides"],
    ),
    _tool(
        "create_code",
        {
            "title": {"type": "string", "description": D["create_code.title"]},
            "language": {"type": "string", "description": D["create_code.language"]},
            "code": {"type": "string"},
        },
        ["title", "language", "code"],
    ),
    _tool("list_artifacts", {}, []),
    _tool("read_artifact", {"artifact_id": _ID}, ["artifact_id"]),
    _tool(
        "update_artifact",
        {
            "artifact_id": _ID,
            "title": {"type": "string"},
            "append": {"type": "boolean", "description": D["update_artifact.append"]},
            "markdown": {"type": "string", "description": D["update_artifact.markdown"]},
            "code": {"type": "string", "description": D["update_artifact.code"]},
            "sources": _SOURCES,
            "find": {"type": "string", "description": D["update_artifact.find"]},
            "slides": {**_SLIDES, "description": D["update_artifact.slides"]},
            "slide_number": {"type": "integer", "description": D["update_artifact.slide_number"]},
            "theme": _THEME,
        },
        ["artifact_id"],
    ),
]
