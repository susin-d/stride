"""Routes for authenticated booking link management and public slot booking."""

from __future__ import annotations

import asyncio
from datetime import date, datetime

from fastapi import APIRouter, Query, Response, status
from pydantic import BaseModel, Field

from app.core.dependencies import CurrentUserId, DbClient
from app.core.errors import bad_request, conflict, not_found
from app.repositories import booking as booking_repo
from app.services.workspace_cache import forget_cached_records

router = APIRouter()


class BookingLinkCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    slug: str | None = Field(default=None, max_length=80)
    description: str = Field(default="", max_length=1000)
    duration_minutes: int = Field(default=30, ge=10, le=240)
    buffer_minutes: int = Field(default=10, ge=0, le=60)
    window_days: int = Field(default=14, ge=1, le=60)


class BookingLinkUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=1000)
    duration_minutes: int | None = Field(default=None, ge=10, le=240)
    buffer_minutes: int | None = Field(default=None, ge=0, le=60)
    window_days: int | None = Field(default=None, ge=1, le=60)
    enabled: bool | None = None


class PublicBookingRequest(BaseModel):
    start_at: datetime
    guest_name: str = Field(..., min_length=1, max_length=120)
    guest_email: str = Field(..., min_length=3, max_length=255)
    notes: str = Field(default="", max_length=1000)


@router.get("/booking-links")
async def list_booking_links(database: DbClient, user_id: CurrentUserId):
    items = await asyncio.to_thread(booking_repo.list_links, database, user_id)
    return {"items": items}


@router.post("/booking-links", status_code=status.HTTP_201_CREATED)
async def create_booking_link(payload: BookingLinkCreate, database: DbClient, user_id: CurrentUserId):
    try:
        return await asyncio.to_thread(
            booking_repo.create_link,
            database,
            user_id,
            title=payload.title,
            slug=payload.slug,
            description=payload.description,
            duration_minutes=payload.duration_minutes,
            buffer_minutes=payload.buffer_minutes,
            window_days=payload.window_days,
        )
    except ValueError as err:
        raise conflict(str(err)) from err


@router.patch("/booking-links/{link_id}")
async def update_booking_link(
    link_id: str, payload: BookingLinkUpdate, database: DbClient, user_id: CurrentUserId
):
    updated = await asyncio.to_thread(booking_repo.update_link, database, user_id, link_id, payload.model_dump())
    if updated is None:
        raise not_found("Booking link not found.")
    return updated


@router.delete("/booking-links/{link_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_booking_link(link_id: str, database: DbClient, user_id: CurrentUserId):
    if not await asyncio.to_thread(booking_repo.delete_link, database, user_id, link_id):
        raise not_found("Booking link not found.")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/public/booking/{slug}")
async def get_public_booking_page(slug: str, database: DbClient):
    link = await asyncio.to_thread(booking_repo.get_public_link, database, slug)
    if link is None:
        raise not_found("Booking link not found.")
    return {
        "slug": link["slug"],
        "title": link["title"],
        "description": link["description"],
        "duration_minutes": link["duration_minutes"],
        "window_days": link["window_days"],
        "host_name": link["host_name"],
    }


@router.get("/public/booking/{slug}/slots")
async def get_public_booking_slots(
    slug: str,
    database: DbClient,
    target_date: date = Query(..., alias="date"),
):
    link = await asyncio.to_thread(booking_repo.get_public_link, database, slug)
    if link is None:
        raise not_found("Booking link not found.")
    slots = await asyncio.to_thread(booking_repo.get_available_slots, database, slug, target_date)
    return {"slug": slug, "date": target_date.isoformat(), "slots": slots}


@router.post("/public/booking/{slug}/book", status_code=status.HTTP_201_CREATED)
async def create_public_booking(slug: str, payload: PublicBookingRequest, database: DbClient):
    link = await asyncio.to_thread(booking_repo.get_public_link, database, slug)
    if link is None:
        raise not_found("Booking link not found.")
    try:
        result = await asyncio.to_thread(
            booking_repo.book_slot,
            database,
            slug,
            start_at=payload.start_at,
            guest_name=payload.guest_name,
            guest_email=payload.guest_email,
            notes=payload.notes,
        )
    except LookupError as err:
        raise not_found(str(err)) from err
    except ValueError as err:
        raise conflict(str(err)) from err
    forget_cached_records(link["user_id"], "timetable", "notifications")
    return result
