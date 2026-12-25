"""The tools offered over MCP: those of Eve's that make sense outside of Stride's own pages.

Left out on purpose: tools that steer the open page, and those that run commands, browse or send
requests from the server, which an MCP client can do on its own machine.
"""

import json
import logging
from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel, ValidationError

from app.db import SqlClient
from app.schemas.contact import ContactCreate
from app.schemas.document import DocumentUpsert
from app.schemas.milestone import MilestoneCreate
from app.schemas.payment import PaymentCreate
from app.schemas.todo import TodoCreate
from app.schemas.workspace import HackathonCreate, JobCreate, NotificationUpdate, ProjectCreate
from app.services.eve.dispatcher import dispatch_tool
from app.services.eve.tools import EVE_TOOLS, READ_ONLY_TOOL_NAMES
from app.services.prompts import MCP_DESCRIPTIONS
from app.services.user_time import describe_now, user_zone

logger = logging.getLogger(__name__)

LOCAL_TIME_TOOL = "get_local_time"

_EVE_TOOL_NAMES = frozenset(
    {
        "bulk_update_records",
        "create_calendar_event",
        "create_eve_schedule",
        "create_workspace",
        "create_workspace_record",
        "delete_calendar_event",
        "delete_eve_schedule",
        "delete_workspace",
        "delete_workspace_file",
        "delete_workspace_record",
        "discard_whatsapp_approval",
        "explain_record",
        "find_free_slots",
        "forget_memory",
        "link_records",
        "list_calendar_events",
        "list_eve_schedules",
        "list_linked_records",
        "list_whatsapp_chats",
        "list_workspace_files",
        "list_workspace_records",
        "list_workspaces",
        "plan_timetable",
        "read_whatsapp_messages",
        "read_workspace_file",
        "rebalance_timetable",
        "recall_memories",
        "remember_memory",
        "restore_workspace_record",
        "search_workspace",
        "search_workspace_files",
        "send_whatsapp_message",
        "unlink_records",
        "update_workspace_record",
        "workspace_insight",
        "write_workspace_file",
    }
)

# They overwrite or remove something; the other changing tools only add
_DESTRUCTIVE_TOOL_NAMES = frozenset(
    {
        "bulk_update_records",
        "delete_calendar_event",
        "delete_eve_schedule",
        "delete_workspace",
        "delete_workspace_file",
        "delete_workspace_record",
        "discard_whatsapp_approval",
        "forget_memory",
        "plan_timetable",
        "rebalance_timetable",
        "unlink_records",
        "update_workspace_record",
        "write_workspace_file",
    }
)

_RECORD_SCHEMAS: dict[str, type[BaseModel]] = {
    "todos": TodoCreate,
    "milestones": MilestoneCreate,
    "projects": ProjectCreate,
    "jobs": JobCreate,
    "hackathons": HackathonCreate,
    "documents": DocumentUpsert,
    "contacts": ContactCreate,
    "payments": PaymentCreate,
    "notifications": NotificationUpdate,
}
_CALENDAR_EVENT_FIELDS = "title*, date*, time, end_date, notes"
_TOOLS_WITH_RECORD_FIELDS = frozenset(
    {"bulk_update_records", "create_workspace_record", "update_workspace_record"}
)


class UnknownToolError(ValueError):
    """The client asked for a tool that is not offered."""


@dataclass(frozen=True)
class ToolOutcome:
    result: dict[str, Any]
    is_error: bool = False
    changed_resource: str | None = None
    workspace_id: str | None = None

    @property
    def text(self) -> str:
        return json.dumps(self.result, default=str, ensure_ascii=False)


def _record_fields() -> str:
    """Eve learns the field names from her other tools' results; other models are told."""
    lines = [
        f"{resource}: "
        + ", ".join(f"{name}*" if field.is_required() else name for name, field in schema.model_fields.items())
        for resource, schema in _RECORD_SCHEMAS.items()
    ]
    lines.append(f"calendar_events: {_CALENDAR_EVENT_FIELDS}")
    return f"{MCP_DESCRIPTIONS['record_fields']}\n" + "\n".join(lines)


def _annotations(name: str, read_only: bool) -> dict[str, Any]:
    return {
        "title": name.replace("_", " ").capitalize(),
        "readOnlyHint": read_only,
        "destructiveHint": name in _DESTRUCTIVE_TOOL_NAMES,
    }


def _describe(tool: dict[str, Any]) -> dict[str, Any]:
    name, description = tool["name"], tool["description"]
    if name in _TOOLS_WITH_RECORD_FIELDS:
        description = f"{description}\n{_record_fields()}"
    return {
        "name": name,
        "description": description,
        "inputSchema": tool["parameters"],
        "annotations": _annotations(name, name in READ_ONLY_TOOL_NAMES or name == "list_linked_records"),
    }


MCP_TOOLS: list[dict[str, Any]] = [
    {
        "name": LOCAL_TIME_TOOL,
        "description": MCP_DESCRIPTIONS[LOCAL_TIME_TOOL],
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
        "annotations": _annotations(LOCAL_TIME_TOOL, read_only=True),
    },
    *(_describe(tool) for tool in EVE_TOOLS if tool["name"] in _EVE_TOOL_NAMES),
]
_REQUIRED_ARGUMENTS = {tool["name"]: tool["inputSchema"].get("required", []) for tool in MCP_TOOLS}


def _failed(message: str) -> ToolOutcome:
    return ToolOutcome({"error": message}, is_error=True)


def call_tool(database: SqlClient, user_id: str, name: str, arguments: dict[str, Any]) -> ToolOutcome:
    """Blocking. What goes wrong inside a tool is an outcome, so that the model can correct itself."""
    if name not in _REQUIRED_ARGUMENTS:
        raise UnknownToolError(f"Unknown tool: {name}")
    if missing := [key for key in _REQUIRED_ARGUMENTS[name] if key not in arguments]:
        return _failed(f"Missing arguments: {', '.join(missing)}.")
    if name == LOCAL_TIME_TOOL:
        return ToolOutcome({"local_time": describe_now(user_zone(database, user_id))})
    # Some handlers take fields out of their arguments
    workspace_id = arguments.get("workspace_id")
    try:
        result, changed_resource, _ = dispatch_tool(database, user_id, name, arguments)
    except (KeyError, TypeError, ValueError, ValidationError) as error:
        logger.warning("MCP tool '%s' was refused: %s", name, error)
        return _failed(str(error))
    except Exception:
        logger.exception("MCP tool '%s' failed", name)
        return _failed("The tool failed because of a problem in Stride.")
    return ToolOutcome(result, "error" in result, changed_resource, workspace_id)
