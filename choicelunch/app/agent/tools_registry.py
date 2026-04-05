"""
Tool Registry — wraps our lunch_tools functions as LangChain tools.

Why a separate file?
  Our tools need a database session (db) to query the DB.
  LangChain tools are just plain functions — they don't know about FastAPI
  or database sessions.

  Solution: a factory function `create_tools(db)` that bakes the db session
  into each tool via a closure, then returns LangChain-compatible tool objects.

  A closure = a function that "remembers" variables from its outer scope.
  Here, each inner function remembers `db` even after create_tools() returns.
"""

from langchain_core.tools import tool
from sqlalchemy.ext.asyncio import AsyncSession

from app.tools.lunch_tools import (
    get_user_profile,
    get_recommendations,
    get_menu_item_details,
    check_item_safety,
    get_order_history,
    get_community_recommendations,
    update_child_preference,
)
from app.agent.langmem_store import get_store, _namespace, make_memory_key


def create_tools(db: AsyncSession, user_id: str) -> list:
    """
    Create LangChain tool objects with db and user_id baked in.

    The agent will call these tools by name. Each tool's docstring tells
    the LLM what the tool does and when to use it.

    Args:
        db: Active database session to inject into each tool.
        user_id: The current child's user ID (pre-filled so agent doesn't need to ask).

    Returns:
        List of LangChain @tool decorated functions.
    """

    @tool
    async def tool_get_user_profile() -> dict:
        """
        Get the child's profile: their name, school, grade, allergens they must avoid,
        and their flavor preferences. Call this first to understand who you're helping.
        """
        return await get_user_profile(user_id, db)

    @tool
    async def tool_get_recommendations() -> dict:
        """
        Get a ranked list of safe lunch recommendations for the child.
        Items are filtered to exclude any allergens the child must avoid,
        then ranked by how well they match the child's flavor preferences.
        Always call tool_get_user_profile first so you know who the recommendations are for.
        """
        return await get_recommendations(user_id, db)

    @tool
    async def tool_get_menu_item_details(item_name: str) -> dict:
        """
        Get full details about a specific menu item by name.
        Use this when the user asks about a specific dish — ingredients, allergens,
        whether it's vegetarian/vegan, price, or prep time.

        Args:
            item_name: The name of the dish, e.g. "Gobi Manchurian" or "Mac & Cheese".
        """
        return await get_menu_item_details(item_name, db)

    @tool
    async def tool_check_item_safety(item_name: str) -> dict:
        """
        Check if a specific menu item is safe for the child to eat.
        Returns whether it's safe, and if not, which allergens are the problem.
        Use this when a parent asks "Can my child have X?" or "Is X safe for them?"

        Args:
            item_name: The name of the dish to check, e.g. "Butter Chicken".
        """
        return await check_item_safety(user_id, item_name, db)

    @tool
    async def tool_get_order_history(limit: int = 10) -> dict:
        """
        Get the child's order history — what they have ordered in the past.

        Returns each order with item name, cuisine, price, date, and star rating (if given).
        Also includes a summary: total orders, average rating, and most-ordered item.

        Use this when the parent asks:
          - "What has my child ordered recently?"
          - "What does Arjun usually eat?"
          - "Show me past orders"
          - "What's his favourite meal so far?"
          - "Which orders did he rate poorly?"

        Args:
            limit: How many recent orders to return (default 10, max sensible value is 20).
        """
        return await get_order_history(user_id, db, limit=limit)

    @tool
    async def tool_get_community_recommendations() -> dict:
        """
        Find items that are popular with families who have similar food preferences.

        Uses collaborative filtering: compares this child's flavor preferences and
        dietary preference against all other users, weights their orders by similarity
        and star rating, and returns the top safe items.

        Use this when a parent asks:
          - "What are other families ordering?"
          - "What's popular with similar kids?"
          - "What do families like ours usually pick?"
          - "Any trending items I should know about?"
          - "What do other vegetarian families order?"
        """
        return await get_community_recommendations(user_id, db)

    @tool
    async def tool_update_child_preference(field: str, action: str, value: str) -> dict:
        """
        Update the child's dietary preference, allergens, or flavor preferences in the DB.

        Call this IMMEDIATELY when the parent says something like:
          - "Arjun stopped eating meat"          → field=dietary_preference, action=set, value=vegetarian
          - "He's now allergic to eggs"          → field=allergens, action=add, value=eggs
          - "He's no longer allergic to peanuts" → field=allergens, action=remove, value=peanuts
          - "He's started liking sweet food"     → field=flavor_preferences, action=add, value=sweet
          - "He doesn't like spicy anymore"      → field=flavor_preferences, action=remove, value=spicy

        Do not just acknowledge the change — call this tool so it is saved permanently.

        Args:
            field:  One of: "dietary_preference", "allergens", "flavor_preferences"
            action: "set" for dietary_preference | "add" or "remove" for list fields
            value:  The value to set/add/remove (e.g. "vegetarian", "eggs", "sweet")
        """
        return await update_child_preference(user_id, field, action, value, db)

    @tool
    async def tool_save_memory(content: str) -> dict:
        """
        Save an observation or insight about this child to long-term memory.

        Use this for unstructured facts that don't fit a DB field — things you
        learn through conversation that should carry over to future sessions:
          - "Arjun had a bad experience with noodles last week"
          - "He's been really interested in Japanese food lately"
          - "The parent mentioned Arjun prefers smaller portion sizes"
          - "Arjun won the school lunch raffle and got a free brownie"

        Do NOT use this for structured preference changes (allergens, dietary
        preference, flavor preferences) — use tool_update_child_preference for those.

        Args:
            content: A clear, self-contained sentence describing the observation.
                     Write it so it makes sense when read alone in a future session.
        """
        store = get_store()
        ns    = _namespace(user_id)
        key   = make_memory_key()
        store.put(ns, key, {"content": content})
        return {"saved": True, "key": key, "content": content}

    @tool
    async def tool_list_memories() -> dict:
        """
        List all long-term memories stored for this child.

        Use this when the parent asks "what do you know about Arjun?" or
        "what have you remembered about us?" to show what's been saved.
        """
        store = get_store()
        ns    = _namespace(user_id)
        items = store.search(ns)
        memories = [
            {"key": item.key, "content": item.value.get("content", "")}
            for item in items
        ]
        return {"total": len(memories), "memories": memories}

    @tool
    async def tool_delete_memory(key: str) -> dict:
        """
        Delete a specific memory by its key.

        Use this if the parent says "forget that" or corrects a wrong observation.
        Call tool_list_memories first to find the key of the memory to delete.

        Args:
            key: The memory key (e.g. "mem_a1b2c3d4") returned by tool_save_memory
                 or tool_list_memories.
        """
        store = get_store()
        ns    = _namespace(user_id)
        store.delete(ns, key)
        return {"deleted": True, "key": key}

    return [
        tool_get_user_profile,
        tool_get_recommendations,
        tool_get_menu_item_details,
        tool_check_item_safety,
        tool_get_order_history,
        tool_get_community_recommendations,
        tool_update_child_preference,
        tool_save_memory,
        tool_list_memories,
        tool_delete_memory,
    ]
