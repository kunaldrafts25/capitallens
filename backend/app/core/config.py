"""Application configuration loaded from environment variables."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


def get_repo_root() -> Path:
    """Resolve the repository root directory (parent of backend/)."""
    return Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    """Runtime settings for CapitalLens FastAPI backend."""

    app_name: str = "CapitalLens"
    app_env: str = "development"
    log_level: str = "INFO"
    api_prefix: str = "/api/v1"
    cors_origins: str = "http://127.0.0.1:5173,http://localhost:5173"
    database_url: str = "sqlite:///./capitallens.db"
    default_currency: str = "INR"
    default_hurdle_rate: float = 0.12
    monte_carlo_default_seed: int = 42
    monte_carlo_max_iterations: int = 50000
    max_upload_bytes: int = 2 * 1024 * 1024
    auto_migrate_on_startup: bool = True
    auto_seed_on_startup: bool = True
    research_dir: str | None = None

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def resolved_research_dir(self) -> Path:
        if self.research_dir:
            return Path(self.research_dir)
        return get_repo_root() / "research"


@lru_cache
def get_settings() -> Settings:
    """Return cached settings singleton."""
    return Settings()
