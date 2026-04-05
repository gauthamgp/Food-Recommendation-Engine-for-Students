"""
Orders API — place and retrieve food orders.

POST /orders/{user_id}         Place an order for a menu item
GET  /orders/{user_id}         Get this user's full order history
POST /orders/{user_id}/{order_id}/rate   Rate a past order (1-5 stars)
"""

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from datetime import datetime

from app.db.database import get_db
from app.db.models import UserDB, MenuItemDB, OrderDB

router = APIRouter(prefix="/orders", tags=["Orders"])


# ── Request / Response models ──────────────────────────────────────────────

class PlaceOrderRequest(BaseModel):
    item_id: str

    class Config:
        json_schema_extra = {"example": {"item_id": "some-uuid-here"}}


class RateOrderRequest(BaseModel):
    rating: int = Field(..., ge=1, le=5, description="Rating from 1 (bad) to 5 (great)")


class OrderResponse(BaseModel):
    order_id:   str
    user_id:    str
    child_name: str
    item_id:    str
    item_name:  str
    price_dollars: float
    ordered_at: datetime
    rating:     int | None


# ── Helper ─────────────────────────────────────────────────────────────────

async def _get_user_or_404(user_id: str, db: AsyncSession) -> UserDB:
    result = await db.execute(select(UserDB).where(UserDB.user_id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail=f"User {user_id} not found")
    return user


async def _get_item_or_404(item_id: str, db: AsyncSession) -> MenuItemDB:
    result = await db.execute(select(MenuItemDB).where(MenuItemDB.item_id == item_id))
    item = result.scalar_one_or_none()
    if not item:
        raise HTTPException(status_code=404, detail=f"Menu item {item_id} not found")
    return item


def _to_response(order: OrderDB, child_name: str, item: MenuItemDB) -> OrderResponse:
    return OrderResponse(
        order_id=order.order_id,
        user_id=order.user_id,
        child_name=child_name,
        item_id=order.item_id,
        item_name=item.name,
        price_dollars=item.price_cents / 100,
        ordered_at=order.ordered_at,
        rating=order.rating,
    )


# ── Routes ─────────────────────────────────────────────────────────────────

@router.post("/{user_id}", response_model=OrderResponse, status_code=status.HTTP_201_CREATED)
async def place_order(
    user_id: str,
    request: PlaceOrderRequest,
    db: AsyncSession = Depends(get_db),
):
    """
    Place an order for a menu item.

    Checks that:
    - The user exists
    - The menu item exists and is available
    """
    user = await _get_user_or_404(user_id, db)
    item = await _get_item_or_404(request.item_id, db)

    if not item.is_available:
        raise HTTPException(status_code=400, detail=f"{item.name} is not currently available")

    order = OrderDB(user_id=user_id, item_id=item.item_id)
    db.add(order)
    await db.flush()

    return _to_response(order, user.child_name, item)


@router.get("/{user_id}", response_model=list[OrderResponse])
async def get_order_history(
    user_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Return all past orders for a user, most recent first."""
    user = await _get_user_or_404(user_id, db)

    result = await db.execute(
        select(OrderDB).where(OrderDB.user_id == user_id).order_by(OrderDB.ordered_at.desc())
    )
    orders = result.scalars().all()

    # Fetch menu items for all orders (one query per order — fine for small volumes)
    responses = []
    for order in orders:
        item = await _get_item_or_404(order.item_id, db)
        responses.append(_to_response(order, user.child_name, item))

    return responses


@router.post("/{user_id}/{order_id}/rate", response_model=OrderResponse)
async def rate_order(
    user_id: str,
    order_id: str,
    request: RateOrderRequest,
    db: AsyncSession = Depends(get_db),
):
    """Rate a past order 1–5 stars."""
    user = await _get_user_or_404(user_id, db)

    result = await db.execute(
        select(OrderDB).where(OrderDB.order_id == order_id, OrderDB.user_id == user_id)
    )
    order = result.scalar_one_or_none()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    order.rating = request.rating
    await db.flush()

    item = await _get_item_or_404(order.item_id, db)
    return _to_response(order, user.child_name, item)
