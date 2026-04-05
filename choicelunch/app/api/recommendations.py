"""
Recommendations API — exposes the knowledge graph as an HTTP endpoint.

GET /recommendations/{user_id}
  → returns ranked, safe menu items for that child

The route:
1. Loads all DB data
2. Builds the graph (in memory, fast for our scale)
3. Runs graph traversal to filter + rank items
4. Returns structured JSON
"""

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.db.database import get_db
from app.db.models import UserDB
from app.graph.builder import (
    build_graph,
    get_preferred_items_for_user,
    get_safe_items_for_user,
    get_community_picks_for_user,
)

router = APIRouter(prefix="/recommendations", tags=["Recommendations"])


# --- Response shape ---

class RecommendedItem(BaseModel):
    item_id: str
    name: str
    description: str
    category: str
    cuisine: str
    spice_level: int
    is_vegetarian: bool
    price_cents: int


class RecommendationResponse(BaseModel):
    user_id: str
    child_name: str
    avoided_allergens: list[str]
    flavor_preferences: list[str]
    total_safe: int
    recommendations: list[RecommendedItem]


class CommunityPickItem(BaseModel):
    item_id: str
    name: str
    description: str
    category: str
    cuisine: str
    spice_level: int
    is_vegetarian: bool
    price_cents: int
    community_order_count: int        # how many orders from similar families
    community_avg_rating: float | None  # average star rating from similar families


class CommunityResponse(BaseModel):
    user_id: str
    child_name: str
    picks: list[CommunityPickItem]
    message: str


# --- Route ---

@router.get("/{user_id}", response_model=RecommendationResponse)
async def get_recommendations(user_id: str, db: AsyncSession = Depends(get_db)):
    """
    Return ranked lunch recommendations for a child.

    Safe items = no overlap with child's allergens.
    Ranked by = how well the item matches their flavor preferences.
    """
    # 1. Check user exists
    result = await db.execute(select(UserDB).where(UserDB.user_id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail=f"User {user_id} not found")

    # 2. Build graph from current DB state
    G = await build_graph(db)

    # 3. Traverse: safe items ranked by preference
    ranked = get_preferred_items_for_user(G, user_id)

    # 4. Shape the response
    recommendations = [
        RecommendedItem(
            item_id=item["item_id"],
            name=item["name"],
            description=item["description"],
            category=item["category"],
            cuisine=item["cuisine"],
            spice_level=item["spice_level"],
            is_vegetarian=item["is_vegetarian"],
            price_cents=item["price_cents"],
        )
        for item in ranked
    ]

    return RecommendationResponse(
        user_id=user.user_id,
        child_name=user.child_name,
        avoided_allergens=user.allergens,
        flavor_preferences=user.flavor_preferences,
        total_safe=len(recommendations),
        recommendations=recommendations,
    )


@router.get("/{user_id}/community", response_model=CommunityResponse)
async def get_community_recommendations(user_id: str, db: AsyncSession = Depends(get_db)):
    """
    Return items popular with families who have similar food preferences.

    Uses collaborative filtering on the knowledge graph:
    - Finds users with similar flavor preferences (Jaccard similarity)
    - Gives a bonus for matching dietary preference (vegetarian, vegan, etc.)
    - Weights each item by similarity × order rating
    - Filters to items that are safe for this child's allergens
    """
    result = await db.execute(select(UserDB).where(UserDB.user_id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail=f"User {user_id} not found")

    G = await build_graph(db)
    picks_raw = get_community_picks_for_user(G, user_id, top_n=5)

    if not picks_raw:
        return CommunityResponse(
            user_id=user_id,
            child_name=user.child_name,
            picks=[],
            message="Not enough data yet. Community picks will appear as more families order.",
        )

    picks = [
        CommunityPickItem(
            item_id=p["item_id"],
            name=p["name"],
            description=p["description"],
            category=p["category"],
            cuisine=p["cuisine"],
            spice_level=p["spice_level"],
            is_vegetarian=p["is_vegetarian"],
            price_cents=p["price_cents"],
            community_order_count=p["community_order_count"],
            community_avg_rating=p.get("community_avg_rating"),
        )
        for p in picks_raw
    ]

    return CommunityResponse(
        user_id=user_id,
        child_name=user.child_name,
        picks=picks,
        message=f"Based on {len(picks)} items ordered by families with similar preferences.",
    )
