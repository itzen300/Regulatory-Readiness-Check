"""Application settings, loaded from environment / .env."""
from __future__ import annotations

from datetime import date
from functools import lru_cache
from pathlib import Path

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[3]
_DEV_SECRET = "dev-only-insecure-secret-change-me-0123456789"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    environment: str = "development"  # development | test | production
    database_url: str = "sqlite:///./dpdpa.db"
    secret_key: str = _DEV_SECRET
    access_token_minutes: int = 60
    cors_origins: str = "http://localhost:5173"
    regulatory_data_dir: Path = REPO_ROOT / "regulatory-data"
    # Date the core DPDP Rules obligations commence (Rules 3, 5-16, 22, 23).
    core_commencement: date = date(2027, 5, 13)
    # Optional LLM for the assistant. Without a key the assistant is retrieval-only.
    anthropic_api_key: str | None = None
    llm_model: str = "claude-sonnet-5-5"
    login_max_failures: int = 5
    login_lockout_seconds: int = 900

    @property
    def is_production(self) -> bool:
        return self.environment == "production"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @model_validator(mode="after")
    def _check_prod_secrets(self) -> "Settings":
        if self.is_production and (self.secret_key == _DEV_SECRET or len(self.secret_key) < 32):
            raise ValueError("SECRET_KEY must be set to a random value of 32+ characters in production")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
