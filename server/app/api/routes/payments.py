import asyncio

from fastapi import APIRouter, Query, Response, status

from app.core.cache import CACHE_TTL_SHORT, cache_invalidate_prefix, cached
from app.core.dependencies import CurrentUserId, DbClient
from app.core.errors import not_found
from app.core.sync import broadcast_data_change
from app.schemas.payment import PaymentCreate, PaymentResponse, PaymentUpdate
from app.schemas.workspace import PageResponse
from app.services import payments

router = APIRouter(prefix="/payments")

_CACHE_PREFIX = "payments"
_NOT_FOUND = "Payment not found."


async def _publish_change(user_id: str, action: str, payment_id: str) -> None:
    cache_invalidate_prefix(f"{_CACHE_PREFIX}:{user_id}")
    cache_invalidate_prefix(f"workspace:overview:{user_id}")
    await broadcast_data_change(user_id, _CACHE_PREFIX, action, payment_id)


@router.get("", response_model=PageResponse)
@cached(ttl=CACHE_TTL_SHORT, prefix=_CACHE_PREFIX)
async def list_payments(
    database: DbClient,
    user_id: CurrentUserId,
    cursor: str | None = None,
    limit: int = Query(default=50, ge=1, le=50),
):
    items, next_cursor, has_more = await asyncio.to_thread(
        payments.list_payments_page, database, user_id, cursor, limit
    )
    return {"items": items, "next_cursor": next_cursor, "has_more": has_more}


@router.post("", response_model=PaymentResponse, status_code=status.HTTP_201_CREATED)
async def create_payment(payment: PaymentCreate, database: DbClient, user_id: CurrentUserId):
    created = await asyncio.to_thread(payments.create_payment, database, user_id, payment)
    await _publish_change(user_id, "create", created.id)
    return created


@router.patch("/{payment_id}", response_model=PaymentResponse)
async def update_payment(
    payment_id: str, changes: PaymentUpdate, database: DbClient, user_id: CurrentUserId
):
    updated = await asyncio.to_thread(payments.update_payment, database, user_id, payment_id, changes)
    if updated is None:
        raise not_found(_NOT_FOUND)
    await _publish_change(user_id, "update", payment_id)
    return updated


@router.post("/{payment_id}/pay", response_model=PaymentResponse)
async def mark_payment_paid(payment_id: str, database: DbClient, user_id: CurrentUserId):
    paid = await asyncio.to_thread(payments.mark_paid, database, user_id, payment_id)
    if paid is None:
        raise not_found(_NOT_FOUND)
    await _publish_change(user_id, "update", payment_id)
    return paid


@router.delete("/{payment_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_payment(payment_id: str, database: DbClient, user_id: CurrentUserId):
    if not await asyncio.to_thread(payments.delete_payment, database, user_id, payment_id):
        raise not_found(_NOT_FOUND)
    await _publish_change(user_id, "delete", payment_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{payment_id}/restore", response_model=PaymentResponse)
async def restore_payment(payment_id: str, database: DbClient, user_id: CurrentUserId):
    restored = await asyncio.to_thread(payments.restore_payment, database, user_id, payment_id)
    if restored is None:
        raise not_found(_NOT_FOUND)
    await _publish_change(user_id, "restore", payment_id)
    return restored
