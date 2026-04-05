"""
LLM-callable tools for the ChoiceLunch agent.

What are tools?
  Tools are Python functions that an LLM agent can invoke by name.
  The agent reads the docstring + type hints to understand what each
  tool does and what arguments it needs.

  Flow:
    User asks: "What should Arjun eat today?"
    Agent thinks: "I need the user profile, then recommendations."
    Agent calls: get_user_profile(user_id="...") → then get_recommendations(user_id="...")
    Agent reads the results and writes a friendly reply.

Each tool here is a regular async function. We wrap them as LangChain
tools in app/agent/ so the LLM agent can call them.
"""

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.db.models import UserDB, MenuItemDB, OrderDB
from app.graph.builder import build_graph, get_preferred_items_for_user, get_community_picks_for_user

# Valid values the agent can set for each preference field
VALID_DIETARY_PREFERENCES = {"none", "vegetarian", "vegan", "halal", "kosher"}
VALID_ALLERGENS = {"peanuts", "dairy", "eggs", "gluten", "soy", "shellfish", "tree_nuts", "fish"}
VALID_FLAVOR_PREFERENCES = {"spicy", "savory", "sweet", "sour", "mild", "umami"}


# ----------------------------------------------------------------
# Tool 1: Get user profile
# ----------------------------------------------------------------

async def get_user_profile(user_id: str, db: AsyncSession) -> dict:
    """
    Fetch a child's full profile including allergens and flavor preferences.

    Args:
        user_id: The unique ID of the child's profile.
        db: Database session (injected, not passed by the agent).

    Returns:
        A dict with child_name, school, allergens, flavor_preferences, dietary_preference.
        Returns an error dict if user not found.
    """
    result = await db.execute(select(UserDB).where(UserDB.user_id == user_id))
    user = result.scalar_one_or_none()

    if not user:
        return {"error": f"No user found with id {user_id}"}

    return {
        "user_id": user.user_id,
        "child_name": user.child_name,
        "school": user.school,
        "grade": user.grade,
        "allergens": user.allergens,
        "flavor_preferences": user.flavor_preferences,
        "dietary_preference": user.dietary_preference,
    }


# ----------------------------------------------------------------
# Tool 2: Get ranked recommendations
# ----------------------------------------------------------------

async def get_recommendations(user_id: str, db: AsyncSession) -> dict:
    """
    Return safe, ranked lunch recommendations for a child.

    Uses the knowledge graph to:
    1. Filter out items containing the child's allergens.
    2. Rank remaining items by how well they match their flavor preferences.

    Args:
        user_id: The unique ID of the child's profile.
        db: Database session (injected, not passed by the agent).

    Returns:
        A dict with child_name, avoided_allergens, and a ranked list of recommended items.
    """
    result = await db.execute(select(UserDB).where(UserDB.user_id == user_id))
    user = result.scalar_one_or_none()

    if not user:
        return {"error": f"No user found with id {user_id}"}

    G = await build_graph(db)
    ranked = get_preferred_items_for_user(G, user_id)

    return {
        "child_name": user.child_name,
        "avoided_allergens": user.allergens,
        "flavor_preferences": user.flavor_preferences,
        "total_safe_items": len(ranked),
        "recommendations": [
            {
                "name": item["name"],
                "cuisine": item["cuisine"],
                "spice_level": item["spice_level"],
                "is_vegetarian": item["is_vegetarian"],
                "category": item["category"],
                "price_dollars": item["price_cents"] / 100,
                "description": item["description"],
            }
            for item in ranked
        ],
    }


# ----------------------------------------------------------------
# Tool 3: Get menu item details
# ----------------------------------------------------------------

async def get_menu_item_details(item_name: str, db: AsyncSession) -> dict:
    """
    Look up detailed information about a specific menu item by name.

    Useful when the agent needs to answer questions like:
    "Is Gobi Manchurian vegan?" or "What allergens are in Mac & Cheese?"

    Args:
        item_name: The name of the menu item (case-insensitive).
        db: Database session (injected, not passed by the agent).

    Returns:
        Full item details including ingredients, allergens, and nutritional flags.
    """
    # Case-insensitive match using LOWER()
    from sqlalchemy import func
    result = await db.execute(
        select(MenuItemDB).where(func.lower(MenuItemDB.name) == item_name.lower())
    )
    item = result.scalar_one_or_none()

    if not item:
        return {"error": f"No menu item found with name '{item_name}'"}

    return {
        "name": item.name,
        "description": item.description,
        "category": item.category,
        "cuisine": item.cuisine,
        "spice_level": item.spice_level,
        "ingredients": item.ingredients,
        "allergens": item.allergens,
        "is_vegetarian": item.is_vegetarian,
        "is_vegan": item.is_vegan,
        "price_dollars": item.price_cents / 100,
        "prep_time_minutes": item.prep_time_minutes,
    }


