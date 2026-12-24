"""Devices that receive push notifications."""

from __future__ import annotations

from typing import Any

from app.db.sql.table import Table
from app.models import DeviceToken


def device_to_dict(device: DeviceToken) -> dict[str, Any]:
    """Serialize DeviceToken model as a dictionary."""
    return {
        "id": device.id,
        "token": device.token,
        "device_name": device.device_name,
        "created_at": device.created_at.isoformat() if device.created_at else "",
        "updated_at": device.updated_at.isoformat() if device.updated_at else "",
    }


DEVICES = Table(
    DeviceToken,
    device_to_dict,
    writable=frozenset(
        {
            "token", "device_name",
        }
    ),
)
