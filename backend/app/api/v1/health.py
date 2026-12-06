"""Health check endpoint verifying API & database connectivity."""

from __future__ import annotations

from fastapi import APIRouter

from app import __version__
from app.api.v1.deps import DbSession
from app.core.config import get_settings
from app.core.database import check_database_health
from app.core.exceptions import AppError
from app.schemas import HealthResponse

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
def health_check(db: DbSession) -> HealthResponse:
    """Verify service availability and live database connectivity."""
    settings = get_settings()
    try:
        connected = check_database_health(db)
    except Exception as exc:
        raise AppError(
            status_code=503,
            code="DATABASE_UNAVAILABLE",
            message="Database connectivity check failed.",
            details=[{"reason": str(exc)}],
        ) from exc

    db_kind = "sqlite" if settings.database_url.lower().startswith("sqlite") else "postgresql"
    return HealthResponse(
        status="ok" if connected else "degraded",
        app=settings.app_name,
        version=__version__,
        database=db_kind,
        database_connected=connected,
    )
