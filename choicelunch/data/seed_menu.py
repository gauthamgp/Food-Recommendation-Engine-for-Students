"""
Seed script — populates the menu_items table with real ChoiceLunch-style items.

Run with:
    uv run python data/seed_menu.py

This script:
1. Connects to the DB
2. Skips items that already exist (safe to run multiple times)
3. Prints what was inserted vs skipped
"""

import asyncio
import sys
import os

# Make sure app modules are importable when running from data/ folder
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from sqlalchemy import select
from app.db.database import SessionLocal, create_tables
from app.db.models import MenuItemDB

# ---------------------------------------------------------------------------
# Menu data — a mix of cuisines, spice levels, and dietary profiles
# spice_level: 1=none, 2=mild, 3=medium, 4=hot, 5=very hot
# ---------------------------------------------------------------------------

MENU_ITEMS = [
    # --- Indian ---
    {
        "name": "Gobi Manchurian",
        "description": "Crispy cauliflower florets in a tangy Indo-Chinese sauce",
        "category": "entree",
        "cuisine": "indian",
        "spice_level": 3,
        "ingredients": ["cauliflower", "soy sauce", "ginger", "garlic", "chili", "cornflour"],
        "allergens": ["soy", "gluten"],
        "is_vegetarian": True,
        "is_vegan": True,
        "price_cents": 650,
        "prep_time_minutes": 8,
    },
    {
        "name": "Butter Chicken",
        "description": "Tender chicken in a creamy tomato-butter sauce, mildly spiced",
        "category": "entree",
        "cuisine": "indian",
        "spice_level": 2,
        "ingredients": ["chicken", "butter", "tomato", "cream", "garam masala", "ginger", "garlic"],
        "allergens": ["dairy"],
        "is_vegetarian": False,
        "is_vegan": False,
        "price_cents": 750,
        "prep_time_minutes": 10,
    },
    {
        "name": "Dal Makhani",
        "description": "Slow-cooked black lentils in a rich, buttery tomato gravy",
        "category": "entree",
        "cuisine": "indian",
        "spice_level": 2,
        "ingredients": ["black lentils", "butter", "tomato", "cream", "cumin", "garlic"],
        "allergens": ["dairy"],
        "is_vegetarian": True,
        "is_vegan": False,
        "price_cents": 600,
        "prep_time_minutes": 12,
    },
    {
        "name": "Jeera Rice",
        "description": "Fluffy basmati rice tempered with cumin seeds",
        "category": "side",
        "cuisine": "indian",
        "spice_level": 1,
        "ingredients": ["basmati rice", "cumin seeds", "ghee", "salt"],
        "allergens": ["dairy"],
        "is_vegetarian": True,
        "is_vegan": False,
        "price_cents": 300,
        "prep_time_minutes": 5,
    },
    # --- Chinese ---
    {
        "name": "Veggie Fried Rice",
        "description": "Wok-tossed rice with mixed vegetables, soy sauce, and egg",
        "category": "entree",
        "cuisine": "chinese",
        "spice_level": 1,
        "ingredients": ["rice", "carrot", "peas", "egg", "soy sauce", "sesame oil", "spring onion"],
        "allergens": ["eggs", "soy", "sesame"],
        "is_vegetarian": True,
        "is_vegan": False,
        "price_cents": 550,
        "prep_time_minutes": 7,
    },
    {
        "name": "Chicken Noodle Soup",
        "description": "Comforting clear broth with chicken strips and soft noodles",
        "category": "entree",
        "cuisine": "chinese",
        "spice_level": 1,
        "ingredients": ["chicken", "noodles", "ginger", "soy sauce", "bok choy", "spring onion"],
        "allergens": ["gluten", "soy"],
        "is_vegetarian": False,
        "is_vegan": False,
        "price_cents": 600,
        "prep_time_minutes": 8,
    },
    # --- Mexican ---
    {
        "name": "Bean & Cheese Burrito",
        "description": "Warm flour tortilla stuffed with seasoned black beans, rice, and cheese",
        "category": "entree",
        "cuisine": "mexican",
        "spice_level": 2,
        "ingredients": ["flour tortilla", "black beans", "cheddar cheese", "rice", "cumin", "salsa"],
        "allergens": ["gluten", "dairy"],
        "is_vegetarian": True,
        "is_vegan": False,
        "price_cents": 700,
        "prep_time_minutes": 5,
    },
    {
        "name": "Chicken Quesadilla",
        "description": "Grilled flour tortilla filled with chicken, peppers, and melted cheese",
        "category": "entree",
        "cuisine": "mexican",
        "spice_level": 2,
        "ingredients": ["flour tortilla", "chicken", "bell pepper", "cheddar", "cumin", "sour cream"],
        "allergens": ["gluten", "dairy"],
        "is_vegetarian": False,
        "is_vegan": False,
        "price_cents": 750,
        "prep_time_minutes": 7,
    },
    # --- American ---
    {
        "name": "Mac & Cheese",
        "description": "Creamy elbow pasta in a classic cheddar cheese sauce",
        "category": "entree",
        "cuisine": "american",
        "spice_level": 1,
        "ingredients": ["elbow pasta", "cheddar cheese", "milk", "butter", "flour"],
        "allergens": ["gluten", "dairy"],
        "is_vegetarian": True,
        "is_vegan": False,
        "price_cents": 500,
        "prep_time_minutes": 6,
    },
    {
        "name": "Turkey Sandwich",
        "description": "Sliced turkey breast on whole wheat with lettuce, tomato, and mustard",
        "category": "entree",
        "cuisine": "american",
        "spice_level": 1,
        "ingredients": ["whole wheat bread", "turkey", "lettuce", "tomato", "mustard"],
        "allergens": ["gluten"],
        "is_vegetarian": False,
        "is_vegan": False,
        "price_cents": 600,
        "prep_time_minutes": 3,
    },
    # --- Sides & Drinks ---
    {
        "name": "Fresh Fruit Cup",
        "description": "Seasonal mixed fruit — apple, grapes, watermelon, and berries",
        "category": "side",
        "cuisine": "american",
        "spice_level": 1,
        "ingredients": ["apple", "grapes", "watermelon", "strawberries"],
        "allergens": [],
        "is_vegetarian": True,
        "is_vegan": True,
        "price_cents": 250,
        "prep_time_minutes": 2,
    },
    {
        "name": "Mango Lassi",
        "description": "Chilled blended yogurt drink with sweet Alphonso mango",
        "category": "drink",
        "cuisine": "indian",
        "spice_level": 1,
        "ingredients": ["yogurt", "mango", "sugar", "cardamom"],
        "allergens": ["dairy"],
        "is_vegetarian": True,
        "is_vegan": False,
        "price_cents": 300,
        "prep_time_minutes": 2,
    },
    {
        "name": "Chocolate Brownie",
        "description": "Fudgy chocolate brownie square, baked fresh daily",
        "category": "dessert",
        "cuisine": "american",
        "spice_level": 1,
        "ingredients": ["dark chocolate", "butter", "sugar", "eggs", "flour", "vanilla"],
        "allergens": ["dairy", "eggs", "gluten"],
        "is_vegetarian": True,
        "is_vegan": False,
        "price_cents": 200,
        "prep_time_minutes": 1,
    },
]


async def seed():
    """Insert menu items, skip duplicates."""
    await create_tables()

    async with SessionLocal() as db:
        inserted = 0
        skipped = 0

        for data in MENU_ITEMS:
            # Check if item with same name already exists
            result = await db.execute(
                select(MenuItemDB).where(MenuItemDB.name == data["name"])
            )
            if result.scalar_one_or_none():
                print(f"  ⏭  Skipped (already exists): {data['name']}")
                skipped += 1
                continue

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
            item.allergens = data["allergens"]

            db.add(item)
            print(f"  ✅ Inserted: {data['name']}")
            inserted += 1

        await db.commit()
        print(f"\nDone — {inserted} inserted, {skipped} skipped.")


if __name__ == "__main__":
    asyncio.run(seed())
