"""Google Calendar data service: token helpers and calendar/event aggregation.

OAuth config, token crypto/exchange, and profile helpers live in
``app.services.oauth``; this module owns the Calendar-specific data fetching.
"""

import asyncio
from datetime import datetime, timezone
from urllib.parse import quote

from itsdangerous import URLSafeTimedSerializer

from app.core.http import create_async_client
from app.services.oauth import (
    google_oauth_state_serializer,
)


def google_state_serializer() -> URLSafeTimedSerializer:
    """Compatibility wrapper: Calendar OAuth state serializer with its default salt."""
    return google_oauth_state_serializer("stride-google-calendar-oauth")


async def google_calendar_data(access_token: str) -> dict:
    headers = {"Authorization": f"Bearer {access_token}"}
    now = datetime.now(timezone.utc)
    time_min = datetime(now.year - 1, 1, 1, tzinfo=timezone.utc).isoformat()
    time_max = datetime(now.year + 2, 12, 31, 23, 59, 59, tzinfo=timezone.utc).isoformat()

    async with create_async_client(
        base_url="https://www.googleapis.com/calendar/v3",
        headers=headers,
        timeout=30,
    ) as client:
        calendars = []
        page_token = None
        while True:
            response = await client.get(
                "/users/me/calendarList",
                params={
                    "minAccessRole": "reader",
                    "showHidden": "false",
                    **({"pageToken": page_token} if page_token else {}),
                },
            )
            response.raise_for_status()
            payload = response.json()
            calendars.extend(payload.get("items", []))
            page_token = payload.get("nextPageToken")
            if not page_token:
                break

        async def fetch_calendar_events(cal):
            cal_events = []
            page_token = None
            while True:
                response = await client.get(
                    f"/calendars/{quote(cal['id'], safe='')}/events",
                    params={
                        "timeMin": time_min,
                        "timeMax": time_max,
                        "singleEvents": "true",
                        "orderBy": "startTime",
                        "showDeleted": "false",
                        "maxResults": "2500",
                        **({"pageToken": page_token} if page_token else {}),
                    },
                )
                response.raise_for_status()
                payload = response.json()
                for event in payload.get("items", []):
                    if event.get("status") == "cancelled" or not event.get("start"):
                        continue
                    start = event["start"]
                    end = event.get("end", start)
                    cal_events.append(
                        {
                            "id": f"{cal['id']}:{event['id']}",
                            "googleEventId": event["id"],
                            "calendarId": cal["id"],
                            "calendarName": cal.get("summaryOverride")
                            or cal.get("summary", "Calendar"),
                            "calendarColor": cal.get("backgroundColor", "#4285f4"),
                            "title": event.get("summary", "(Untitled event)"),
                            "description": event.get("description", ""),
                            "location": event.get("location", ""),
                            "htmlLink": event.get("htmlLink", ""),
                            "start": start.get("dateTime") or start.get("date"),
                            "end": end.get("dateTime") or end.get("date"),
                            "allDay": "date" in start,
                        },
                    )
                page_token = payload.get("nextPageToken")
                if not page_token:
                    break
            return cal_events

        calendar_results = await asyncio.gather(
            *(fetch_calendar_events(cal) for cal in calendars),
        )
        events = [event for cal_events in calendar_results for event in cal_events]

    return {
        "calendars": [
            {
                "id": calendar["id"],
                "name": calendar.get("summaryOverride")
                or calendar.get("summary", "Calendar"),
                "color": calendar.get("backgroundColor", "#4285f4"),
                "primary": bool(calendar.get("primary")),
            }
            for calendar in calendars
        ],
        "events": events,
    }


def _event_body(
    *,
    title: str | None = None,
    description: str | None = None,
    location: str | None = None,
    start_at: str | None = None,
    end_at: str | None = None,
    all_day: bool = False,
) -> dict:
    body: dict = {}
    if title is not None:
        body["summary"] = title
    if description is not None:
        body["description"] = description
    if location is not None:
        body["location"] = location
    if start_at is not None:
        body["start"] = {"date": start_at[:10]} if all_day else {"dateTime": start_at}
    if end_at is not None:
        body["end"] = {"date": end_at[:10]} if all_day else {"dateTime": end_at}
    return body


async def create_google_calendar_event(
    access_token: str,
    *,
    title: str,
    description: str = "",
    location: str = "",
    start_at: str,
    end_at: str,
    all_day: bool = False,
    calendar_id: str = "primary",
) -> dict:
    """Create an event in Google Calendar (requires calendar.events write scope)."""
    async with create_async_client(
        base_url="https://www.googleapis.com/calendar/v3",
        headers={"Authorization": f"Bearer {access_token}"},
        timeout=20,
    ) as client:
        res = await client.post(
            f"/calendars/{quote(calendar_id, safe='')}/events",
            json=_event_body(
                title=title,
                description=description,
                location=location,
                start_at=start_at,
                end_at=end_at,
                all_day=all_day,
            ),
        )
        res.raise_for_status()
        return res.json()


async def update_google_calendar_event(
    access_token: str,
    *,
    event_id: str,
    calendar_id: str = "primary",
    title: str | None = None,
    description: str | None = None,
    location: str | None = None,
    start_at: str | None = None,
    end_at: str | None = None,
    all_day: bool = False,
) -> dict:
    """Patch an existing Google Calendar event (requires calendar.events write scope)."""
    async with create_async_client(
        base_url="https://www.googleapis.com/calendar/v3",
        headers={"Authorization": f"Bearer {access_token}"},
        timeout=20,
    ) as client:
        res = await client.patch(
            f"/calendars/{quote(calendar_id, safe='')}/events/{quote(event_id, safe='')}",
            json=_event_body(
                title=title,
                description=description,
                location=location,
                start_at=start_at,
                end_at=end_at,
                all_day=all_day,
            ),
        )
        res.raise_for_status()
        return res.json()


async def delete_google_calendar_event(
    access_token: str,
    *,
    event_id: str,
    calendar_id: str = "primary",
) -> None:
    """Delete an existing Google Calendar event (requires calendar.events write scope)."""
    async with create_async_client(
        base_url="https://www.googleapis.com/calendar/v3",
        headers={"Authorization": f"Bearer {access_token}"},
        timeout=20,
    ) as client:
        res = await client.delete(
            f"/calendars/{quote(calendar_id, safe='')}/events/{quote(event_id, safe='')}",
        )
        if res.status_code != 404:
            res.raise_for_status()
