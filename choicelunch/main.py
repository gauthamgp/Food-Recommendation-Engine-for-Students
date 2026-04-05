"""
ChoiceLunch FastAPI Application — Entry Point

Run with:
    uv run uvicorn main:app --reload

Then open:
    http://localhost:8000/docs    ← Interactive API docs (Swagger UI)
    http://localhost:8000/redoc  ← Alternative docs
    http://localhost:8000/health ← Health check
"""

# Load .env into os.environ FIRST — before any LangChain imports read env vars
from dotenv import load_dotenv
load_dotenv()

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.db.database import create_tables
from app.api import users, menu, recommendations, chat, orders, graph_viz


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Runs at startup and shutdown.
    'yield' separates startup (before) from shutdown (after).
    """
    print(f"🚀 Starting {settings.app_name}...")
    await create_tables()  # Create DB tables if they don't exist
    print(f"✅ {settings.app_name} is ready!")
    yield
    print(f"👋 {settings.app_name} shutting down...")


# Create the FastAPI app
app = FastAPI(
    title=settings.app_name,
    description="AI-powered school lunch recommendation engine using knowledge graphs",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS middleware — allows browser-based frontends to call this API
# (in production, replace "*" with your actual frontend URL)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register route groups
app.include_router(users.router)
app.include_router(menu.router)
app.include_router(recommendations.router)
app.include_router(chat.router)
app.include_router(orders.router)
app.include_router(graph_viz.router)


# --- Basic endpoints ---

@app.get("/health", tags=["System"])
async def health_check():
    """Quick check that the server is running."""
    return {
        "status": "healthy",
        "app": settings.app_name,
        "env": settings.app_env,
        "llm_provider": settings.llm_provider,
    }


@app.get("/", tags=["System"])
async def root():
    """Welcome message with links to docs."""
    return {
        "message": f"Welcome to {settings.app_name} API",
        "docs": "/docs",
        "health": "/health",
    }
