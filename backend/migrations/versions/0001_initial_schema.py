"""Initial CapitalLens relational schema.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-06 23:05:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0001_initial_schema"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "projects",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("code", sa.String(length=64), nullable=True),
        sa.Column("category", sa.String(length=120), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("organization_label", sa.String(length=255), nullable=False),
        sa.Column("is_hypothetical", sa.Boolean(), nullable=False),
        sa.Column("is_benchmark", sa.Boolean(), nullable=False),
        sa.Column("is_locked", sa.Boolean(), nullable=False),
        sa.Column("tags_json", sa.JSON(), nullable=False),
        sa.Column("config_hash", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_projects_code", "projects", ["code"], unique=False)

    op.create_table(
        "project_assumptions",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("project_id", sa.String(length=36), nullable=False),
        sa.Column("mode", sa.String(length=32), nullable=False),
        sa.Column("currency", sa.String(length=8), nullable=False),
        sa.Column("horizon_years", sa.Integer(), nullable=False),
        sa.Column("initial_outlay", sa.Float(), nullable=False),
        sa.Column("one_time_implementation_cost_y0", sa.Float(), nullable=False),
        sa.Column("software_license_cost", sa.Float(), nullable=False),
        sa.Column("infrastructure_cost", sa.Float(), nullable=False),
        sa.Column("implementation_cost", sa.Float(), nullable=False),
        sa.Column("training_cost", sa.Float(), nullable=False),
        sa.Column("discount_rate", sa.Float(), nullable=False),
        sa.Column("reinvestment_rate", sa.Float(), nullable=True),
        sa.Column("finance_rate", sa.Float(), nullable=True),
        sa.Column("annual_gross_savings", sa.Float(), nullable=False),
        sa.Column("annual_operating_cost", sa.Float(), nullable=False),
        sa.Column("residual_value", sa.Float(), nullable=False),
        sa.Column("additional_annual_revenue", sa.Float(), nullable=False),
        sa.Column("savings_realization_pct", sa.Float(), nullable=False),
        sa.Column("implementation_delay_months", sa.Integer(), nullable=False),
        sa.Column("replacement_capex_year", sa.Integer(), nullable=True),
        sa.Column("replacement_capex_amount", sa.Float(), nullable=False),
        sa.Column("initial_working_capital", sa.Float(), nullable=False),
        sa.Column("allow_negative_tax_shield", sa.Boolean(), nullable=False),
        sa.Column("price_basis", sa.String(length=16), nullable=False),
        sa.Column("inflation_rate", sa.Float(), nullable=False),
        sa.Column("revenue_growth_rate", sa.Float(), nullable=False),
        sa.Column("cost_inflation_rate", sa.Float(), nullable=False),
        sa.Column("tax_rate", sa.Float(), nullable=False),
        sa.Column("depreciation_method", sa.String(length=32), nullable=False),
        sa.Column("depreciable_base", sa.Float(), nullable=True),
        sa.Column("useful_life_years", sa.Integer(), nullable=True),
        sa.Column("wdv_rate", sa.Float(), nullable=False),
        sa.Column("working_capital_pct_of_savings", sa.Float(), nullable=False),
        sa.Column("recover_working_capital_at_end", sa.Boolean(), nullable=False),
        sa.Column("annual_overrides_json", sa.JSON(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("project_id"),
    )
    op.create_index(
        "ix_project_assumptions_project_id", "project_assumptions", ["project_id"], unique=True
    )

    op.create_table(
        "wacc_configs",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("project_id", sa.String(length=36), nullable=False),
        sa.Column("risk_free_rate", sa.Float(), nullable=False),
        sa.Column("beta", sa.Float(), nullable=False),
        sa.Column("equity_risk_premium", sa.Float(), nullable=False),
        sa.Column("size_or_specific_premium", sa.Float(), nullable=False),
        sa.Column("pre_tax_cost_of_debt", sa.Float(), nullable=False),
        sa.Column("tax_rate", sa.Float(), nullable=False),
        sa.Column("equity_weight", sa.Float(), nullable=False),
        sa.Column("debt_weight", sa.Float(), nullable=False),
        sa.Column("market_value_equity", sa.Float(), nullable=True),
        sa.Column("market_value_debt", sa.Float(), nullable=True),
        sa.Column("project_risk_adjustment", sa.Float(), nullable=False),
        sa.Column("apply_to_project", sa.Boolean(), nullable=False),
        sa.Column("result_json", sa.JSON(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("project_id"),
    )
    op.create_index("ix_wacc_configs_project_id", "wacc_configs", ["project_id"], unique=True)

    op.create_table(
        "scenarios",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("project_id", sa.String(length=36), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False),
        sa.Column("probability", sa.Float(), nullable=False),
        sa.Column("annual_gross_savings", sa.Float(), nullable=True),
        sa.Column("annual_operating_cost", sa.Float(), nullable=True),
        sa.Column("initial_outlay", sa.Float(), nullable=True),
        sa.Column("discount_rate", sa.Float(), nullable=True),
        sa.Column("residual_value", sa.Float(), nullable=True),
        sa.Column("horizon_years", sa.Integer(), nullable=True),
        sa.Column("savings_realization_pct", sa.Float(), nullable=True),
        sa.Column("implementation_delay_months", sa.Integer(), nullable=True),
        sa.Column("revenue_growth_rate", sa.Float(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("valuation_summary_json", sa.JSON(), nullable=True),
        sa.Column("config_hash", sa.String(length=64), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_scenarios_project_id", "scenarios", ["project_id"], unique=False)

    op.create_table(
        "valuation_snapshots",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("project_id", sa.String(length=36), nullable=False),
        sa.Column("config_hash", sa.String(length=64), nullable=False),
        sa.Column("npv", sa.Float(), nullable=False),
        sa.Column("irr", sa.Float(), nullable=True),
        sa.Column("irr_status", sa.String(length=32), nullable=False),
        sa.Column("mirr", sa.Float(), nullable=True),
        sa.Column("profitability_index", sa.Float(), nullable=True),
        sa.Column("simple_payback_years", sa.Float(), nullable=True),
        sa.Column("discounted_payback_years", sa.Float(), nullable=True),
        sa.Column("total_roi", sa.Float(), nullable=True),
        sa.Column("annualized_roi", sa.Float(), nullable=True),
        sa.Column("summary_json", sa.JSON(), nullable=False),
        sa.Column("result_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_valuation_snapshots_config_hash", "valuation_snapshots", ["config_hash"], unique=False
    )
    op.create_index(
        "ix_valuation_snapshots_project_id", "valuation_snapshots", ["project_id"], unique=False
    )

    op.create_table(
        "simulation_runs",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("project_id", sa.String(length=36), nullable=False),
        sa.Column("config_hash", sa.String(length=64), nullable=False),
        sa.Column("iterations", sa.Integer(), nullable=False),
        sa.Column("seed", sa.Integer(), nullable=False),
        sa.Column("bins", sa.Integer(), nullable=False),
        sa.Column("correlation_mode", sa.String(length=32), nullable=False),
        sa.Column("request_json", sa.JSON(), nullable=False),
        sa.Column("result_json", sa.JSON(), nullable=False),
        sa.Column("prob_npv_positive", sa.Float(), nullable=False),
        sa.Column("prob_irr_above_hurdle", sa.Float(), nullable=False),
        sa.Column("mean_npv", sa.Float(), nullable=False),
        sa.Column("var_5_pct", sa.Float(), nullable=False),
        sa.Column("cvar_5_pct", sa.Float(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_simulation_runs_config_hash", "simulation_runs", ["config_hash"], unique=False
    )
    op.create_index(
        "ix_simulation_runs_project_id", "simulation_runs", ["project_id"], unique=False
    )

    op.create_table(
        "decision_snapshots",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("project_id", sa.String(length=36), nullable=False),
        sa.Column("config_hash", sa.String(length=64), nullable=False),
        sa.Column("simulation_run_id", sa.String(length=36), nullable=True),
        sa.Column("verdict", sa.String(length=32), nullable=False),
        sa.Column("status_label", sa.String(length=64), nullable=False),
        sa.Column("confidence_score", sa.Float(), nullable=False),
        sa.Column("preferences_json", sa.JSON(), nullable=False),
        sa.Column("result_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_decision_snapshots_config_hash", "decision_snapshots", ["config_hash"], unique=False
    )
    op.create_index(
        "ix_decision_snapshots_project_id", "decision_snapshots", ["project_id"], unique=False
    )

    op.create_table(
        "audit_logs",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("project_id", sa.String(length=36), nullable=True),
        sa.Column("action", sa.String(length=64), nullable=False),
        sa.Column("entity_type", sa.String(length=64), nullable=False),
        sa.Column("entity_id", sa.String(length=64), nullable=True),
        sa.Column("details_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_audit_logs_action", "audit_logs", ["action"], unique=False)
    op.create_index("ix_audit_logs_project_id", "audit_logs", ["project_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_audit_logs_project_id", table_name="audit_logs")
    op.drop_index("ix_audit_logs_action", table_name="audit_logs")
    op.drop_table("audit_logs")

    op.drop_index("ix_decision_snapshots_project_id", table_name="decision_snapshots")
    op.drop_index("ix_decision_snapshots_config_hash", table_name="decision_snapshots")
    op.drop_table("decision_snapshots")

    op.drop_index("ix_simulation_runs_project_id", table_name="simulation_runs")
    op.drop_index("ix_simulation_runs_config_hash", table_name="simulation_runs")
    op.drop_table("simulation_runs")

    op.drop_index("ix_valuation_snapshots_project_id", table_name="valuation_snapshots")
    op.drop_index("ix_valuation_snapshots_config_hash", table_name="valuation_snapshots")
    op.drop_table("valuation_snapshots")

    op.drop_index("ix_scenarios_project_id", table_name="scenarios")
    op.drop_table("scenarios")

    op.drop_index("ix_wacc_configs_project_id", table_name="wacc_configs")
    op.drop_table("wacc_configs")

    op.drop_index("ix_project_assumptions_project_id", table_name="project_assumptions")
    op.drop_table("project_assumptions")

    op.drop_index("ix_projects_code", table_name="projects")
    op.drop_table("projects")
