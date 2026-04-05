"""
Database connection setup using SQLAlchemy (async).

Key concepts:
- engine: the connection to the database file
- SessionLocal: a factory that creates database sessions
- Base: parent class for all our DB table definitions
- get_db: a FastAPI dependency — gives each request its own DB session,
  then closes it when the request is done (using 'async with')

Why async?
FastAPI is async-first. Async DB means the server can handle many
requests at once without blocking on DB queries.
"""

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from app.config import settings

# Create the async engine (connection to the DB file/server)
engine = create_async_engine(
    settings.database_url,
    echo=settings.debug,  # prints SQL queries to console when debug=True (great for learning!)
)

# Session factory — call this to get a DB session
SessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,  # keep objects usable after commit
)


class Base(DeclarativeBase):
    """
    All DB table models inherit from this.
    SQLAlchemy uses it to know which classes are DB tables.
    """
    pass


async def get_db():
    """
    FastAPI dependency: provides a DB session per request.

    Usage in a route:
        @router.get("/users")
        async def list_users(db: AsyncSession = Depends(get_db)):
            ...

    The 'yield' makes this a context manager:
    - Code before yield: set up the session
    - yield: hand session to the route handler
    - Code after yield (finally): always close the session, even on error
    """
    async with SessionLocal() as session:
        try:
            yield session
            await session.commit()  # commit if no errors
        except Exception:
            await session.rollback()  # undo changes on error
            raise


async def create_tables():
    """
    Create all database tables defined in our models.
    Called once at app startup.
    """
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    print("✅ Database tables created")
