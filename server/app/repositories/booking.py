"""Repository for shareable booking links and public availability slot booking."""

from __future__ import annotations

import re
import secrets
from datetime import date, datetime, time, timedelta, timezone
from typing import Any

from sqlalchemy import delete, select

from app.core.rls import set_rls_user
from app.db import SqlClient
from app.db.sql.values import iso, utc_now
from app.models import BookingLink, Notification, TimetableBlock, User
from app.services.user_time import user_zone

_SLUG_RE = re.compile(r"[^a-z0-9-]+")


def _to_dict(link: BookingLink) -> dict[str, Any]:
    return {
        "id": link.id,
        "user_id": link.user_id,
        "slug": link.slug,
        "title": link.title,
        "description": link.description or "",
        "duration_minutes": link.duration_minutes,
        "buffer_minutes": link.buffer_minutes,
        "window_days": link.window_days,
        "enabled": bool(link.enabled),
        "created_at": iso(link.created_at),
        "updated_at": iso(link.updated_at),
    }


def _normalize_slug(raw: str | None, title: str) -> str:
    base = (raw or title or "meeting").strip().lower().replace(" ", "-")
    cleaned = _SLUG_RE.sub("", base).strip("-")[:48]
    if not cleaned:
        cleaned = "meeting"
    return cleaned if raw else f"{cleaned}-{secrets.token_hex(3)}"


def list_links(database: SqlClient, user_id: str) -> list[dict[str, Any]]:
    with database.transaction() as session:
        set_rls_user(session, user_id)
        rows = session.scalars(
            select(BookingLink)
            .where(BookingLink.user_id == user_id)
            .order_by(BookingLink.created_at.desc())
        )
        return [_to_dict(r) for r in rows]


def create_link(
    database: SqlClient,
    user_id: str,
    *,
    title: str,
    slug: str | None = None,
    description: str = "",
    duration_minutes: int = 30,
    buffer_minutes: int = 10,
    window_days: int = 14,
) -> dict[str, Any]:
    chosen_slug = _normalize_slug(slug, title)
    with database.transaction() as session:
        set_rls_user(session, user_id)
        existing = session.scalar(select(BookingLink).where(BookingLink.slug == chosen_slug))
        if existing is not None:
            raise ValueError(f"Booking slug {chosen_slug!r} is already taken.")
        row = BookingLink(
            user_id=user_id,
            slug=chosen_slug,
            title=title.strip(),
            description=description.strip(),
            duration_minutes=duration_minutes,
            buffer_minutes=buffer_minutes,
            window_days=window_days,
            enabled=True,
        )
        session.add(row)
        session.flush()
        return _to_dict(row)


def update_link(
    database: SqlClient, user_id: str, link_id: str, changes: dict[str, Any]
) -> dict[str, Any] | None:
    with database.transaction() as session:
        set_rls_user(session, user_id)
        row = session.get(BookingLink, link_id)
        if row is None or row.user_id != user_id:
            return None
        for key in ("title", "description", "duration_minutes", "buffer_minutes", "window_days", "enabled"):
            if key in changes and changes[key] is not None:
                setattr(row, key, changes[key])
        row.updated_at = utc_now()
        session.flush()
        return _to_dict(row)


def delete_link(database: SqlClient, user_id: str, link_id: str) -> bool:
    with database.transaction() as session:
        set_rls_user(session, user_id)
        res = session.execute(
            delete(BookingLink).where(BookingLink.user_id == user_id, BookingLink.id == link_id)
        )
        return (res.rowcount or 0) > 0


def get_public_link(database: SqlClient, slug: str) -> dict[str, Any] | None:
    with database.transaction() as session:
        row = session.scalar(
            select(BookingLink).where(BookingLink.slug == slug, BookingLink.enabled.is_(True))
        )
        if row is None:
            return None
        owner = session.get(User, row.user_id)
        data = _to_dict(row)
        data["host_name"] = (owner.display_name or owner.name or "Host") if owner else "Host"
        return data


