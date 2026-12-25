"""Tells the user's open tabs what an MCP client changed, because no page there made the request."""

from app.core.sync import broadcast_data_change, broadcast_invalidate
from app.services import approval_events
from app.services.mcp.tools import ToolOutcome

_FILES_RESOURCE = "workspace-files"
_FILES_SCOPE = "workspace_files"


async def announce_change(user_id: str, outcome: ToolOutcome) -> None:
    if outcome.changed_resource is None:
        return
    if outcome.changed_resource == approval_events.APPROVALS_RESOURCE:
        await approval_events.announce(user_id)
    elif outcome.changed_resource == _FILES_RESOURCE:
        await broadcast_invalidate(user_id, _FILES_SCOPE, {"workspace_id": outcome.workspace_id})
    else:
        await broadcast_data_change(user_id, outcome.changed_resource, "mcp")
