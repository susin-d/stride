from fastapi import APIRouter, Depends, status
from app.db import SqlClient
from app.core.dependencies import resolve_db_client
from pydantic import BaseModel, Field

from app.core.auth import get_current_user
from app.core.errors import internal, not_found
from app.repositories import devices
from app.services.notifications import send_multicast_notification, send_push_notification

router = APIRouter(prefix="/notifications")


class RegisterDeviceTokenRequest(BaseModel):
    token: str = Field(min_length=1)
    device_name: str | None = None


class SendNotificationRequest(BaseModel):
    title: str
    body: str
    data: dict[str, str] | None = None
    target_device_token: str | None = None


@router.post("/device-token", status_code=status.HTTP_201_CREATED)
def register_device_token(
    payload: RegisterDeviceTokenRequest,
    user: dict = Depends(get_current_user),
    database: SqlClient = Depends(resolve_db_client),
):
    token_id = devices.register_device(database, user["uid"], payload.token, payload.device_name)
    return {"message": "Device token registered successfully.", "token_id": token_id}


@router.delete("/device-token/{token_id}", status_code=status.HTTP_204_NO_CONTENT)
def unregister_device_token(
    token_id: str,
    user: dict = Depends(get_current_user),
    database: SqlClient = Depends(resolve_db_client),
):
    devices.remove_device(database, user["uid"], token_id)


@router.get("/devices")
def get_registered_devices(
    user: dict = Depends(get_current_user),
    database: SqlClient = Depends(resolve_db_client),
):
    return {
        "devices": [
            {
                "token_id": device["id"],
                "device_name": device["device_name"],
                "token_preview": device["token"][:10] + "...",
            }
            for device in devices.list_devices(database, user["uid"])
        ]
    }


@router.post("/send")
def send_notification_to_user(
    payload: SendNotificationRequest,
    user: dict = Depends(get_current_user),
    database: SqlClient = Depends(resolve_db_client),
):
    if payload.target_device_token:
        try:
            msg_id = send_push_notification(
                device_token=payload.target_device_token,
                title=payload.title,
                body=payload.body,
                data=payload.data,
            )
            return {"status": "sent", "message_id": msg_id}
        except Exception as exc:
            raise internal(f"Failed to send push notification: {exc}") from None

    registered = devices.list_devices(database, user["uid"])
    tokens = [device["token"] for device in registered if device["token"]]

    if not tokens:
        raise not_found("No registered device tokens found for this user.")

    try:
        res = send_multicast_notification(
            device_tokens=tokens,
            title=payload.title,
            body=payload.body,
            data=payload.data,
        )
        pruned = 0
        invalid_tokens = res.get("invalid_tokens") or []
        if invalid_tokens:
            for device in registered:
                if device["token"] in invalid_tokens:
                    devices.remove_device(database, user["uid"], device["id"])
                    pruned += 1
        return {
            "status": "multicast_sent",
            "result": {k: v for k, v in res.items() if k != "invalid_tokens"},
            "pruned_invalid_tokens": pruned,
        }
    except Exception as exc:
        raise internal(f"Failed to send multicast notification: {exc}") from None
