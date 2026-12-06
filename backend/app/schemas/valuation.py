"""Pydantic v2 schemas for cash flows and capital budgeting valuation responses."""

from __future__ import annotations

from pydantic import Field

from app.schemas.common import CapitalLensModel, FiniteFloat, IrrStatus


class CashFlowPeriodRow(CapitalLensModel):
    """Single annual period row (Year 0 .. Year N) in a cash flow schedule."""

    period: int = Field(ge=0)
    label: str
    gross_benefit: FiniteFloat
    operating_cost: FiniteFloat
    ebitda: FiniteFloat
    depreciation: FiniteFloat
    ebit: FiniteFloat
    tax: FiniteFloat
    nopat: FiniteFloat
    capex_outflow: FiniteFloat
    delta_working_capital: FiniteFloat
    terminal_value: FiniteFloat
    net_cash_flow: FiniteFloat
    discount_factor: FiniteFloat
    present_value: FiniteFloat
    cumulative_cash_flow: FiniteFloat
    cumulative_present_value: FiniteFloat
    notes: str | None = None


class NpvProfilePoint(CapitalLensModel):
    """Single (discount_rate, npv) coordinate for NPV profile charts."""

    rate: FiniteFloat
    npv: FiniteFloat


class ValuationSummary(CapitalLensModel):
    """Compact valuation KPI summary attached to projects and scenarios."""

    discount_rate: FiniteFloat
    npv: FiniteFloat
    irr: FiniteFloat | None = None
    irr_status: IrrStatus
    mirr: FiniteFloat | None = None
    profitability_index: FiniteFloat | None = None
    simple_payback_years: FiniteFloat | None = None
    discounted_payback_years: FiniteFloat | None = None
    total_roi: FiniteFloat | None = None
    annualized_roi: FiniteFloat | None = None


class ValuationResult(ValuationSummary):
    """Full deterministic capital budgeting valuation output."""

    pv_of_inflows: FiniteFloat
    pv_of_outflows: FiniteFloat
    irr_roots: list[FiniteFloat] = Field(default_factory=list)
    sign_changes_count: int = Field(ge=0)
    irr_warning: str | None = None
    mirr_finance_rate: FiniteFloat
    mirr_reinvestment_rate: FiniteFloat
    npv_profile: list[NpvProfilePoint] = Field(default_factory=list)
    cash_flows: list[CashFlowPeriodRow] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
