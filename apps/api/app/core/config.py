"""Typed application settings loaded from environment variables."""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Server-side configuration for StudyNest API and workers."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../../.env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        hide_input_in_errors=True,
        extra="ignore",
    )

    app_env: Literal["development", "test", "staging", "production"] = "development"
    log_level: str = "INFO"

    api_host: str = "0.0.0.0"
    api_port: int = 8000
    allowed_origins: str = "http://localhost:3000"

    # Database (server-only)
    persistence: Literal["auto", "postgres", "memory"] = "auto"
    database_url: str | None = None
    database_migration_url: str | None = None

    # Supabase (server-only)
    supabase_url: str | None = None
    supabase_publishable_key: str | None = None
    supabase_jwks_url: str | None = None
    supabase_service_role_key: str | None = None

    # Redis & Celery (server-only)
    redis_url: str | None = None
    celery_broker_url: str | None = None
    celery_result_backend: str | None = None

    # Storage (server-only)
    storage_bucket: str = "studynest-private"
    storage_max_file_bytes: int = Field(default=26_214_400, ge=1024)

    # AI Providers (server-only)
    openai_api_key: str | None = None
    gemini_api_key: str | None = None
    ai_primary_provider: Literal["openai", "gemini", "mock"] = "gemini"
    ai_fallback_provider: Literal["openai", "gemini", "none"] = "none"
    ai_allowed_models: str = "gemini-3-flash-preview,gemini-3.5-flash-lite,gemini-3.1-flash-lite,gpt-4o-mini"
    gemini_model: str = "gemini-3-flash-preview"
    gemini_thinking_level: Literal["MINIMAL", "LOW", "MEDIUM", "HIGH"] = "MEDIUM"
    gemini_thinking_budget: int = Field(default=2048, ge=0, le=24576)
    default_embedding_profile: str = "e002_gemini"
    ai_monthly_cost_cap_usd: float = Field(default=50.0, ge=0.0)

    # Billing (server-only)
    billing_provider: Literal["sandbox", "stripe", "disabled"] = "sandbox"
    billing_secret_key: str | None = None
    billing_webhook_secret: str | None = None

    @field_validator(
        "database_url", "redis_url", "supabase_url", "supabase_service_role_key", "supabase_jwks_url", mode="before"
    )
    @classmethod
    def _empty_str_to_none(cls, value: object) -> object:
        if isinstance(value, str) and value.strip() == "":
            return None
        return value

    @property
    def embedding_profile(self) -> str:
        # Only Gemini has a live embedding adapter. Development databases may
        # still have the original scaffold profile selected.
        if self.app_env == "development" and self.database_url and self.persistence != "memory" and self.gemini_api_key:
            return "e002_gemini"
        return self.default_embedding_profile

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.allowed_origins.split(",") if o.strip()]

    @property
    def allowed_model_list(self) -> list[str]:
        return [m.strip() for m in self.ai_allowed_models.split(",") if m.strip()]

    @property
    def effective_celery_broker_url(self) -> str:
        return self.celery_broker_url or self.redis_url or "memory://"

    @property
    def effective_celery_result_backend(self) -> str:
        return self.celery_result_backend or self.redis_url or "cache+memory://"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached Settings instance."""
    return Settings()
