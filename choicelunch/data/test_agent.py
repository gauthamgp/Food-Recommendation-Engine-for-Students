"""
Test the LangGraph agent with real questions.

Run with:
    uv run python data/test_agent.py

You'll see the agent's reasoning — which tools it calls and what it says.
"""

import asyncio, sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from sqlalchemy import select
from app.db.database import SessionLocal, create_tables
from app.db.models import UserDB
from app.agent.agent import run_agent


async def ask(question: str, db, user_id: str):
    print(f"\n{'─'*55}")
    print(f"  Question: {question}")
    print(f"{'─'*55}")
    answer = await run_agent(question, db, user_id)
    print(f"\n  Answer:\n{answer}")


async def main():
    await create_tables()

    async with SessionLocal() as db:
        # Get Arjun's user_id
        result = await db.execute(
            select(UserDB).where(UserDB.parent_email == "priya@example.com")
        )
        user = result.scalar_one_or_none()
        if not user:
            print("No test user found. Run the signup step first.")
            return

        print(f"\nRunning agent for: {user.child_name} (grade {user.grade})")

        # Question 1 — general recommendation
        await ask("What should my child eat for lunch today?", db, user.user_id)

        # Question 2 — safety check
        await ask("Is Butter Chicken safe for my child?", db, user.user_id)

        # Question 3 — specific item question
        await ask("Tell me about Gobi Manchurian.", db, user.user_id)


if __name__ == "__main__":
    asyncio.run(main())
