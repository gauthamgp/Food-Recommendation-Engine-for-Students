"""
Test script — builds the graph and prints what it found.

Run with:
    uv run python data/test_graph.py
"""

import asyncio, sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.db.database import SessionLocal, create_tables
from app.db.models import UserDB
from app.graph.builder import (
    build_graph,
    graph_summary,
    get_safe_items_for_user,
    get_preferred_items_for_user,
)
from sqlalchemy import select


async def main():
    await create_tables()

    async with SessionLocal() as db:
        print("Building knowledge graph...\n")
        G = await build_graph(db)

        # --- 1. Graph summary ---
        summary = graph_summary(G)
        print("=== Graph Summary ===")
        print(f"  Total nodes : {summary['total_nodes']}")
        print(f"  Total edges : {summary['total_edges']}")
        print(f"  Nodes by type:")
        for t, count in summary["nodes_by_type"].items():
            print(f"    {t:<15} {count}")

        # --- 2. Show all edges for one item ---
        print("\n=== Edges for 'Butter Chicken' ===")
        item_node = "item:butter chicken"
        for _, target, data in G.out_edges(item_node, data=True):
            target_name = G.nodes[target].get("name", target)
            print(f"  --{data['relation']}--> {target_name}")

        # --- 3. Fetch the test user (Arjun) ---
        result = await db.execute(
            select(UserDB).where(UserDB.parent_email == "priya@example.com")
        )
        user = result.scalar_one_or_none()

        if not user:
            print("\nNo test user found. Run signup first.")
            return

        print(f"\n=== User: {user.child_name} ===")
        print(f"  Avoids allergens : {user.allergens}")
        print(f"  Flavor prefs     : {user.flavor_preferences}")

        # --- 4. Safe items ---
        safe = get_safe_items_for_user(G, user.user_id)
        print(f"\n=== Safe items for {user.child_name} ({len(safe)} items) ===")
        for item in safe:
            veg = "veg" if item["is_vegetarian"] else "non-veg"
            print(f"  {item['name']:<30} spice={item['spice_level']}  {veg}")

        # --- 5. Preferred (ranked) items ---
        preferred = get_preferred_items_for_user(G, user.user_id)
        print(f"\n=== Preferred items for {user.child_name} (ranked by flavor match) ===")
        for item in preferred:
            veg = "veg" if item["is_vegetarian"] else "non-veg"
            print(f"  {item['name']:<30} spice={item['spice_level']}  {veg}")


if __name__ == "__main__":
    asyncio.run(main())
