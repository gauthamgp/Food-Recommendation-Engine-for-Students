"""
Menu item data models.

These define the shape of food items in our system.
A menu item is a node in our knowledge graph — its attributes
(flavor, allergens, cuisine) become edges to other nodes.
"""

from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class CuisineType(str, Enum):
    """Cuisine categories for grouping menu items."""
    INDIAN = "indian"
    CHINESE = "chinese"
    MEXICAN = "mexican"
    AMERICAN = "american"
    MEDITERRANEAN = "mediterranean"
    JAPANESE = "japanese"
    THAI = "thai"
    ITALIAN = "italian"
    FUSION = "fusion"


class SpiceLevel(int, Enum):
    """
    Spice level on a scale of 1-5.
    Using int enum so we can do comparisons: SpiceLevel.MILD < SpiceLevel.HOT
    """
    NONE = 1
    MILD = 2
    MEDIUM = 3
    HOT = 4
    VERY_HOT = 5


class FoodCategory(str, Enum):
    """Whether this is a main dish or a side."""
    ENTREE = "entree"
    SIDE = "side"
    DRINK = "drink"
    DESSERT = "dessert"


# --- Request Models ---

class MenuItemCreate(BaseModel):
    """Schema for adding a new menu item (used by admin/seed scripts)."""
    name: str = Field(..., min_length=1, max_length=100)
    description: str = Field(..., max_length=500)
    category: FoodCategory
    cuisine: CuisineType
    spice_level: SpiceLevel = SpiceLevel.NONE
    ingredients: list[str] = Field(default=[], description="List of ingredient names")
    allergens: list[str] = Field(default=[], description="Allergens present in this item")
    is_vegetarian: bool = False
    is_vegan: bool = False
    is_available: bool = True
    price_cents: int = Field(..., ge=0, description="Price in cents, e.g. 550 = $5.50")
    prep_time_minutes: int = Field(default=10, ge=1, le=60)

    class Config:
        json_schema_extra = {
            "example": {
                "name": "Gobi Manchurian",
                "description": "Crispy cauliflower florets tossed in a tangy, spicy Indo-Chinese sauce",
                "category": "entree",
                "cuisine": "indian",
                "spice_level": 3,
                "ingredients": ["cauliflower", "soy sauce", "ginger", "garlic", "chili"],
                "allergens": ["soy", "gluten"],
                "is_vegetarian": True,
                "is_vegan": True,
                "is_available": True,
                "price_cents": 650,
                "prep_time_minutes": 8
            }
        }


# --- Response Models ---

class MenuItemResponse(BaseModel):
    """What we return when someone fetches a menu item."""
    item_id: str
    name: str
    description: str
    category: FoodCategory
    cuisine: CuisineType
    spice_level: SpiceLevel
    ingredients: list[str]
    allergens: list[str]
    is_vegetarian: bool
    is_vegan: bool
    is_available: bool
    price_cents: int
    prep_time_minutes: int

    model_config = {"from_attributes": True}


class MenuItemWithPairings(MenuItemResponse):
    """Extended response that includes pairing suggestions (from knowledge graph)."""
    pairs_well_with: list["MenuItemResponse"] = []
    pairing_reason: str = ""
