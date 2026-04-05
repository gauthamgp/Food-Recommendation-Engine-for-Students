"""
LangMem Store — persistent memory for the ChoiceLunch agent.

What problem does this solve?
  The agent's in-process memory (InMemoryStore) is lost on every server restart.
  This module bridges the gap: it loads memories from SQLite into the store
  at the start of each conversation, and saves them back after each turn.

Two kinds of memory in this system:
  ┌─────────────────────────────────────────────────────────┐
  │  Structured changes  →  update_child_preference tool    │
  │  (allergens, dietary preference, flavor preferences)    │
  │  Written directly to UserDB columns — always accurate.  │
  ├─────────────────────────────────────────────────────────┤
  │  Unstructured observations  →  LangMem (this module)    │
  │  ("Arjun dislikes noodles", "loves Japanese lately")    │
  │  Stored as free-text. Agent decides what's worth saving.│
  └─────────────────────────────────────────────────────────┘

Flow on every chat turn:
  1. load_user_memories(user_id, db)  → hydrate InMemoryStore from DB
  2. get_all_memories(user_id)        → inject into system prompt as context
  3. Agent runs — may call manage_memory tool to add/update/delete facts
  4. save_user_memories(user_id, db)  → write store back to DB
"""

import uuid
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from langgraph.store.memory import InMemoryStore

from app.db.models import UserMemoryDB

# ─────────────────────────────────────────────────────────
# Singleton store — shared across all requests in the process.
# One store for the whole server; namespaced per user.
# ─────────────────────────────────────────────────────────
_store = InMemoryStore()


def get_store() -> InMemoryStore:
    """Return the singleton store (used when creating LangMem tools)."""
    return _store


def _namespace(user_id: str) -> tuple:
    """Each user's memories live in their own namespace: ('memories', user_id)."""
    return ("memories", user_id)


# ─────────────────────────────────────────────────────────
# DB ↔ Store sync
# ─────────────────────────────────────────────────────────

async def load_user_memories(user_id: str, db: AsyncSession) -> None:
    """
    Load this user's memories from DB into the in-memory store.

    Call this BEFORE running the agent so it has access to past observations.
    If memories are already in the store (same server session), this is a no-op
    only for already-existing keys — any new DB entries will be added.
    """
    result = await db.execute(
        select(UserMemoryDB).where(UserMemoryDB.user_id == user_id)
    )
    row = result.scalar_one_or_none()
    if not row:
        return  # no memories yet — nothing to load

    ns = _namespace(user_id)
    for mem in row.memories:
        _store.put(ns, mem["key"], {"content": mem["content"]})


async def save_user_memories(user_id: str, db: AsyncSession) -> None:
    """
    Persist the current in-memory store to DB for this user.

    Call this AFTER the agent runs so any new memories it created are saved.
    Uses the same upsert pattern as save_history: update if row exists, create otherwise.
    """
    ns = _namespace(user_id)
    items = _store.search(ns)  # all memories for this user

    # Serialize to a list of dicts
    serialized = [
        {"key": item.key, "content": item.value.get("content", "")}
        for item in items
    ]

    result = await db.execute(
        select(UserMemoryDB).where(UserMemoryDB.user_id == user_id)
    )
    row = result.scalar_one_or_none()

    if row:
        row.memories = serialized
    else:
        row = UserMemoryDB(user_id=user_id)
        row.memories = serialized
        db.add(row)

    await db.flush()


# ─────────────────────────────────────────────────────────
# Reading memories for prompt injection
# ─────────────────────────────────────────────────────────

def get_all_memories(user_id: str) -> list[str]:
    """
    Return all stored memories for a user as a list of strings.

    Used to inject context into the system prompt at the start of
    each new session, so the agent doesn't start with a blank slate.

    Example output:
      ["Arjun dislikes noodles (had a bad experience)",
       "He has been enjoying Japanese food lately",
       "Prefers smaller portion sizes"]
    """
    ns = _namespace(user_id)
    items = _store.search(ns)
    return [item.value.get("content", "") for item in items if item.value.get("content")]


def make_memory_key() -> str:
    """Generate a unique key for a new memory entry."""
    return f"mem_{uuid.uuid4().hex[:8]}"
