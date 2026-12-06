"""SQLAlchemy 2 ORM models for WACC, scenarios, valuations, simulations, and decisions."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.project import new_uuid, utc_now

if TYPE_CHECKING:
    from app.models.project import ProjectModel


class WaccConfigModel(Base):
    """Persisted CAPM + WACC configuration for a project."""

    __tablename__ = "wacc_configs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    project_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    risk_free_rate: Mapped[float] = mapped_column(Float, nullable=False)
    beta: Mapped[float] = mapped_column(Float, nullable=False)
    equity_risk_premium: Mapped[float] = mapped_column(Float, nullable=False)
    size_or_specific_premium: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    pre_tax_cost_of_debt: Mapped[float] = mapped_column(Float, nullable=False)
    tax_rate: Mapped[float] = mapped_column(Float, nullable=False)
    equity_weight: Mapped[float] = mapped_column(Float, nullable=False)
    debt_weight: Mapped[float] = mapped_column(Float, nullable=False)
    market_value_equity: Mapped[float | None] = mapped_column(Float, nullable=True)
    market_value_debt: Mapped[float | None] = mapped_column(Float, nullable=True)
    project_risk_adjustment: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    apply_to_project: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    result_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now
    )

    project: Mapped[ProjectModel] = relationship(back_populates="wacc_config")


class ScenarioModel(Base):
    """Persisted scenario definition and evaluated valuation summary."""

    __tablename__ = "scenarios"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    project_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    probability: Mapped[float] = mapped_column(Float, nullable=False)
    annual_gross_savings: Mapped[float | None] = mapped_column(Float, nullable=True)
    annual_operating_cost: Mapped[float | None] = mapped_column(Float, nullable=True)
    initial_outlay: Mapped[float | None] = mapped_column(Float, nullable=True)
    discount_rate: Mapped[float | None] = mapped_column(Float, nullable=True)
    residual_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    horizon_years: Mapped[int | None] = mapped_column(Integer, nullable=True)
    savings_realization_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    implementation_delay_months: Mapped[int | None] = mapped_column(Integer, nullable=True)
    revenue_growth_rate: Mapped[float | None] = mapped_column(Float, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    valuation_summary_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    config_hash: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now
    )

    project: Mapped[ProjectModel] = relationship(back_populates="scenarios")


class ValuationSnapshotModel(Base):
    """Persisted valuation snapshot tied to an exact assumption config_hash."""

    __tablename__ = "valuation_snapshots"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    project_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    config_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    npv: Mapped[float] = mapped_column(Float, nullable=False)
    irr: Mapped[float | None] = mapped_column(Float, nullable=True)
    irr_status: Mapped[str] = mapped_column(String(32), nullable=False)
    mirr: Mapped[float | None] = mapped_column(Float, nullable=True)
    profitability_index: Mapped[float | None] = mapped_column(Float, nullable=True)
    simple_payback_years: Mapped[float | None] = mapped_column(Float, nullable=True)
    discounted_payback_years: Mapped[float | None] = mapped_column(Float, nullable=True)
    total_roi: Mapped[float | None] = mapped_column(Float, nullable=True)
    annualized_roi: Mapped[float | None] = mapped_column(Float, nullable=True)
    summary_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    result_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )

    project: Mapped[ProjectModel] = relationship(back_populates="valuation_snapshots")


class SimulationRunModel(Base):
    """Persisted Monte Carlo simulation run summary."""

    __tablename__ = "simulation_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    project_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    config_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    iterations: Mapped[int] = mapped_column(Integer, nullable=False)
    seed: Mapped[int] = mapped_column(Integer, nullable=False)
    bins: Mapped[int] = mapped_column(Integer, nullable=False, default=30)
    correlation_mode: Mapped[str] = mapped_column(String(32), nullable=False, default="independent")
    request_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    result_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    prob_npv_positive: Mapped[float] = mapped_column(Float, nullable=False)
    prob_irr_above_hurdle: Mapped[float] = mapped_column(Float, nullable=False)
    mean_npv: Mapped[float] = mapped_column(Float, nullable=False)
    var_5_pct: Mapped[float] = mapped_column(Float, nullable=False)
    cvar_5_pct: Mapped[float] = mapped_column(Float, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )

    project: Mapped[ProjectModel] = relationship(back_populates="simulation_runs")


class DecisionSnapshotModel(Base):
    """Persisted explainable decision engine evaluation tied to assumptions and risk run."""

    __tablename__ = "decision_snapshots"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    project_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    config_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    simulation_run_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    verdict: Mapped[str] = mapped_column(String(32), nullable=False)
    status_label: Mapped[str] = mapped_column(String(64), nullable=False)
    confidence_score: Mapped[float] = mapped_column(Float, nullable=False)
    preferences_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    result_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )

    project: Mapped[ProjectModel] = relationship(back_populates="decision_snapshots")
