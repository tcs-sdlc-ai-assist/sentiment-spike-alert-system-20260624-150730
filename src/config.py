import os
from functools import lru_cache
from typing import Optional

from pydantic import BaseSettings, Field, PostgresDsn, validator

class Settings(BaseSettings):
    """
    Application configuration settings.
    """
    # Database
    DATABASE_URL: PostgresDsn = Field(..., env="DATABASE_URL")

    # Session
    SESSION_SECRET: str = Field(..., env="SESSION_SECRET")

    # Sentry (optional)
    SENTRY_DSN: Optional[str] = Field(default=None, env="SENTRY_DSN")

    # Alert defaults
    DEFAULT_ALERT_THRESHOLD: int = Field(default=5, env="DEFAULT_ALERT_THRESHOLD")
    DEFAULT_TIME_WINDOW_MINUTES: int = Field(default=60, env="DEFAULT_TIME_WINDOW_MINUTES")

    # Other environment
    ENVIRONMENT: str = Field(default="development", env="ENVIRONMENT")

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = True

    @validator("SESSION_SECRET")
    def session_secret_required(cls, v):
        if not v or len(v) < 16:
            raise ValueError("SESSION_SECRET must be set and at least 16 characters.")
        return v

    @validator("DEFAULT_ALERT_THRESHOLD")
    def threshold_range(cls, v):
        if v < 1 or v > 1000:
            raise ValueError("DEFAULT_ALERT_THRESHOLD must be between 1 and 1000.")
        return v

    @validator("DEFAULT_TIME_WINDOW_MINUTES")
    def time_window_range(cls, v):
        if v < 5 or v > 1440:
            raise ValueError("DEFAULT_TIME_WINDOW_MINUTES must be between 5 and 1440.")
        return v

@lru_cache()
def get_settings() -> Settings:
    """
    Cached settings instance.
    """
    return Settings()

# --- Exports ---
__all__ = [
    "Settings",
    "get_settings",
]