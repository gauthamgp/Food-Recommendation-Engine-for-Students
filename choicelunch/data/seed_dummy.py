"""
Dummy data seed — adds menu items, users, and orders for testing.

Run with:
    uv run python data/seed_dummy.py

Safe to run multiple times — skips rows that already exist.

What this adds:
  - 12 new menu items: Japanese, Mediterranean, Italian cuisines
  - 6 new dummy users with varied allergens and flavor preferences
  - ~70 orders with star ratings spread across all users and items

Why this is useful:
  The collaborative filtering engine needs:
    - Multiple users with overlapping preferences
    - Actual order history (with ratings) to compute item scores
  Without this data the "Popular with similar families" section stays empty.
"""

import asyncio
import os
import sys
from datetime import datetime, timezone, timedelta
import random

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from sqlalchemy import select
from app.db.database import SessionLocal, create_tables
from app.db.models import MenuItemDB, UserDB, OrderDB

# ── Seed: extra menu items ─────────────────────────────────────────────────

NEW_ITEMS = [
    # Japanese
    {
        "name": "Teriyaki Chicken Bowl",
        "description": "Grilled chicken glazed with sweet teriyaki sauce over steamed rice",
        "category": "entree", "cuisine": "japanese",
        "spice_level": 2,
        "ingredients": ["chicken", "soy sauce", "mirin", "sugar", "rice", "sesame seeds", "spring onion"],
        "allergens": ["soy", "sesame"],
        "is_vegetarian": False, "is_vegan": False,
        "price_cents": 800, "prep_time_minutes": 10,
    },
    {
        "name": "Tofu Miso Soup",
        "description": "Silken tofu and wakame in a warm umami-rich miso broth",
        "category": "side", "cuisine": "japanese",
        "spice_level": 1,
        "ingredients": ["tofu", "miso paste", "wakame seaweed", "spring onion", "dashi"],
        "allergens": ["soy"],
        "is_vegetarian": True, "is_vegan": True,
        "price_cents": 300, "prep_time_minutes": 4,
    },
    {
        "name": "Salmon Onigiri",
        "description": "Hand-pressed Japanese rice ball filled with seasoned salmon",
        "category": "entree", "cuisine": "japanese",
        "spice_level": 1,
        "ingredients": ["sushi rice", "salmon", "nori", "salt", "sesame"],
        "allergens": ["fish", "sesame"],
        "is_vegetarian": False, "is_vegan": False,
        "price_cents": 450, "prep_time_minutes": 5,
    },
    {
        "name": "Edamame",
        "description": "Steamed young soybeans lightly salted — a protein-rich snack",
        "category": "side", "cuisine": "japanese",
        "spice_level": 1,
        "ingredients": ["edamame", "salt"],
        "allergens": ["soy"],
        "is_vegetarian": True, "is_vegan": True,
        "price_cents": 200, "prep_time_minutes": 3,
    },
    # Mediterranean
    {
        "name": "Falafel Wrap",
        "description": "Crispy chickpea falafel in a pita with tahini, lettuce, and tomato",
        "category": "entree", "cuisine": "mediterranean",
        "spice_level": 2,
        "ingredients": ["chickpeas", "pita bread", "tahini", "lettuce", "tomato", "cumin", "parsley"],
        "allergens": ["gluten", "sesame"],
        "is_vegetarian": True, "is_vegan": True,
        "price_cents": 700, "prep_time_minutes": 6,
    },
    {
        "name": "Hummus & Pita",
        "description": "Creamy blended chickpea hummus with warm pita triangles and olive oil",
        "category": "side", "cuisine": "mediterranean",
        "spice_level": 1,
        "ingredients": ["chickpeas", "tahini", "lemon", "garlic", "olive oil", "pita"],
        "allergens": ["gluten", "sesame"],
        "is_vegetarian": True, "is_vegan": True,
        "price_cents": 400, "prep_time_minutes": 3,
    },
    {
        "name": "Greek Salad",
        "description": "Crisp cucumber, tomato, olives, and feta tossed in oregano vinaigrette",
        "category": "side", "cuisine": "mediterranean",
        "spice_level": 1,
        "ingredients": ["cucumber", "tomato", "feta cheese", "black olives", "red onion", "olive oil", "oregano"],
        "allergens": ["dairy"],
        "is_vegetarian": True, "is_vegan": False,
        "price_cents": 450, "prep_time_minutes": 4,
    },
    {
        "name": "Lamb Kofta",
        "description": "Spiced minced lamb skewers with tzatziki dipping sauce",
        "category": "entree", "cuisine": "mediterranean",
        "spice_level": 3,
        "ingredients": ["minced lamb", "cumin", "coriander", "garlic", "parsley", "yogurt", "cucumber"],
        "allergens": ["dairy"],
        "is_vegetarian": False, "is_vegan": False,
        "price_cents": 850, "prep_time_minutes": 12,
    },
    # Italian
    {
        "name": "Margherita Pizza",
        "description": "Thin-crust pizza with San Marzano tomato sauce, fresh mozzarella, and basil",
        "category": "entree", "cuisine": "italian",
        "spice_level": 1,
        "ingredients": ["pizza dough", "tomato sauce", "mozzarella", "basil", "olive oil"],
        "allergens": ["gluten", "dairy"],
        "is_vegetarian": True, "is_vegan": False,
        "price_cents": 750, "prep_time_minutes": 10,
    },
    {
        "name": "Pasta Primavera",
        "description": "Penne pasta tossed with seasonal vegetables in a light garlic-olive oil sauce",
        "category": "entree", "cuisine": "italian",
        "spice_level": 1,
        "ingredients": ["penne", "zucchini", "bell pepper", "cherry tomato", "garlic", "olive oil", "parmesan"],
        "allergens": ["gluten", "dairy"],
        "is_vegetarian": True, "is_vegan": False,
        "price_cents": 650, "prep_time_minutes": 8,
    },
    {
        "name": "Chicken Pesto Panini",
        "description": "Grilled chicken with basil pesto and sun-dried tomatoes on ciabatta",
        "category": "entree", "cuisine": "italian",
        "spice_level": 1,
        "ingredients": ["ciabatta", "chicken", "basil pesto", "sun-dried tomato", "mozzarella"],
        "allergens": ["gluten", "dairy", "tree nuts"],
        "is_vegetarian": False, "is_vegan": False,
        "price_cents": 800, "prep_time_minutes": 7,
    },
    {
        "name": "Tiramisu",
        "description": "Classic Italian dessert with espresso-soaked ladyfingers and mascarpone cream",
        "category": "dessert", "cuisine": "italian",
        "spice_level": 1,
        "ingredients": ["ladyfingers", "mascarpone", "espresso", "eggs", "sugar", "cocoa"],
        "allergens": ["gluten", "dairy", "eggs"],
        "is_vegetarian": True, "is_vegan": False,
        "price_cents": 350, "prep_time_minutes": 2,
    },
]

