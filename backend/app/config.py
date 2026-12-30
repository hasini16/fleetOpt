"""Application configuration via Pydantic BaseSettings."""

from __future__ import annotations

from functools import lru_cache

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed environment settings shared by FastAPI API and Celery workers."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "FleetOpt Engine"
    environment: str = "development"
    log_level: str = "INFO"

    # Database & Redis
    database_url: str = Field(
        default="postgresql+asyncpg://fleetopt:fleetopt@localhost:5432/fleetopt"
    )
    sync_database_url: str = Field(
        default="postgresql+psycopg://fleetopt:fleetopt@localhost:5432/fleetopt"
    )
    redis_url: str = Field(default="redis://localhost:6379/0")
    celery_broker_url: str = Field(default="redis://localhost:6379/1")
    celery_result_backend: str = Field(default="redis://localhost:6379/2")
    celery_task_always_eager: bool = False

    # Security
    jwt_secret_key: str = Field(default="change-me-in-production-use-64-char-random-secret")
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 120

    # CORS
    cors_allowed_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Solver defaults
    default_time_limit_seconds: int = 30
    max_time_limit_seconds: int = 120
    distance_matrix_ttl_seconds: int = 3600

    @field_validator("database_url", mode="before")
    @classmethod
    def normalize_async_db_url(cls, value: str) -> str:
        """Ensure Render-style postgres:// URLs use asyncpg driver."""
        if isinstance(value, str):
            if value.startswith("postgres://"):
                return value.replace("postgres://", "postgresql+asyncpg://", 1)
            if value.startswith("postgresql://") and "+asyncpg" not in value:
                return value.replace("postgresql://", "postgresql+asyncpg://", 1)
        return value

    @field_validator("sync_database_url", mode="before")
    @classmethod
    def normalize_sync_db_url(cls, value: str) -> str:
        """Ensure sync SQLAlchemy/Alembic URLs use psycopg driver."""
        if isinstance(value, str):
            if value.startswith("postgres://"):
                return value.replace("postgres://", "postgresql+psycopg://", 1)
            if value.startswith("postgresql://") and "+psycopg" not in value:
                return value.replace("postgresql://", "postgresql+psycopg://", 1)
            if "+asyncpg" in value:
                return value.replace("+asyncpg", "+psycopg")
        return value

    @property
    def cors_origins_list(self) -> list[str]:
        """Parse comma-separated CORS origins into a clean list."""
        return [o.strip() for o in self.cors_allowed_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    """Return cached Settings singleton."""
    return Settings()
