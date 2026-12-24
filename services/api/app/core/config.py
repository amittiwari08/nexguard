"""Application settings, read from environment variables or services/api/.env."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

API_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Every field can be overridden with a NEXGUARD_-prefixed variable."""

    model_config = SettingsConfigDict(
        env_prefix="NEXGUARD_",
        env_file=API_ROOT / ".env",
        extra="ignore",
    )

    app_name: str = "NexGuard API"
    app_version: str = "0.3.0"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    # In the environment this is a JSON list: ["http://localhost:3000"]
    cors_origins: list[str] = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ]
    max_upload_bytes: int = Field(default=25 * 1024 * 1024, gt=0)


@lru_cache
def get_settings() -> Settings:
    """Return one shared Settings instance; tests may override this dependency."""
    return Settings()
