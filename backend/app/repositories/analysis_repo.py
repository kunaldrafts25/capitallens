"""Repository layer for WACC, scenarios, Monte Carlo simulations, and decisions."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models.analysis import (
    DecisionSnapshotModel,
    ScenarioModel,
    SimulationRunModel,
    WaccConfigModel,
)


class AnalysisRepository:
    """Encapsulates persistence for analytical models and snapshots."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def get_wacc_config(self, project_id: str) -> WaccConfigModel | None:
        """Return persisted WACC configuration for a project."""
        stmt = select(WaccConfigModel).where(WaccConfigModel.project_id == project_id)
        return self.db.execute(stmt).scalars().first()

    def upsert_wacc_config(
        self,
        *,
        project_id: str,
        wacc_fields: dict[str, Any],
        result_json: dict[str, Any],
        apply_to_project: bool,
    ) -> WaccConfigModel:
        """Create or update a project's WACC configuration."""
        existing = self.get_wacc_config(project_id)
        now = datetime.now(UTC)
        if existing is None:
            record = WaccConfigModel(
                project_id=project_id,
                **wacc_fields,
                apply_to_project=apply_to_project,
                result_json=result_json,
                updated_at=now,
            )
            self.db.add(record)
            self.db.flush()
            return record

        for key, value in wacc_fields.items():
            setattr(existing, key, value)
        existing.apply_to_project = apply_to_project
        existing.result_json = result_json
        existing.updated_at = now
        self.db.flush()
        return existing

    def list_scenarios(self, project_id: str) -> list[ScenarioModel]:
        """List persisted scenarios ordered by sort_order."""
        stmt = (
            select(ScenarioModel)
            .where(ScenarioModel.project_id == project_id)
            .order_by(ScenarioModel.sort_order.asc(), ScenarioModel.updated_at.asc())
        )
        return list(self.db.execute(stmt).scalars().all())

    def replace_scenarios(
        self,
        *,
        project_id: str,
        scenarios_payload: list[dict[str, Any]],
        config_hash: str,
    ) -> list[ScenarioModel]:
        """Replace all scenarios for a project transactionally."""
        self.db.execute(delete(ScenarioModel).where(ScenarioModel.project_id == project_id))
        now = datetime.now(UTC)
        created: list[ScenarioModel] = []
        for idx, item in enumerate(scenarios_payload):
            record = ScenarioModel(
                project_id=project_id,
                sort_order=idx,
                name=item["name"],
                probability=item["probability"],
                annual_gross_savings=item.get("annual_gross_savings"),
                annual_operating_cost=item.get("annual_operating_cost"),
                initial_outlay=item.get("initial_outlay"),
                discount_rate=item.get("discount_rate"),
                residual_value=item.get("residual_value"),
                horizon_years=item.get("horizon_years"),
                savings_realization_pct=item.get("savings_realization_pct"),
                implementation_delay_months=item.get("implementation_delay_months"),
                revenue_growth_rate=item.get("revenue_growth_rate"),
                notes=item.get("notes"),
                valuation_summary_json=item.get("valuation_summary_json"),
                config_hash=config_hash,
                updated_at=now,
            )
            self.db.add(record)
            created.append(record)
        self.db.flush()
        return created

    def update_scenario_valuations(
        self,
        scenarios: list[ScenarioModel],
        summaries: list[dict[str, Any]],
        config_hash: str,
    ) -> None:
        """Update cached valuation summaries on persisted scenarios when base assumptions change."""
        now = datetime.now(UTC)
        for scenario, summary in zip(scenarios, summaries, strict=True):
            scenario.valuation_summary_json = summary
            scenario.config_hash = config_hash
            scenario.updated_at = now
        self.db.flush()

    def save_simulation_run(
        self,
        *,
        project_id: str,
        config_hash: str,
        request_dict: dict[str, Any],
        result_dict: dict[str, Any],
    ) -> SimulationRunModel:
        """Persist a completed Monte Carlo simulation run."""
        run = SimulationRunModel(
            project_id=project_id,
            config_hash=config_hash,
            iterations=int(result_dict["iterations"]),
            seed=int(result_dict["seed"]),
            bins=int(request_dict.get("bins", 30)),
            correlation_mode=str(result_dict["correlation_mode"]),
            request_json=request_dict,
            result_json=result_dict,
            prob_npv_positive=float(result_dict["prob_npv_positive"]),
            prob_irr_above_hurdle=float(result_dict["prob_irr_above_hurdle"]),
            mean_npv=float(result_dict["mean_npv"]),
            var_5_pct=float(result_dict["var_5_pct"]),
            cvar_5_pct=float(result_dict["cvar_5_pct"]),
            created_at=datetime.now(UTC),
        )
        self.db.add(run)
        self.db.flush()
        return run

    def get_latest_simulation_run(
        self,
        project_id: str,
        *,
        config_hash: str | None = None,
    ) -> SimulationRunModel | None:
        """Return latest Monte Carlo simulation run (optionally filtered by config_hash)."""
        stmt = select(SimulationRunModel).where(SimulationRunModel.project_id == project_id)
        if config_hash is not None:
            stmt = stmt.where(SimulationRunModel.config_hash == config_hash)
        stmt = stmt.order_by(SimulationRunModel.created_at.desc()).limit(1)
        return self.db.execute(stmt).scalars().first()

    def save_decision_snapshot(
        self,
        *,
        project_id: str,
        config_hash: str,
        simulation_run_id: str | None,
        preferences_dict: dict[str, Any],
        result_dict: dict[str, Any],
    ) -> DecisionSnapshotModel:
        """Persist a computed decision snapshot."""
        snapshot = DecisionSnapshotModel(
            project_id=project_id,
            config_hash=config_hash,
            simulation_run_id=simulation_run_id,
            verdict=str(result_dict["verdict"]),
            status_label=str(result_dict["status_label"]),
            confidence_score=float(result_dict["confidence_score"]),
            preferences_json=preferences_dict,
            result_json=result_dict,
            created_at=datetime.now(UTC),
        )
        self.db.add(snapshot)
        self.db.flush()
        return snapshot

    def get_latest_decision_snapshot(
        self,
        project_id: str,
        *,
        config_hash: str | None = None,
    ) -> DecisionSnapshotModel | None:
        """Return latest decision snapshot matching config_hash if given."""
        stmt = select(DecisionSnapshotModel).where(DecisionSnapshotModel.project_id == project_id)
        if config_hash is not None:
            stmt = stmt.where(DecisionSnapshotModel.config_hash == config_hash)
        stmt = stmt.order_by(DecisionSnapshotModel.created_at.desc()).limit(1)
        return self.db.execute(stmt).scalars().first()
