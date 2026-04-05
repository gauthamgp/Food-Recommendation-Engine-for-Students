"""
App configuration — reads from .env file using pydantic-settings.

How it works:
- pydantic-settings reads environment variables / .env file automatically
- Any variable defined here gets validated and typed by Pydantic
- Import `settings` anywhere in the app to access config values
"""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # App info
    app_name: str = "ChoiceLunch"
    app_env: str = "development"
    debug: bool = True

    # Database
    database_url: str = "sqlite+aiosqlite:///./choicelunch.db"

    # LLM provider selection
    llm_provider: str = "claude"  # "claude" or "openai"
    claude_model: str = "claude-sonnet-4-6"
    openai_model: str = "gpt-4o"

    # API Keys (read from .env)
    anthropic_api_key: str = ""
    openai_api_key: str = ""

    # Tell pydantic-settings to load from .env file
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",  # ignore unknown env vars
    )


# Single shared instance — import this everywhere
settings = Settings()
