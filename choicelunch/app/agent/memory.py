"""
Conversation memory helpers.

These functions handle reading and writing chat history to the DB.
The chat route uses these to load history before calling the agent,
and save the updated history after the agent replies.

Message format — each message is a dict:
    {"role": "user",      "content": "What should Arjun eat?"}
    {"role": "assistant", "content": "Here are some options..."}

The 'role' field tells the LLM who said what:
    "user"      = the parent's message
    "assistant" = the agent's reply
"""

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.db.models import ConversationDB


async def load_history(user_id: str, db: AsyncSession) -> list[dict]:
    """
    Load the full message history for a user.
    Returns an empty list if no conversation exists yet.
    """
    result = await db.execute(
        select(ConversationDB).where(ConversationDB.user_id == user_id)
    )
    conversation = result.scalar_one_or_none()

    if not conversation:
        return []

    return conversation.messages


async def save_history(user_id: str, messages: list[dict], db: AsyncSession) -> None:
    """
    Save (or update) the full message history for a user.

    If a row exists for this user → update it.
    If no row exists yet → create one.
    This pattern is called "upsert" (update or insert).
    """
    result = await db.execute(
        select(ConversationDB).where(ConversationDB.user_id == user_id)
    )
    conversation = result.scalar_one_or_none()

    if conversation:
        # Row exists — update the messages
        conversation.messages = messages
    else:
        # First message — create a new row
        conversation = ConversationDB(user_id=user_id)
        conversation.messages = messages
        db.add(conversation)

    await db.flush()


async def clear_history(user_id: str, db: AsyncSession) -> None:
    """
    Wipe the conversation history for a user.
    Useful when a parent wants to "start over".
    """
    result = await db.execute(
        select(ConversationDB).where(ConversationDB.user_id == user_id)
    )
    conversation = result.scalar_one_or_none()

    if conversation:
        conversation.messages = []
        await db.flush()