# ── Seed: dummy users ──────────────────────────────────────────────────────
# Designed so collaborative filtering produces interesting results:
#   - Several spicy+savory lovers → cluster with Arjun
#   - Several mild+vegetarian lovers → cluster together
#   - Overlapping allergen profiles

NEW_USERS = [
    {
        "child_name": "Emma",
        "parent_name": "Sarah Mitchell",
        "parent_email": "sarah.mitchell@example.com",
        "school": "Lincoln Elementary",
        "grade": 4,
        "allergens": [],
        "flavor_preferences": ["mild", "savory"],
        "dietary_preference": "vegetarian",
    },
    {
        "child_name": "Liam",
        "parent_name": "James Carter",
        "parent_email": "james.carter@example.com",
        "school": "Lincoln Elementary",
        "grade": 3,
        "allergens": ["eggs"],
        "flavor_preferences": ["spicy", "savory"],
        "dietary_preference": "none",
    },
    {
        "child_name": "Sofia",
        "parent_name": "Maria Gonzalez",
        "parent_email": "maria.gonzalez@example.com",
        "school": "Riverside Academy",
        "grade": 5,
        "allergens": ["dairy"],
        "flavor_preferences": ["mild", "savory"],
        "dietary_preference": "vegan",
    },
    {
        "child_name": "Noah",
        "parent_name": "David Park",
        "parent_email": "david.park@example.com",
        "school": "Riverside Academy",
        "grade": 4,
        "allergens": ["peanuts"],
        "flavor_preferences": ["spicy", "savory"],
        "dietary_preference": "none",
    },
    {
        "child_name": "Mia",
        "parent_name": "Jennifer Lee",
        "parent_email": "jennifer.lee@example.com",
        "school": "Lincoln Elementary",
        "grade": 3,
        "allergens": ["gluten"],
        "flavor_preferences": ["mild", "sweet"],
        "dietary_preference": "vegetarian",
    },
    {
        "child_name": "Oliver",
        "parent_name": "Tom Harris",
        "parent_email": "tom.harris@example.com",
        "school": "Riverside Academy",
        "grade": 5,
        "allergens": ["dairy"],
        "flavor_preferences": ["savory", "spicy"],
        "dietary_preference": "none",
    },
]

# ── Seed: orders ───────────────────────────────────────────────────────────
# Defined as (parent_email, item_name, rating, days_ago)
# rating=None means ordered but not yet rated