def get_available_slots(database: SqlClient, slug: str, target_date: date) -> list[dict[str, str]]:
    """Compute available booking slots on ``target_date`` in the host's timezone (09:00-17:00)."""
    link = get_public_link(database, slug)
    if link is None:
        return []
    tz = user_zone(database, link["user_id"])
    now = datetime.now(timezone.utc)
    day_start = datetime.combine(target_date, time(9, 0), tzinfo=tz).astimezone(timezone.utc)
    day_end = datetime.combine(target_date, time(17, 0), tzinfo=tz).astimezone(timezone.utc)
    duration = timedelta(minutes=link["duration_minutes"])
    step = timedelta(minutes=link["duration_minutes"] + link["buffer_minutes"])

    with database.transaction() as session:
        busy_blocks = list(
            session.scalars(
                select(TimetableBlock).where(
                    TimetableBlock.user_id == link["user_id"],
                    TimetableBlock.deleted.is_(False),
                    TimetableBlock.status != "skipped",
                    TimetableBlock.start_at < day_end,
                    TimetableBlock.end_at > day_start,
                )
            )
        )

    busy_ranges: list[tuple[datetime, datetime]] = []
    for blk in busy_blocks:
        s = blk.start_at if blk.start_at.tzinfo else blk.start_at.replace(tzinfo=timezone.utc)
        e = blk.end_at if blk.end_at.tzinfo else blk.end_at.replace(tzinfo=timezone.utc)
        busy_ranges.append((s, e))

    slots: list[dict[str, str]] = []
    cursor = day_start
    while cursor + duration <= day_end:
        slot_end = cursor + duration
        if cursor >= now and not any(cursor < b_end and slot_end > b_start for b_start, b_end in busy_ranges):
            slots.append({"start_at": cursor.isoformat(), "end_at": slot_end.isoformat()})
        cursor += step
    return slots


def book_slot(
    database: SqlClient,
    slug: str,
    *,
    start_at: datetime,
    guest_name: str,
    guest_email: str,
    notes: str = "",
) -> dict[str, Any]:
    link = get_public_link(database, slug)
    if link is None:
        raise LookupError("Booking link not found or disabled.")
    start_utc = start_at.astimezone(timezone.utc) if start_at.tzinfo else start_at.replace(tzinfo=timezone.utc)
    end_utc = start_utc + timedelta(minutes=link["duration_minutes"])

    with database.transaction() as session:
        conflict = session.scalar(
            select(TimetableBlock).where(
                TimetableBlock.user_id == link["user_id"],
                TimetableBlock.deleted.is_(False),
                TimetableBlock.status != "skipped",
                TimetableBlock.start_at < end_utc,
                TimetableBlock.end_at > start_utc,
            )
        )
        if conflict is not None:
            raise ValueError("Selected time slot is no longer available.")

        block = TimetableBlock(
            user_id=link["user_id"],
            title=f"{link['title']} with {guest_name}",
            description=f"Guest: {guest_name} ({guest_email})\n{notes}".strip(),
            block_type="meeting",
            start_at=start_utc,
            end_at=end_utc,
            source="booking_link",
            source_ref_id=link["id"],
            locked=True,
            status="scheduled",
            block_metadata={"guest_name": guest_name, "guest_email": guest_email, "booking_slug": slug},
        )
        session.add(block)
        session.add(
            Notification(
                user_id=link["user_id"],
                title=f"New booking: {link['title']}",
                body=f"{guest_name} ({guest_email}) booked {start_utc.strftime('%Y-%m-%d %H:%M UTC')}.",
                type="booking_confirmed",
                read=False,
                data={"booking_slug": slug, "guest_email": guest_email},
            )
        )
        session.flush()
        return {
            "id": block.id,
            "title": block.title,
            "start_at": start_utc.isoformat(),
            "end_at": end_utc.isoformat(),
            "guest_name": guest_name,
            "guest_email": guest_email,
        }
