"""SQL handlers for the 'users/{user_id}/devices' collection."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.sql.query import SqlSnapshot
from app.models import DeviceToken

if TYPE_CHECKING:
    from app.db.sql.query import SqlQuery


def device_to_dict(device: DeviceToken) -> dict[str, Any]:
    """Serialize DeviceToken model to snapshot dictionary."""
    return {
        "id": device.id,
        "token": device.token,
        "device_name": device.device_name,
        "created_at": device.created_at.isoformat() if device.created_at else "",
        "updated_at": device.updated_at.isoformat() if device.updated_at else "",
    }


def get_device_doc(session: Session, user_id: str, doc_id: str) -> SqlSnapshot:
    """Fetch device token document by user ID and document ID."""
    device = session.get(DeviceToken, doc_id)
    if not device or device.user_id != user_id:
        return SqlSnapshot(doc_id, None, exists=False)
    return SqlSnapshot(doc_id, device_to_dict(device))


def set_device_doc(
    session: Session,
    user_id: str,
    doc_id: str,
    data: dict[str, Any],
    merge: bool = False,
) -> None:
    """Create or update a device token document."""
    device = session.get(DeviceToken, doc_id)
    if not device:
        device = DeviceToken(
            id=doc_id,
            user_id=user_id,
            token=data.get("token", ""),
            device_name=data.get("device_name") or "Unknown Device",
        )
        session.add(device)
    else:
        if device.user_id != user_id:
            raise PermissionError("Not owner")
        if "token" in data and data["token"]:
            device.token = data["token"]
        if "device_name" in data and data["device_name"]:
            device.device_name = data["device_name"]
    session.commit()


def delete_device_doc(session: Session, doc_id: str, user_id: str | None = None) -> None:
    """Delete a device token document by ID."""
    device = session.get(DeviceToken, doc_id)
    if not device:
        return
    if user_id is not None and device.user_id != user_id:
        return
    session.delete(device)
    session.commit()


def query_devices(session: Session, user_id: str, query: SqlQuery) -> list[SqlSnapshot]:
    """Execute query on the user's registered device tokens."""
    stmt = select(DeviceToken).where(DeviceToken.user_id == user_id)
    if query._limit:
        stmt = stmt.limit(query._limit)
    devices = session.scalars(stmt).all()
    return [SqlSnapshot(d.id, device_to_dict(d)) for d in devices]
