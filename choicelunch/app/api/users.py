"""
User API routes — signup, profile fetch, preference updates.

FastAPI automatically:
- Validates request body against UserSignupRequest
- Returns 422 with details if validation fails
- Generates Swagger docs at /docs
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.db.database import get_db
from app.db.models import UserDB
from app.models.user import (
    UserSignupRequest,
    UserPreferenceUpdateRequest,
    UserResponse,
)

# APIRouter groups related routes together
# All routes here will be prefixed with /users (set in main.py)
router = APIRouter(prefix="/users", tags=["Users"])


@router.post("/signup", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def signup(request: UserSignupRequest, db: AsyncSession = Depends(get_db)):
    """
    Register a new child profile.

    FastAPI will:
    1. Parse the JSON body
    2. Validate it against UserSignupRequest
    3. Inject a DB session via Depends(get_db)
    4. Return UserResponse (excludes internal fields)
    """
    # Check if email already exists
    result = await db.execute(
        select(UserDB).where(UserDB.parent_email == request.parent_email)
    )
    existing = result.scalar_one_or_none()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Account with email {request.parent_email} already exists"
        )

    # Create DB record
    user = UserDB(
        child_name=request.child_name,
        school=request.school,
        grade=request.grade,
        parent_email=request.parent_email,
        parent_name=request.parent_name,
        dietary_preference=request.dietary_preference.value,
    )
    # Use the property setters to serialize lists to JSON
    user.allergens = [a.value for a in request.allergens]
    user.flavor_preferences = [f.value for f in request.flavor_preferences]

    db.add(user)
    await db.flush()  # flush to get the generated user_id before commit

    # Build response — map DB fields to Pydantic response model
    return _to_response(user)


@router.get("/{user_id}", response_model=UserResponse)
async def get_user(user_id: str, db: AsyncSession = Depends(get_db)):
    """Fetch a user's profile by their ID."""
    user = await _get_or_404(user_id, db)
    return _to_response(user)


@router.get("/by-email/{email}", response_model=UserResponse)
async def get_user_by_email(email: str, db: AsyncSession = Depends(get_db)):
    """Fetch a user by parent email (useful for login lookup)."""
    result = await db.execute(select(UserDB).where(UserDB.parent_email == email))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return _to_response(user)


@router.patch("/{user_id}/preferences", response_model=UserResponse)
async def update_preferences(
    user_id: str,
    request: UserPreferenceUpdateRequest,
    db: AsyncSession = Depends(get_db),
):
    """Update a user's dietary preferences (allergens, flavor prefs, diet type)."""
    user = await _get_or_404(user_id, db)

    if request.allergens is not None:
        user.allergens = [a.value for a in request.allergens]
    if request.flavor_preferences is not None:
        user.flavor_preferences = [f.value for f in request.flavor_preferences]
    if request.dietary_preference is not None:
        user.dietary_preference = request.dietary_preference.value

    await db.flush()
    return _to_response(user)


@router.get("/", response_model=list[UserResponse])
async def list_users(db: AsyncSession = Depends(get_db)):
    """List all users (admin/dev use — would be protected in production)."""
    result = await db.execute(select(UserDB))
    users = result.scalars().all()
    return [_to_response(u) for u in users]


# --- Helpers ---

async def _get_or_404(user_id: str, db: AsyncSession) -> UserDB:
    """Fetch user by ID or raise 404."""
    result = await db.execute(select(UserDB).where(UserDB.user_id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail=f"User {user_id} not found")
    return user


def _to_response(user: UserDB) -> UserResponse:
    """Convert a DB model to the API response model."""
    from app.models.user import AllergenType, FlavorPreference, DietaryPreference
    return UserResponse(
        user_id=user.user_id,
        child_name=user.child_name,
        school=user.school,
        grade=user.grade,
        parent_email=user.parent_email,
        parent_name=user.parent_name,
        allergens=[AllergenType(a) for a in user.allergens],
        flavor_preferences=[FlavorPreference(f) for f in user.flavor_preferences],
        dietary_preference=DietaryPreference(user.dietary_preference),
        created_at=user.created_at,
    )
