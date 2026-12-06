"""CapitalLens FastAPI application factory and lifespan lifecycle."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import __version__
from app.api.v1.router import api_v1_router
from app.core.config import get_settings
from app.core.database import db_session_scope
from app.core.exceptions import register_exception_handlers
from app.core.migrations import run_alembic_upgrade
from app.services import ensure_seeded_if_empty


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Run Alembic migrations and idempotently seed canonical hypothetical projects on startup."""
    settings = get_settings()
    if settings.auto_migrate_on_startup:
        run_alembic_upgrade(settings.database_url)
    if settings.auto_seed_on_startup:
        with db_session_scope(settings.database_url) as db:
            ensure_seeded_if_empty(db)
    yield


def create_app() -> FastAPI:
    """Construct and configure the CapitalLens FastAPI application instance."""
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version=__version__,
        description="Intelligent Capital Budgeting and Investment Decision Support API",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(app)
    app.include_router(api_v1_router, prefix=settings.api_prefix)
    return app


app = create_app()
