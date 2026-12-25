"""Eve link tool definitions - single responsibility: how records belong together."""

from typing import Any

from app.repositories.record_links import LINKABLE_KINDS
from app.services.prompts import LINK_DESCRIPTIONS as D

_RESOURCE = {"type": "string", "enum": list(LINKABLE_KINDS)}
_RECORD_ID = {"type": "string", "minLength": 1}
_RECORD = {"resource": _RESOURCE, "record_id": _RECORD_ID}
_PAIR = {**_RECORD, "other_resource": _RESOURCE, "other_record_id": _RECORD_ID}


def _tool(name: str, properties: dict[str, Any]) -> dict[str, Any]:
    return {
        "type": "function",
        "name": name,
        "description": D[name],
        "parameters": {
            "type": "object",
            "properties": properties,
            "required": list(properties),
            "additionalProperties": False,
        },
        "strict": True,
    }


LINK_TOOLS = [
    _tool("list_linked_records", _RECORD),
    _tool("link_records", _PAIR),
    _tool("unlink_records", _PAIR),
]