# ----------------------------------------------------------------
# Tool 4: Check if an item is safe for a user
# ----------------------------------------------------------------

async def check_item_safety(user_id: str, item_name: str, db: AsyncSession) -> dict:
    """
    Check whether a specific menu item is safe for a specific child.

    Compares the item's allergens against the child's avoided allergens.

    Args:
        user_id: The unique ID of the child's profile.
        item_name: The name of the menu item to check.
        db: Database session (injected, not passed by the agent).

    Returns:
        A dict with is_safe (bool), reason (str), and conflicting allergens (list).
    """
    # Fetch user
    user_result = await db.execute(select(UserDB).where(UserDB.user_id == user_id))
    user = user_result.scalar_one_or_none()
    if not user:
        return {"error": f"No user found with id {user_id}"}

    # Fetch item
    from sqlalchemy import func
    item_result = await db.execute(
        select(MenuItemDB).where(func.lower(MenuItemDB.name) == item_name.lower())
    )
    item = item_result.scalar_one_or_none()
    if not item:
        return {"error": f"No menu item found with name '{item_name}'"}

    # Check overlap
    user_allergens = set(user.allergens)
    item_allergens = set(item.allergens)
    conflicts = list(user_allergens.intersection(item_allergens))

    if conflicts:
        return {
            "is_safe": False,
            "item_name": item.name,
            "child_name": user.child_name,
            "conflicting_allergens": conflicts,
            "reason": f"{item.name} contains {', '.join(conflicts)}, which {user.child_name} is allergic to.",
        }

    return {
        "is_safe": True,
        "item_name": item.name,
        "child_name": user.child_name,
        "conflicting_allergens": [],
        "reason": f"{item.name} is safe for {user.child_name} — no allergen conflicts.",
    }


# ----------------------------------------------------------------
# Tool 5: Get order history for a child
# ----------------------------------------------------------------

async def get_order_history(user_id: str, db: AsyncSession, limit: int = 10) -> dict:
    """
    Fetch the order history for a child, most recent first.

    Joins orders with menu items so each entry includes the item name,
    cuisine, price, and any star rating the parent gave.

    Args:
        user_id: The unique ID of the child's profile.
        db:      Database session (injected, not passed by the agent).
        limit:   Maximum number of orders to return (default 10).

    Returns:
        A dict with child_name, total_orders, and a list of order dicts.
    """
    from sqlalchemy import desc

    # Verify user exists
    user_result = await db.execute(select(UserDB).where(UserDB.user_id == user_id))
    user = user_result.scalar_one_or_none()
    if not user:
        return {"error": f"No user found with id {user_id}"}

    # Fetch orders, most recent first
    orders_result = await db.execute(
        select(OrderDB)
        .where(OrderDB.user_id == user_id)
        .order_by(desc(OrderDB.ordered_at))
        .limit(limit)
    )
    orders = orders_result.scalars().all()

    if not orders:
        return {
            "child_name": user.child_name,
            "total_orders": 0,
            "orders": [],
            "message": f"{user.child_name} has no orders yet.",
        }

    # Collect item IDs and batch-fetch menu items
    item_ids = [o.item_id for o in orders]
    items_result = await db.execute(
        select(MenuItemDB).where(MenuItemDB.item_id.in_(item_ids))
    )
    items_by_id = {item.item_id: item for item in items_result.scalars().all()}

    order_list = []
    for o in orders:
        item = items_by_id.get(o.item_id)
        order_list.append({
            "order_id":    o.order_id,
            "ordered_at":  o.ordered_at.strftime("%Y-%m-%d %H:%M"),
            "item_name":   item.name if item else "Unknown item",
            "cuisine":     item.cuisine if item else "",
            "category":    item.category if item else "",
            "price_dollars": (item.price_cents / 100) if item else 0,
            "is_vegetarian": item.is_vegetarian if item else False,
            "rating":      o.rating,  # None if not yet rated
        })

    # Compute a quick summary for the agent
    rated = [o for o in order_list if o["rating"] is not None]
    avg_rating = round(sum(o["rating"] for o in rated) / len(rated), 1) if rated else None

    from collections import Counter
    top_item = Counter(o["item_name"] for o in order_list).most_common(1)

    return {
        "child_name":    user.child_name,
        "total_orders":  len(order_list),
        "average_rating": avg_rating,
        "most_ordered_item": top_item[0][0] if top_item else None,
        "orders": order_list,
    }


# ----------------------------------------------------------------
# Tool 6: Community recommendations (collaborative filtering)
# ----------------------------------------------------------------

