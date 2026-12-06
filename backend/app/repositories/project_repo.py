"""Repository layer for projects, assumptions, and valuation snapshots."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.models.analysis import ValuationSnapshotModel
from app.models.project import ProjectAssumptionsModel, ProjectModel


class ProjectRepository:
    """Encapsulates persistence operations for projects and valuation snapshots."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def list_projects(
        self,
        *,
        skip: int = 0,
        limit: int = 100,
        search: str | None = None,
        category: str | None = None,
    ) -> tuple[list[ProjectModel], int]:
        """Return paginated projects ordered with canonical benchmarks first."""
        stmt = select(ProjectModel).options(joinedload(ProjectModel.assumptions))
        count_stmt = select(func.count(ProjectModel.id))

        if search:
            pattern = f"%{search.strip()}%"
            filter_expr = or_(
                ProjectModel.name.ilike(pattern),
                ProjectModel.description.ilike(pattern),
                ProjectModel.category.ilike(pattern),
                ProjectModel.code.ilike(pattern),
            )
            stmt = stmt.where(filter_expr)
            count_stmt = count_stmt.where(filter_expr)

        if category:
            stmt = stmt.where(ProjectModel.category == category)
            count_stmt = count_stmt.where(ProjectModel.category == category)

        total = int(self.db.execute(count_stmt).scalar_one())
        rows = (
            self.db.execute(
                stmt.order_by(ProjectModel.is_benchmark.desc(), ProjectModel.created_at.asc())
                .offset(skip)
                .limit(limit)
            )
            .scalars()
            .unique()
            .all()
        )
        return list(rows), total

    def get_by_id(self, project_id: str) -> ProjectModel | None:
        """Fetch a single project with assumptions, wacc_config, and scenarios."""
        stmt = (
            select(ProjectModel)
            .where(ProjectModel.id == project_id)
            .options(
                joinedload(ProjectModel.assumptions),
                joinedload(ProjectModel.wacc_config),
                joinedload(ProjectModel.scenarios),
            )
        )
        return self.db.execute(stmt).scalars().unique().first()

    def get_by_code(self, code: str) -> ProjectModel | None:
        """Fetch a project by its unique/human-readable project code."""
        stmt = (
            select(ProjectModel)
            .where(ProjectModel.code == code)
            .options(
                joinedload(ProjectModel.assumptions),
                joinedload(ProjectModel.wacc_config),
                joinedload(ProjectModel.scenarios),
            )
        )
        return self.db.execute(stmt).scalars().unique().first()

    def create_project(
        self,
        *,
        project_fields: dict[str, Any],
        assumptions_fields: dict[str, Any],
        config_hash: str,
        is_locked: bool = False,
    ) -> ProjectModel:
        """Create a new project and its 1-to-1 assumptions record."""
        now = datetime.now(UTC)
        project = ProjectModel(
            **project_fields,
            is_locked=is_locked,
            config_hash=config_hash,
            created_at=now,
            updated_at=now,
        )
        assumptions_data = dict(assumptions_fields)
        overrides = assumptions_data.pop("annual_overrides", [])
        assumptions = ProjectAssumptionsModel(
            **assumptions_data,
            annual_overrides_json=overrides,
            updated_at=now,
        )
        project.assumptions = assumptions
        self.db.add(project)
        self.db.flush()
        return project

    def update_project(
        self,
        project: ProjectModel,
        *,
        metadata_updates: dict[str, Any],
        assumptions_updates: dict[str, Any] | None,
        config_hash: str | None = None,
    ) -> ProjectModel:
        """Update project metadata and/or assumptions."""
        now = datetime.now(UTC)
        for key, value in metadata_updates.items():
            setattr(project, key, value)

        if assumptions_updates is not None and project.assumptions is not None:
            for key, value in assumptions_updates.items():
                if key == "annual_overrides":
                    project.assumptions.annual_overrides_json = value
                else:
                    setattr(project.assumptions, key, value)
            project.assumptions.updated_at = now

        if config_hash is not None:
            project.config_hash = config_hash
        project.updated_at = now
        self.db.flush()
        return project

    def delete_project(self, project: ProjectModel) -> None:
        """Delete a project (cascading to child records)."""
        self.db.delete(project)
        self.db.flush()

    def save_valuation_snapshot(
        self,
        *,
        project_id: str,
        config_hash: str,
        summary_dict: dict[str, Any],
        result_dict: dict[str, Any],
    ) -> ValuationSnapshotModel:
        """Persist a computed valuation snapshot tagged with the current config_hash."""
        snapshot = ValuationSnapshotModel(
            project_id=project_id,
            config_hash=config_hash,
            npv=float(summary_dict["npv"]),
            irr=summary_dict.get("irr"),
            irr_status=str(summary_dict["irr_status"]),
            mirr=summary_dict.get("mirr"),
            profitability_index=summary_dict.get("profitability_index"),
            simple_payback_years=summary_dict.get("simple_payback_years"),
            discounted_payback_years=summary_dict.get("discounted_payback_years"),
            total_roi=summary_dict.get("total_roi"),
            annualized_roi=summary_dict.get("annualized_roi"),
            summary_json=summary_dict,
            result_json=result_dict,
            created_at=datetime.now(UTC),
        )
        self.db.add(snapshot)
        self.db.flush()
        return snapshot

    def get_latest_valuation_snapshot(
        self,
        project_id: str,
        *,
        config_hash: str | None = None,
    ) -> ValuationSnapshotModel | None:
        """Fetch the most recent valuation snapshot (optionally matching config_hash)."""
        stmt = select(ValuationSnapshotModel).where(ValuationSnapshotModel.project_id == project_id)
        if config_hash is not None:
            stmt = stmt.where(ValuationSnapshotModel.config_hash == config_hash)
        stmt = stmt.order_by(ValuationSnapshotModel.created_at.desc()).limit(1)
        return self.db.execute(stmt).scalars().first()

    def get_latest_snapshots_map(
        self,
        projects: Sequence[ProjectModel],
    ) -> dict[str, ValuationSnapshotModel]:
        """Fetch latest fresh (matching config_hash) snapshot for each project in sequence."""
        if not projects:
            return {}
        project_hashes = {p.id: p.config_hash for p in projects}
        stmt = (
            select(ValuationSnapshotModel)
            .where(ValuationSnapshotModel.project_id.in_(list(project_hashes.keys())))
            .order_by(ValuationSnapshotModel.created_at.desc())
        )
        rows = self.db.execute(stmt).scalars().all()
        result: dict[str, ValuationSnapshotModel] = {}
        for snap in rows:
            if snap.project_id in result:
                continue
            if snap.config_hash == project_hashes.get(snap.project_id):
                result[snap.project_id] = snap
        return result
