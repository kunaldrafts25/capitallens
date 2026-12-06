"""Repository layer for audit logs."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.audit import AuditLogModel


class AuditRepository:
    """Persists and queries immutable project/system audit trail records."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def log_event(
        self,
        *,
        action: str,
        entity_type: str,
        entity_id: str | None = None,
        project_id: str | None = None,
        details: dict[str, Any] | None = None,
    ) -> AuditLogModel:
        """Record an audit log entry inside the active transaction."""
        entry = AuditLogModel(
            project_id=project_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            details_json=details or {},
            created_at=datetime.now(UTC),
        )
        self.db.add(entry)
        self.db.flush()
        return entry

    def list_for_project(
        self,
        project_id: str,
        *,
        skip: int = 0,
        limit: int = 50,
    ) -> list[AuditLogModel]:
        """Return paginated audit logs for a project ordered newest first."""
        stmt = (
            select(AuditLogModel)
            .where(AuditLogModel.project_id == project_id)
            .order_by(AuditLogModel.created_at.desc())
            .offset(skip)
            .limit(limit)
        )
        return list(self.db.execute(stmt).scalars().all())
