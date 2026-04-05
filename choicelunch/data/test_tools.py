"""
Test each tool directly — no LLM involved yet.

Run with:
    uv run python data/test_tools.py
"""

import asyncio, sys, os, json
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from sqlalchemy import select
from app.db.database import SessionLocal, create_tables
from app.db.models import UserDB
from app.tools.lunch_tools import (
    get_user_profile,
    get_recommendations,
    get_menu_item_details,
    check_item_safety,
)


def pretty(label: str, data: dict):
    print(f"\n{'='*50}")
    print(f"  {label}")
    print('='*50)
    print(json.dumps(data, indent=2))


async def main():
    await create_tables()

    async with SessionLocal() as db:
        # Get Arjun's user_id
        result = await db.execute(
            select(UserDB).where(UserDB.parent_email == "priya@example.com")
        )
        user = result.scalar_one_or_none()
        if not user:
            print("No test user. Run signup first.")
            return
        uid = user.user_id

        # --- Tool 1: Profile ---
        profile = await get_user_profile(uid, db)
        pretty("Tool 1: get_user_profile", profile)

        # --- Tool 2: Recommendations ---
        recs = await get_recommendations(uid, db)
        pretty("Tool 2: get_recommendations", recs)

        # --- Tool 3: Item details ---
        item = await get_menu_item_details("Gobi Manchurian", db)
        pretty("Tool 3: get_menu_item_details('Gobi Manchurian')", item)

        # --- Tool 4a: Safety check — safe item ---
        safe = await check_item_safety(uid, "Gobi Manchurian", db)
        pretty("Tool 4a: check_item_safety (safe item)", safe)

        # --- Tool 4b: Safety check — unsafe item ---
        unsafe = await check_item_safety(uid, "Butter Chicken", db)
        pretty("Tool 4b: check_item_safety (unsafe item)", unsafe)


if __name__ == "__main__":
    asyncio.run(main())
