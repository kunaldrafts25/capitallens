"""SQLAlchemy 2 database engine, session management, and pragma configuration."""

from __future__ import annotations

import sqlite3
from collections.abc import Generator
from contextlib import contextmanager
from typing import Any

from sqlalchemy import Engine, create_engine, event, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import get_settings


class Base(DeclarativeBase):
    """Declarative base for all CapitalLens ORM models."""


def _is_sqlite_url(database_url: str) -> bool:
    return database_url.lower().startswith("sqlite")


def _configure_sqlite_connection(dbapi_connection: Any, _connection_record: Any) -> None:
    """Enforce SQLite foreign key constraints and busy timeout on every connection."""
    if isinstance(dbapi_connection, sqlite3.Connection):
        cursor = dbapi_connection.cursor()
        try:
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.execute("PRAGMA busy_timeout=5000")
        finally:
            cursor.close()


def create_engine_from_url(database_url: str) -> Engine:
    """Create a SQLAlchemy 2 Engine supporting both SQLite and PostgreSQL."""
    if _is_sqlite_url(database_url):
        kwargs: dict[str, Any] = {
            "connect_args": {"check_same_thread": False},
            "future": True,
        }
        if database_url.rstrip("/") in {"sqlite://", "sqlite:///:memory:"}:
            kwargs["poolclass"] = StaticPool
        engine = create_engine(database_url, **kwargs)
        event.listen(engine, "connect", _configure_sqlite_connection)
        return engine

    return create_engine(database_url, pool_pre_ping=True, future=True)


_engine_cache: dict[str, Engine] = {}
_session_factory_cache: dict[str, sessionmaker[Session]] = {}


def get_engine(database_url: str | None = None) -> Engine:
    """Return cached Engine for the configured or specified database URL."""
    url = database_url or get_settings().database_url
    engine = _engine_cache.get(url)
    if engine is None:
        engine = create_engine_from_url(url)
        _engine_cache[url] = engine
    return engine


def get_session_factory(database_url: str | None = None) -> sessionmaker[Session]:
    """Return cached sessionmaker bound to the active database URL."""
    url = database_url or get_settings().database_url
    factory = _session_factory_cache.get(url)
    if factory is None:
        factory = sessionmaker(
            bind=get_engine(url),
            autoflush=False,
            autocommit=False,
            expire_on_commit=False,
            class_=Session,
        )
        _session_factory_cache[url] = factory
    return factory


def reset_engine_cache() -> None:
    """Dispose and clear cached engines/sessionmakers (primarily for tests)."""
    for engine in _engine_cache.values():
        engine.dispose()
    _engine_cache.clear()
    _session_factory_cache.clear()


def get_db() -> Generator[Session]:
    """FastAPI dependency yielding a transactional database session."""
    session_factory = get_session_factory()
    db = session_factory()
    try:
        yield db
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


@contextmanager
def db_session_scope(database_url: str | None = None) -> Generator[Session]:
    """Context manager for non-request transactional work (startup seeding, scripts)."""
    session_factory = get_session_factory(database_url)
    db = session_factory()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def check_database_health(db: Session) -> bool:
    """Execute a lightweight query to verify DB connectivity."""
    result = db.execute(text("SELECT 1")).scalar()
    return result == 1
