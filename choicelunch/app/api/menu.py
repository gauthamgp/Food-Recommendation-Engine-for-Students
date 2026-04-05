"""
Menu item API routes — add, fetch, list menu items.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.db.database import get_db
from app.db.models import MenuItemDB
from app.models.menu import MenuItemCreate, MenuItemResponse

router = APIRouter(prefix="/menu", tags=["Menu"])


@router.post("/", response_model=MenuItemResponse, status_code=status.HTTP_201_CREATED)
async def add_menu_item(request: MenuItemCreate, db: AsyncSession = Depends(get_db)):
    """Add a new menu item (used by admin or seed scripts)."""
    item = MenuItemDB(
        name=request.name,
        description=request.description,
        category=request.category.value,
        cuisine=request.cuisine.value,
        spice_level=request.spice_level.value,
        is_vegetarian=request.is_vegetarian,
        is_vegan=request.is_vegan,
        is_available=request.is_available,
        price_cents=request.price_cents,
        prep_time_minutes=request.prep_time_minutes,
    )
    item.ingredients = request.ingredients
    item.allergens = request.allergens

    db.add(item)
    await db.flush()
    return _to_response(item)


@router.get("/", response_model=list[MenuItemResponse])
async def list_menu_items(
    available_only: bool = True,
    db: AsyncSession = Depends(get_db),
):
    """List all menu items. Pass available_only=false to include unavailable items."""
    query = select(MenuItemDB)
    if available_only:
        query = query.where(MenuItemDB.is_available == True)
    result = await db.execute(query)
    items = result.scalars().all()
    return [_to_response(i) for i in items]


@router.get("/{item_id}", response_model=MenuItemResponse)
async def get_menu_item(item_id: str, db: AsyncSession = Depends(get_db)):
    """Fetch a single menu item by ID."""
    result = await db.execute(select(MenuItemDB).where(MenuItemDB.item_id == item_id))
    item = result.scalar_one_or_none()
    if not item:
        raise HTTPException(status_code=404, detail=f"Menu item {item_id} not found")
    return _to_response(item)


def _to_response(item: MenuItemDB) -> MenuItemResponse:
    from app.models.menu import FoodCategory, CuisineType, SpiceLevel
    return MenuItemResponse(
        item_id=item.item_id,
        name=item.name,
        description=item.description,
        category=FoodCategory(item.category),
        cuisine=CuisineType(item.cuisine),
        spice_level=SpiceLevel(item.spice_level),
        ingredients=item.ingredients,
        allergens=item.allergens,
        is_vegetarian=item.is_vegetarian,
        is_vegan=item.is_vegan,
        is_available=item.is_available,
        price_cents=item.price_cents,
        prep_time_minutes=item.prep_time_minutes,
    )
