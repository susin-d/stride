"""Tells the user's open tabs that something started or stopped waiting for approval."""

from app.core.whatsapp_ws_manager import whatsapp_ws_manager

# What Eve's tools report as changed, so that the page she is used from asks right away.
APPROVALS_RESOURCE = "approvals"


async def announce(user_id: str) -> None:
    await whatsapp_ws_manager.broadcast_to_user(user_id, {"type": "approvals_changed"})