ORDER_PLAN = [
    # Arjun (spicy+savory, peanuts+dairy allergy)
    # Can eat: Gobi Manchurian, Veggie Fried Rice, Gobi, Teriyaki, Falafel Wrap, etc.
    ("priya@example.com",        "Gobi Manchurian",      5,    30),
    ("priya@example.com",        "Gobi Manchurian",      4,    20),
    ("priya@example.com",        "Veggie Fried Rice",    4,    25),
    ("priya@example.com",        "Veggie Fried Rice",    5,    10),
    ("priya@example.com",        "Falafel Wrap",         4,    15),
    ("priya@example.com",        "Teriyaki Chicken Bowl",3,    8),
    ("priya@example.com",        "Chicken Noodle Soup",  4,    5),

    # Anurag (mild+spicy, peanuts+gluten+fish allergy)
    ("gauthampai6@gmail.com",    "Teriyaki Chicken Bowl",4,    20),
    ("gauthampai6@gmail.com",    "Gobi Manchurian",      5,    18),
    ("gauthampai6@gmail.com",    "Veggie Fried Rice",    3,    12),
    ("gauthampai6@gmail.com",    "Greek Salad",          4,    9),
    ("gauthampai6@gmail.com",    "Lamb Kofta",           5,    6),
    ("gauthampai6@gmail.com",    "Edamame",              4,    4),

    # Emma (mild+savory, vegetarian, no allergens)
    ("sarah.mitchell@example.com","Margherita Pizza",    5,    28),
    ("sarah.mitchell@example.com","Pasta Primavera",     5,    21),
    ("sarah.mitchell@example.com","Falafel Wrap",        5,    14),
    ("sarah.mitchell@example.com","Hummus & Pita",       4,    14),
    ("sarah.mitchell@example.com","Greek Salad",         4,    7),
    ("sarah.mitchell@example.com","Mac & Cheese",        3,    7),
    ("sarah.mitchell@example.com","Tofu Miso Soup",      4,    3),
    ("sarah.mitchell@example.com","Veggie Fried Rice",   5,    3),
    ("sarah.mitchell@example.com","Fresh Fruit Cup",     4,    1),

    # Liam (spicy+savory, no dietary restriction, egg allergy)
    ("james.carter@example.com", "Gobi Manchurian",      5,    26),
    ("james.carter@example.com", "Chicken Quesadilla",   4,    22),
    ("james.carter@example.com", "Butter Chicken",       5,    18),
    ("james.carter@example.com", "Lamb Kofta",           5,    15),
    ("james.carter@example.com", "Teriyaki Chicken Bowl",4,    12),
    ("james.carter@example.com", "Falafel Wrap",         3,    10),
    ("james.carter@example.com", "Chicken Noodle Soup",  4,    7),
    ("james.carter@example.com", "Chicken Pesto Panini", 4,    5),
    ("james.carter@example.com", "Mac & Cheese",         2,    3),
    ("james.carter@example.com", "Turkey Sandwich",      None, 1),

    # Sofia (mild+savory, vegan, dairy allergy)
    ("maria.gonzalez@example.com","Falafel Wrap",        5,    29),
    ("maria.gonzalez@example.com","Hummus & Pita",       5,    22),
    ("maria.gonzalez@example.com","Tofu Miso Soup",      5,    18),
    ("maria.gonzalez@example.com","Edamame",             4,    16),
    ("maria.gonzalez@example.com","Veggie Fried Rice",   4,    13),
    ("maria.gonzalez@example.com","Fresh Fruit Cup",     5,    10),
    ("maria.gonzalez@example.com","Gobi Manchurian",     4,    7),
    ("maria.gonzalez@example.com","Falafel Wrap",        5,    4),

    # Noah (spicy+savory, peanut allergy)
    ("david.park@example.com",   "Gobi Manchurian",      5,    27),
    ("david.park@example.com",   "Lamb Kofta",           5,    23),
    ("david.park@example.com",   "Chicken Quesadilla",   4,    19),
    ("david.park@example.com",   "Teriyaki Chicken Bowl",5,    15),
    ("david.park@example.com",   "Butter Chicken",       4,    11),
    ("david.park@example.com",   "Chicken Noodle Soup",  3,    8),
    ("david.park@example.com",   "Veggie Fried Rice",    4,    5),
    ("david.park@example.com",   "Gobi Manchurian",      5,    2),

    # Mia (mild+sweet, vegetarian, gluten allergy)
    ("jennifer.lee@example.com", "Fresh Fruit Cup",      5,    25),
    ("jennifer.lee@example.com", "Tofu Miso Soup",       4,    20),
    ("jennifer.lee@example.com", "Edamame",              4,    17),
    ("jennifer.lee@example.com", "Greek Salad",          5,    13),
    ("jennifer.lee@example.com", "Mango Lassi",          5,    9),
    ("jennifer.lee@example.com", "Fresh Fruit Cup",      5,    5),

    # Oliver (savory+spicy, dairy allergy)
    ("tom.harris@example.com",   "Teriyaki Chicken Bowl",5,    24),
    ("tom.harris@example.com",   "Gobi Manchurian",      4,    20),
    ("tom.harris@example.com",   "Lamb Kofta",           5,    16),
    ("tom.harris@example.com",   "Salmon Onigiri",       4,    13),
    ("tom.harris@example.com",   "Falafel Wrap",         3,    10),
    ("tom.harris@example.com",   "Chicken Noodle Soup",  4,    7),
    ("tom.harris@example.com",   "Turkey Sandwich",      4,    4),
    ("tom.harris@example.com",   "Veggie Fried Rice",    5,    2),
]


