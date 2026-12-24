"""Devices that receive a user's push notifications."""

import hashlib
from typing import Any

from app.db import SqlClient
from app.db.sql.devices import DEVICES
from app.models import DeviceToken
from app.repositories.user_rows import UserRows


def register_device(database: SqlClient, user_id: str, token: str, name: str | None) -> str:
    """Returns the id of the device. A device belongs to whoever signed in on it last."""
    device_id = hashlib.sha256(token.encode()).hexdigest()
    with database.transaction() as session:
        device = session.get(DeviceToken, device_id)
        if device is not None and device.user_id != user_id:
            device.user_id = user_id
    UserRows(database, DEVICES, user_id).save(device_id, {"token": token, "device_name": name or "Unknown Device"})
    return device_id


def list_devices(database: SqlClient, user_id: str) -> list[dict[str, Any]]:
    return UserRows(database, DEVICES, user_id).list()


def push_tokens(database: SqlClient, user_id: str) -> list[str]:
    return [device["token"] for device in list_devices(database, user_id) if device["token"]]


def remove_device(database: SqlClient, user_id: str, device_id: str) -> bool:
    return UserRows(database, DEVICES, user_id).delete(device_id)
