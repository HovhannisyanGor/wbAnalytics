"""Application settings, loaded from environment / .env (Pydantic v2)."""

from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    # --- Database ---
    database_url: str = "postgresql+psycopg2://wb:wb@localhost:5432/wb"

    # --- Redis / Celery ---
    redis_url: str = "redis://localhost:6379/0"
    celery_broker_url: str = "redis://localhost:6379/1"
    celery_result_backend: str = "redis://localhost:6379/2"

    # --- JWT auth ---
    jwt_secret: str = "change-me-in-production"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 7

    # --- Sales estimation ---
    # Share of buyers who leave a review (~0.03–0.07). Used by the
    # "by reviews" estimate. Configurable; default 0.05.
    conversion_rate: float = 0.05

    # --- WB scraping ---
    wb_dest: int = -1257786          # Moscow region (fixed for comparable stock)
    wb_proxy: str | None = None      # e.g. "http://user:pass@host:port"; optional
    collect_delay_min: float = 2.0   # seconds, jitter between batch requests
    collect_delay_max: float = 8.0

    # --- CORS ---
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