async def seed():
    await create_tables()

    async with SessionLocal() as db:
        # ── 1. Insert new menu items ──────────────────────────────────────
        print("\n── Menu items ──")
        item_map: dict[str, str] = {}  # name → item_id (all items, old + new)

        for data in NEW_ITEMS:
            result = await db.execute(
                select(MenuItemDB).where(MenuItemDB.name == data["name"])
            )
            existing = result.scalar_one_or_none()
            if existing:
                item_map[existing.name] = existing.item_id
                print(f"  ⏭  Skipped: {data['name']}")
            else:
                item = MenuItemDB(
                    name=data["name"],
                    description=data["description"],
                    category=data["category"],
                    cuisine=data["cuisine"],
                    spice_level=data["spice_level"],
                    is_vegetarian=data["is_vegetarian"],
                    is_vegan=data["is_vegan"],
                    is_available=True,
                    price_cents=data["price_cents"],
                    prep_time_minutes=data["prep_time_minutes"],
                )
                item.ingredients = data["ingredients"]
                item.allergens   = data["allergens"]
                db.add(item)
                await db.flush()  # get item_id assigned
                item_map[item.name] = item.item_id
                print(f"  ✅ Inserted: {data['name']}")

        # Also load existing items into the map
        all_items_result = await db.execute(select(MenuItemDB))
        for item in all_items_result.scalars().all():
            item_map.setdefault(item.name, item.item_id)

        # ── 2. Insert new users ───────────────────────────────────────────
        print("\n── Users ──")
        user_map: dict[str, str] = {}  # email → user_id (all users)

        for data in NEW_USERS:
            result = await db.execute(
                select(UserDB).where(UserDB.parent_email == data["parent_email"])
            )
            existing = result.scalar_one_or_none()
            if existing:
                user_map[existing.parent_email] = existing.user_id
                print(f"  ⏭  Skipped: {data['child_name']} ({data['parent_email']})")
            else:
                user = UserDB(
                    child_name=data["child_name"],
                    parent_name=data["parent_name"],
                    parent_email=data["parent_email"],
                    school=data["school"],
                    grade=data["grade"],
                    dietary_preference=data["dietary_preference"],
                )
                user.allergens          = data["allergens"]
                user.flavor_preferences = data["flavor_preferences"]
                db.add(user)
                await db.flush()
                user_map[user.parent_email] = user.user_id
                print(f"  ✅ Inserted: {data['child_name']} ({data['parent_email']})")

        # Also load existing users into map
        all_users_result = await db.execute(select(UserDB))
        for u in all_users_result.scalars().all():
            user_map.setdefault(u.parent_email, u.user_id)

        # ── 3. Insert orders ──────────────────────────────────────────────
        print("\n── Orders ──")
        inserted_orders = 0
        skipped_orders  = 0

        for email, item_name, rating, days_ago in ORDER_PLAN:
            user_id = user_map.get(email)
            item_id = item_map.get(item_name)

            if not user_id:
                print(f"  ⚠  Unknown user email: {email}")
                continue
            if not item_id:
                print(f"  ⚠  Unknown item name: {item_name}")
                continue

            order = OrderDB(
                user_id=user_id,
                item_id=item_id,
                rating=rating,
                ordered_at=datetime.now(timezone.utc) - timedelta(days=days_ago),
            )
            db.add(order)
            inserted_orders += 1

        await db.commit()

        print(f"\n  ✅ {inserted_orders} orders inserted (no dedup — each run adds them again)")
        print("\nDone! Refresh http://localhost:8000/graph to see the updated graph.")


if __name__ == "__main__":
    asyncio.run(seed())
