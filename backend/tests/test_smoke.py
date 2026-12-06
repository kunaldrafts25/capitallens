"""Smoke tests for CapitalLens FastAPI startup, migrations, seeding, and health."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.core.database import reset_engine_cache
from app.main import create_app


def test_health_and_startup_migrations_and_seeding(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db_file = tmp_path / "smoke_startup.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_file.as_posix()}")
    get_settings.cache_clear()
    reset_engine_cache()

    try:
        app = create_app()
        with TestClient(app) as client:
            health = client.get("/api/v1/health")
            assert health.status_code == 200
            payload = health.json()
            assert payload["status"] == "ok"
            assert payload["app"] == "CapitalLens"
            assert payload["database"] == "sqlite"
            assert payload["database_connected"] is True

            projects_resp = client.get("/api/v1/projects")
            assert projects_resp.status_code == 200
            projects = projects_resp.json()
            assert len(projects) == 3
            assert all(p["is_hypothetical"] is True for p in projects)
            codes = {p["code"] for p in projects}
            assert codes == {"BENCH-SIMPLIFIED", "BENCH-MODE-B", "BENCH-ALT-CLOUD"}
    finally:
        reset_engine_cache()
        get_settings.cache_clear()
