FROM python:3.11-slim

WORKDIR /app

# Install uv for fast dependency resolution
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

# Copy dependency files first to leverage Docker cache
COPY pyproject.toml uv.lock ./

# Install the application dependencies into the system environment
RUN uv sync --frozen --no-cache

# Copy the rest of the application
COPY . .

# Expose port and run uvicorn through the uv environment
EXPOSE 8000
CMD ["/app/.venv/bin/uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
