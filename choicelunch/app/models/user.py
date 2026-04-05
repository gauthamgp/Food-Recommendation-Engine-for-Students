"""
User data models using Pydantic.

Pydantic validates data automatically:
- Wrong type? → raises clear error
- Missing required field? → raises clear error
- Extra fields? → ignored (safe)

These models are used for:
1. API request/response validation (FastAPI uses these)
2. Database schema definition (SQLAlchemy uses these shapes)
3. Knowledge graph node attributes
"""

from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, EmailStr, Field


# --- Enums: fixed set of allowed values ---

class AllergenType(str, Enum):
    """Common food allergens. 'str' means the enum value is a plain string."""
    PEANUTS = "peanuts"
    TREE_NUTS = "tree_nuts"
    DAIRY = "dairy"
    EGGS = "eggs"
    GLUTEN = "gluten"
    SOY = "soy"
    SHELLFISH = "shellfish"
    FISH = "fish"
    SESAME = "sesame"


class FlavorPreference(str, Enum):
    """Taste preferences a user can select."""
    SPICY = "spicy"
    MILD = "mild"
    SWEET = "sweet"
    SAVORY = "savory"
    SOUR = "sour"
    TANGY = "tangy"
    NEUTRAL = "neutral"


class DietaryPreference(str, Enum):
    """Dietary restrictions / lifestyle choices."""
    VEGETARIAN = "vegetarian"
    VEGAN = "vegan"
    HALAL = "halal"
    KOSHER = "kosher"
    NONE = "none"


# --- Request Models: what the API *receives* ---

class UserSignupRequest(BaseModel):
    """
    Data a parent sends when creating their child's profile.
    FastAPI will automatically validate this against incoming JSON.
    """
    # Child info
    child_name: str = Field(..., min_length=1, max_length=50, description="Child's first name")
    school: str = Field(..., min_length=1, max_length=100, description="School name")
    grade: int = Field(..., ge=1, le=12, description="Grade level (1-12)")

    # Parent contact
    parent_email: str = Field(..., description="Parent's email for login")
    parent_name: str = Field(..., min_length=1, max_length=100)

    # Dietary profile (optional at signup — can be updated later)
    allergens: list[AllergenType] = Field(default=[], description="List of allergens to avoid")
    flavor_preferences: list[FlavorPreference] = Field(default=[], description="Taste preferences")
    dietary_preference: DietaryPreference = Field(default=DietaryPreference.NONE)

    class Config:
        # Show example in API docs (Swagger UI)
        json_schema_extra = {
            "example": {
                "child_name": "Arjun",
                "school": "Sunnyvale Elementary",
                "grade": 4,
                "parent_email": "parent@example.com",
                "parent_name": "Priya Sharma",
                "allergens": ["peanuts", "dairy"],
                "flavor_preferences": ["spicy", "savory"],
                "dietary_preference": "none"
            }
        }


class UserPreferenceUpdateRequest(BaseModel):
    """Update a user's taste preferences after signup."""
    allergens: Optional[list[AllergenType]] = None
    flavor_preferences: Optional[list[FlavorPreference]] = None
    dietary_preference: Optional[DietaryPreference] = None


# --- Response Models: what the API *sends back* ---

class UserResponse(BaseModel):
    """
    What we return after creating/fetching a user.
    Note: we never return passwords or internal DB IDs.
    """
    user_id: str
    child_name: str
    school: str
    grade: int
    parent_email: str
    parent_name: str
    allergens: list[AllergenType]
    flavor_preferences: list[FlavorPreference]
    dietary_preference: DietaryPreference
    created_at: datetime

    # Allow reading from SQLAlchemy ORM objects directly
    model_config = {"from_attributes": True}
