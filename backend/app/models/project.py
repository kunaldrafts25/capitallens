"""SQLAlchemy 2 ORM models for projects and project assumptions."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.analysis import (
        DecisionSnapshotModel,
        ScenarioModel,
        SimulationRunModel,
        ValuationSnapshotModel,
        WaccConfigModel,
    )
    from app.models.audit import AuditLogModel


def utc_now() -> datetime:
    """Return timezone-aware UTC timestamp."""
    return datetime.now(UTC)


def new_uuid() -> str:
    """Return a canonical UUIDv4 string."""
    return str(uuid.uuid4())


class ProjectModel(Base):
    """Capital investment proposal entity."""

    __tablename__ = "projects"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    code: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    category: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    organization_label: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        default="Hypothetical Financial Services Organization",
    )
    is_hypothetical: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    is_benchmark: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_locked: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    tags_json: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    config_hash: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now
    )

    assumptions: Mapped[ProjectAssumptionsModel | None] = relationship(
        back_populates="project",
        uselist=False,
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    wacc_config: Mapped[WaccConfigModel | None] = relationship(
        back_populates="project",
        uselist=False,
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    scenarios: Mapped[list[ScenarioModel]] = relationship(
        back_populates="project",
        order_by="ScenarioModel.sort_order",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    valuation_snapshots: Mapped[list[ValuationSnapshotModel]] = relationship(
        back_populates="project",
        order_by="ValuationSnapshotModel.created_at.desc()",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    simulation_runs: Mapped[list[SimulationRunModel]] = relationship(
        back_populates="project",
        order_by="SimulationRunModel.created_at.desc()",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    decision_snapshots: Mapped[list[DecisionSnapshotModel]] = relationship(
        back_populates="project",
        order_by="DecisionSnapshotModel.created_at.desc()",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    audit_logs: Mapped[list[AuditLogModel]] = relationship(
        back_populates="project",
        order_by="AuditLogModel.created_at.desc()",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class ProjectAssumptionsModel(Base):
    """Normalized capital budgeting assumptions for a project."""

    __tablename__ = "project_assumptions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    project_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    mode: Mapped[str] = mapped_column(String(32), nullable=False, default="mode_a_direct")
    currency: Mapped[str] = mapped_column(String(8), nullable=False, default="INR")
    horizon_years: Mapped[int] = mapped_column(Integer, nullable=False, default=5)
    initial_outlay: Mapped[float] = mapped_column(Float, nullable=False)
    one_time_implementation_cost_y0: Mapped[float] = mapped_column(
        Float, nullable=False, default=0.0
    )

    software_license_cost: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    infrastructure_cost: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    implementation_cost: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    training_cost: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)

    discount_rate: Mapped[float] = mapped_column(Float, nullable=False, default=0.12)
    reinvestment_rate: Mapped[float | None] = mapped_column(Float, nullable=True)
    finance_rate: Mapped[float | None] = mapped_column(Float, nullable=True)

    annual_gross_savings: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    annual_operating_cost: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    residual_value: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)

    additional_annual_revenue: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    savings_realization_pct: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    implementation_delay_months: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    replacement_capex_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    replacement_capex_amount: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    initial_working_capital: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    allow_negative_tax_shield: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    price_basis: Mapped[str] = mapped_column(String(16), nullable=False, default="nominal")
    inflation_rate: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)

    revenue_growth_rate: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    cost_inflation_rate: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    tax_rate: Mapped[float] = mapped_column(Float, nullable=False, default=0.25)
    depreciation_method: Mapped[str] = mapped_column(
        String(32), nullable=False, default="straight_line"
    )
    depreciable_base: Mapped[float | None] = mapped_column(Float, nullable=True)
    useful_life_years: Mapped[int | None] = mapped_column(Integer, nullable=True)
    wdv_rate: Mapped[float] = mapped_column(Float, nullable=False, default=0.40)
    working_capital_pct_of_savings: Mapped[float] = mapped_column(
        Float, nullable=False, default=0.0
    )
    recover_working_capital_at_end: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True
    )
    annual_overrides_json: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON, nullable=False, default=list
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now
    )

    project: Mapped[ProjectModel] = relationship(back_populates="assumptions")
