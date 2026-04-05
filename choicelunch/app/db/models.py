"""
SQLAlchemy ORM models — these define actual database tables.

Difference from Pydantic models:
- Pydantic models (app/models/) = data validation & API shapes
- SQLAlchemy models (here)      = database table structure

SQLAlchemy maps Python classes → SQL tables automatically.
We store lists (allergens, ingredients) as JSON strings in SQLite.
In PostgreSQL, we'd use native Array or JSONB columns.
"""

import json
import uuid
from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.database import Base


def generate_id() -> str:
    """Generate a short unique ID for each record."""
    return str(uuid.uuid4())


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


class UserDB(Base):
    """
    'users' table in the database.

    Each row = one child's profile + parent contact info.
    Allergens and preferences stored as JSON strings (simple, portable).
    """
    __tablename__ = "users"

    # Primary key
    user_id: Mapped[str] = mapped_column(String, primary_key=True, default=generate_id)

    # Child info
    child_name: Mapped[str] = mapped_column(String(50), nullable=False)
    school: Mapped[str] = mapped_column(String(100), nullable=False)
    grade: Mapped[int] = mapped_column(Integer, nullable=False)

    # Parent info
    parent_email: Mapped[str] = mapped_column(String(200), unique=True, nullable=False)
    parent_name: Mapped[str] = mapped_column(String(100), nullable=False)

    # Dietary profile stored as JSON string, e.g. '["peanuts", "dairy"]'
    allergens_json: Mapped[str] = mapped_column(Text, default="[]")
    flavor_preferences_json: Mapped[str] = mapped_column(Text, default="[]")
    dietary_preference: Mapped[str] = mapped_column(String(50), default="none")

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now_utc, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now_utc, onupdate=now_utc
    )

    # Helper properties to get lists from JSON strings
    @property
    def allergens(self) -> list[str]:
        return json.loads(self.allergens_json or "[]")

    @allergens.setter
    def allergens(self, value: list[str]):
        self.allergens_json = json.dumps(value)

    @property
    def flavor_preferences(self) -> list[str]:
        return json.loads(self.flavor_preferences_json or "[]")

    @flavor_preferences.setter
    def flavor_preferences(self, value: list[str]):
        self.flavor_preferences_json = json.dumps(value)

    def __repr__(self):
        return f"<User {self.child_name} @ {self.school}>"


class MenuItemDB(Base):
    """
    'menu_items' table.

    Each row = one food item that ChoiceLunch offers.
    This is also a node in our knowledge graph.
    """
    __tablename__ = "menu_items"

    item_id: Mapped[str] = mapped_column(String, primary_key=True, default=generate_id)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="")
    category: Mapped[str] = mapped_column(String(50), nullable=False)  # entree/side/drink/dessert
    cuisine: Mapped[str] = mapped_column(String(50), nullable=False)
    spice_level: Mapped[int] = mapped_column(Integer, default=1)
    ingredients_json: Mapped[str] = mapped_column(Text, default="[]")
    allergens_json: Mapped[str] = mapped_column(Text, default="[]")
    is_vegetarian: Mapped[bool] = mapped_column(Boolean, default=False)
    is_vegan: Mapped[bool] = mapped_column(Boolean, default=False)
    is_available: Mapped[bool] = mapped_column(Boolean, default=True)
    price_cents: Mapped[int] = mapped_column(Integer, default=0)
    prep_time_minutes: Mapped[int] = mapped_column(Integer, default=10)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now_utc, server_default=func.now()
    )

    @property
    def ingredients(self) -> list[str]:
        return json.loads(self.ingredients_json or "[]")

    @ingredients.setter
    def ingredients(self, value: list[str]):
        self.ingredients_json = json.dumps(value)

    @property
    def allergens(self) -> list[str]:
        return json.loads(self.allergens_json or "[]")

    @allergens.setter
    def allergens(self, value: list[str]):
        self.allergens_json = json.dumps(value)

    def __repr__(self):
        return f"<MenuItem {self.name}>"


class ConversationDB(Base):
    """
    'conversations' table — stores the back-and-forth message history
    for each user's chat session.

    Why store in DB?
      - Survives server restarts (unlike in-memory dicts)
      - Lets us resume a conversation later
      - One row per user — we overwrite messages_json each time

    messages_json stores a list like:
      [
        {"role": "user",      "content": "What should Arjun eat?"},
        {"role": "assistant", "content": "Here are some options..."},
        {"role": "user",      "content": "What about vegetarian?"},
        ...
      ]
    """
    __tablename__ = "conversations"

    conversation_id: Mapped[str] = mapped_column(String, primary_key=True, default=generate_id)
    user_id: Mapped[str] = mapped_column(String, nullable=False, unique=True)  # one session per user
    messages_json: Mapped[str] = mapped_column(Text, default="[]")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now_utc, onupdate=now_utc
    )

    @property
    def messages(self) -> list[dict]:
        """Return messages as a Python list of dicts."""
        return json.loads(self.messages_json or "[]")

    @messages.setter
    def messages(self, value: list[dict]):
        """Save messages list as a JSON string."""
        self.messages_json = json.dumps(value)

    def __repr__(self):
        return f"<Conversation user={self.user_id} turns={len(self.messages)}>"


class UserMemoryDB(Base):
    """
    'user_memories' table — persists LangMem memories between server restarts.

    LangMem keeps an in-memory store during a server session.
    This table is the durable backup: we load memories from here at the
    start of each conversation and save any new ones after each turn.

    Each row = one user's full set of memories, stored as a JSON list:
      [
        {"key": "mem_abc123", "content": "Arjun dislikes noodles"},
        {"key": "mem_xyz456", "content": "Prefers Japanese cuisine lately"},
        ...
      ]
    """
    __tablename__ = "user_memories"

    user_id:      Mapped[str]      = mapped_column(String, primary_key=True)
    memories_json: Mapped[str]     = mapped_column(Text, default="[]")
    updated_at:   Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now_utc, onupdate=now_utc
    )

    @property
    def memories(self) -> list[dict]:
        return json.loads(self.memories_json or "[]")

    @memories.setter
    def memories(self, value: list[dict]):
        self.memories_json = json.dumps(value)

    def __repr__(self):
        return f"<UserMemory user={self.user_id} count={len(self.memories)}>"


class OrderDB(Base):
    """
    'orders' table — tracks what each user has ordered.

    This is the source of truth for the knowledge graph edge:
    [user] —[ordered]→ [menu_item]
    """
    __tablename__ = "orders"

    order_id: Mapped[str] = mapped_column(String, primary_key=True, default=generate_id)
    user_id: Mapped[str] = mapped_column(String, nullable=False)  # FK to users
    item_id: Mapped[str] = mapped_column(String, nullable=False)  # FK to menu_items
    ordered_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now_utc
    )
    # Optional: explicit feedback (1-5 stars), None = no rating given
    rating: Mapped[int | None] = mapped_column(Integer, nullable=True)

    def __repr__(self):
        return f"<Order user={self.user_id} item={self.item_id}>"