async def get_community_recommendations(user_id: str, db: AsyncSession) -> dict:
    """
    Return items popular with families who have similar food preferences.

    Uses the knowledge graph: finds other users with similar flavors /
    dietary preferences, weighs the items they ordered by similarity and
    rating, filters to items safe for this child, and returns the top picks.

    Args:
        user_id: The unique ID of the child's profile.
        db:      Database session (injected, not passed by the agent).

    Returns:
        A dict with child_name and a list of community picks with context
        (how many similar families tried it, average rating).
    """
    result = await db.execute(select(UserDB).where(UserDB.user_id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        return {"error": f"No user found with id {user_id}"}

    G = await build_graph(db)
    picks = get_community_picks_for_user(G, user_id, top_n=5)

    if not picks:
        return {
            "child_name": user.child_name,
            "total_picks": 0,
            "picks": [],
            "message": "Not enough community data yet. Picks will appear as more families order.",
        }

    return {
        "child_name": user.child_name,
        "total_picks": len(picks),
        "picks": [
            {
                "name":                 p["name"],
                "cuisine":              p["cuisine"],
                "category":             p["category"],
                "is_vegetarian":        p["is_vegetarian"],
                "price_dollars":        p["price_cents"] / 100,
                "community_orders":     p["community_order_count"],
                "community_avg_rating": p.get("community_avg_rating"),
                "description":          p["description"],
            }
            for p in picks
        ],
    }


# ----------------------------------------------------------------
# Tool 7: Update a child's preference (writes to DB)
# ----------------------------------------------------------------

async def update_child_preference(
    user_id: str,
    field: str,
    action: str,
    value: str,
    db: AsyncSession,
) -> dict:
    """
    Update a child's dietary preference or allergen/flavor list in the DB.

    This is the tool that makes preference changes permanent. When a parent
    says something like "Arjun stopped eating meat" or "he's now allergic to eggs",
    the agent should call this tool immediately so the change is saved.

    How the three action types work:
      field="dietary_preference", action="set",    value="vegetarian"
        → sets dietary_preference column directly

      field="allergens",          action="add",    value="eggs"
        → appends "eggs" to the allergens list if not already present

      field="allergens",          action="remove", value="peanuts"
        → removes "peanuts" from the allergens list

      field="flavor_preferences", action="add",    value="sweet"
        → appends "sweet" to the flavor_preferences list

      field="flavor_preferences", action="remove", value="spicy"
        → removes "spicy" from the flavor_preferences list

    Args:
        user_id: The child's user ID.
        field:   One of: "dietary_preference", "allergens", "flavor_preferences".
        action:  One of: "set" (for dietary_preference) | "add" / "remove" (for lists).
        value:   The new value or item to add/remove.
        db:      Database session (injected, not passed by the agent).

    Returns:
        A confirmation dict with the updated field value.
    """
    result = await db.execute(select(UserDB).where(UserDB.user_id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        return {"error": f"No user found with id {user_id}"}

    value = value.strip().lower()

    if field == "dietary_preference":
        if value not in VALID_DIETARY_PREFERENCES:
            return {
                "error": f"'{value}' is not a valid dietary preference.",
                "valid_options": sorted(VALID_DIETARY_PREFERENCES),
            }
        user.dietary_preference = value
        updated = value

    elif field == "allergens":
        if value not in VALID_ALLERGENS:
            return {
                "error": f"'{value}' is not a recognised allergen.",
                "valid_options": sorted(VALID_ALLERGENS),
            }
        current = user.allergens  # list via property
        if action == "add":
            if value not in current:
                current.append(value)
        elif action == "remove":
            current = [a for a in current if a != value]
        else:
            return {"error": f"Unknown action '{action}'. Use 'add' or 'remove'."}
        user.allergens = current  # setter converts back to JSON
        updated = current

    elif field == "flavor_preferences":
        if value not in VALID_FLAVOR_PREFERENCES:
            return {
                "error": f"'{value}' is not a recognised flavor preference.",
                "valid_options": sorted(VALID_FLAVOR_PREFERENCES),
            }
        current = user.flavor_preferences
        if action == "add":
            if value not in current:
                current.append(value)
        elif action == "remove":
            current = [f for f in current if f != value]
        else:
            return {"error": f"Unknown action '{action}'. Use 'add' or 'remove'."}
        user.flavor_preferences = current
        updated = current

    else:
        return {
            "error": f"Unknown field '{field}'.",
            "valid_fields": ["dietary_preference", "allergens", "flavor_preferences"],
        }

    await db.flush()  # write to DB within the current transaction

    return {
        "success": True,
        "child_name": user.child_name,
        "field_updated": field,
        "action": action,
        "new_value": updated,
        "message": f"{user.child_name}'s {field} has been updated successfully.",
    }
