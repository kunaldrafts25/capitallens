"""Programmatic Alembic migration runner for startup initialization and tests."""

from __future__ import annotations

from pathlib import Path

from alembic import command
from alembic.config import Config

from app.core.config import get_settings


def get_backend_root() -> Path:
    """Return path to backend/ directory containing alembic.ini and migrations/."""
    return Path(__file__).resolve().parents[2]


def run_alembic_upgrade(database_url: str | None = None) -> None:
    """Apply all pending Alembic migrations up to head."""
    backend_dir = get_backend_root()
    cfg = Config(str(backend_dir / "alembic.ini"))
    cfg.set_main_option("script_location", str(backend_dir / "migrations"))
    cfg.attributes["configure_logger"] = False
    target_url = database_url or get_settings().database_url
    # Escape % characters required by Python ConfigParser interpolation
    cfg.set_main_option("sqlalchemy.url", target_url.replace("%", "%%"))
    command.upgrade(cfg, "head")
