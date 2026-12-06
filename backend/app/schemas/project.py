"""Pydantic v2 schemas for projects, assumptions, and cash flow imports."""

from __future__ import annotations

from datetime import datetime

from pydantic import Field, model_validator

from app.schemas.common import (
    CapitalLensModel,
    CashFlowMode,
    CurrencyCode,
    DepreciationMethod,
    FiniteFloat,
    PriceBasis,
)
from app.schemas.valuation import ValuationResult, ValuationSummary


class YearOverride(CapitalLensModel):
    """Optional per-period override for Year 0..N cash flow adjustments."""

    period: int = Field(ge=0, le=50)
    gross_benefit: FiniteFloat | None = None
    operating_cost: FiniteFloat | None = None
    capex_outflow: FiniteFloat | None = Field(default=None, ge=0.0)
    delta_working_capital: FiniteFloat | None = None
    one_off_adjustment: FiniteFloat | None = None
    direct_net_cash_flow: FiniteFloat | None = None


class ProjectAssumptions(CapitalLensModel):
    """Complete Mode A / Mode B capital budgeting project assumptions."""

    mode: CashFlowMode = "mode_a_direct"
    currency: CurrencyCode = "INR"
    horizon_years: int = Field(default=5, ge=1, le=50)
    initial_outlay: FiniteFloat = Field(default=2500000.0, ge=0.0)
    one_time_implementation_cost_y0: FiniteFloat = Field(default=0.0, ge=0.0)

    # Informational Year 0 CapEx breakdown (initial_outlay remains canonical total)
    software_license_cost: FiniteFloat = Field(default=0.0, ge=0.0)
    infrastructure_cost: FiniteFloat = Field(default=0.0, ge=0.0)
    implementation_cost: FiniteFloat = Field(default=0.0, ge=0.0)
    training_cost: FiniteFloat = Field(default=0.0, ge=0.0)

    discount_rate: FiniteFloat = Field(default=0.12, gt=-1.0, le=10.0)
    reinvestment_rate: FiniteFloat | None = Field(default=None, gt=-1.0, le=10.0)
    finance_rate: FiniteFloat | None = Field(default=None, gt=-1.0, le=10.0)

    annual_gross_savings: FiniteFloat = Field(default=900000.0, ge=0.0)
    annual_operating_cost: FiniteFloat = Field(default=150000.0, ge=0.0)
    residual_value: FiniteFloat = 0.0

    # Mode B Detailed FCF parameters
    additional_annual_revenue: FiniteFloat = Field(default=0.0, ge=0.0)
    savings_realization_pct: FiniteFloat = Field(default=1.0, ge=0.0, le=5.0)
    implementation_delay_months: int = Field(default=0, ge=0, le=24)
    replacement_capex_year: int | None = Field(default=None, ge=1, le=50)
    replacement_capex_amount: FiniteFloat = Field(default=0.0, ge=0.0)
    initial_working_capital: FiniteFloat = Field(default=0.0, ge=0.0)
    allow_negative_tax_shield: bool = False
    price_basis: PriceBasis = "nominal"
    inflation_rate: FiniteFloat = Field(default=0.0, gt=-1.0, le=2.0)

    revenue_growth_rate: FiniteFloat = Field(default=0.0, gt=-1.0, le=5.0)
    cost_inflation_rate: FiniteFloat = Field(default=0.0, gt=-1.0, le=5.0)
    tax_rate: FiniteFloat = Field(default=0.25, ge=0.0, le=1.0)
    depreciation_method: DepreciationMethod = "straight_line"
    depreciable_base: FiniteFloat | None = Field(default=None, ge=0.0)
    useful_life_years: int | None = Field(default=None, ge=1, le=50)
    wdv_rate: FiniteFloat = Field(default=0.40, gt=0.0, lt=1.0)
    working_capital_pct_of_savings: FiniteFloat = Field(default=0.0, ge=0.0, le=2.0)
    recover_working_capital_at_end: bool = True
    annual_overrides: list[YearOverride] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_horizon_bounds(self) -> ProjectAssumptions:
        if (
            self.replacement_capex_year is not None
            and self.replacement_capex_year > self.horizon_years
        ):
            raise ValueError(
                f"replacement_capex_year ({self.replacement_capex_year}) cannot exceed "
                f"horizon_years ({self.horizon_years})."
            )
        seen_periods: set[int] = set()
        for override in self.annual_overrides:
            if override.period > self.horizon_years:
                raise ValueError(
                    f"Override period {override.period} exceeds "
                    f"horizon_years ({self.horizon_years})."
                )
            if override.period in seen_periods:
                raise ValueError(f"Duplicate annual override for period {override.period}.")
            seen_periods.add(override.period)
        return self


class ProjectAssumptionsPatch(CapitalLensModel):
    """Partial update payload for project assumptions."""

    mode: CashFlowMode | None = None
    currency: CurrencyCode | None = None
    horizon_years: int | None = Field(default=None, ge=1, le=50)
    initial_outlay: FiniteFloat | None = Field(default=None, ge=0.0)
    one_time_implementation_cost_y0: FiniteFloat | None = Field(default=None, ge=0.0)

    software_license_cost: FiniteFloat | None = Field(default=None, ge=0.0)
    infrastructure_cost: FiniteFloat | None = Field(default=None, ge=0.0)
    implementation_cost: FiniteFloat | None = Field(default=None, ge=0.0)
    training_cost: FiniteFloat | None = Field(default=None, ge=0.0)

    discount_rate: FiniteFloat | None = Field(default=None, gt=-1.0, le=10.0)
    reinvestment_rate: FiniteFloat | None = Field(default=None, gt=-1.0, le=10.0)
    finance_rate: FiniteFloat | None = Field(default=None, gt=-1.0, le=10.0)

    annual_gross_savings: FiniteFloat | None = Field(default=None, ge=0.0)
    annual_operating_cost: FiniteFloat | None = Field(default=None, ge=0.0)
    residual_value: FiniteFloat | None = None

    additional_annual_revenue: FiniteFloat | None = Field(default=None, ge=0.0)
    savings_realization_pct: FiniteFloat | None = Field(default=None, ge=0.0, le=5.0)
    implementation_delay_months: int | None = Field(default=None, ge=0, le=24)
    replacement_capex_year: int | None = Field(default=None, ge=1, le=50)
    replacement_capex_amount: FiniteFloat | None = Field(default=None, ge=0.0)
    initial_working_capital: FiniteFloat | None = Field(default=None, ge=0.0)
    allow_negative_tax_shield: bool | None = None
    price_basis: PriceBasis | None = None
    inflation_rate: FiniteFloat | None = Field(default=None, gt=-1.0, le=2.0)

    revenue_growth_rate: FiniteFloat | None = Field(default=None, gt=-1.0, le=5.0)
    cost_inflation_rate: FiniteFloat | None = Field(default=None, gt=-1.0, le=5.0)
    tax_rate: FiniteFloat | None = Field(default=None, ge=0.0, le=1.0)
    depreciation_method: DepreciationMethod | None = None
    depreciable_base: FiniteFloat | None = Field(default=None, ge=0.0)
    useful_life_years: int | None = Field(default=None, ge=1, le=50)
    wdv_rate: FiniteFloat | None = Field(default=None, gt=0.0, lt=1.0)
    working_capital_pct_of_savings: FiniteFloat | None = Field(default=None, ge=0.0, le=2.0)
    recover_working_capital_at_end: bool | None = None
    annual_overrides: list[YearOverride] | None = None


class ProjectCreate(CapitalLensModel):
    """Payload to create a new capital investment project."""

    name: str = Field(min_length=1, max_length=200)
    code: str | None = Field(default=None, max_length=64)
    category: str = Field(default="Operations Automation", min_length=1, max_length=120)
    description: str = Field(default="", max_length=5000)
    organization_label: str = Field(
        default="Hypothetical Financial Services Organization",
        min_length=1,
        max_length=255,
    )
    is_hypothetical: bool = True
    is_benchmark: bool = False
    tags: list[str] = Field(default_factory=list)
    assumptions: ProjectAssumptions


class ProjectUpdate(CapitalLensModel):
    """Partial update payload for a capital investment project."""

    name: str | None = Field(default=None, min_length=1, max_length=200)
    code: str | None = Field(default=None, max_length=64)
    category: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=5000)
    organization_label: str | None = Field(default=None, min_length=1, max_length=255)
    is_hypothetical: bool | None = None
    is_benchmark: bool | None = None
    tags: list[str] | None = None
    assumptions: ProjectAssumptionsPatch | None = None


class ProjectResponse(ProjectCreate):
    """Project representation returned in list and mutation responses."""

    id: str
    is_locked: bool = False
    config_hash: str | None = None
    created_at: datetime
    updated_at: datetime
    latest_summary: ValuationSummary | None = None


class ProjectDetailResponse(ProjectResponse):
    """Full project representation including detailed Year 0..N valuation."""

    valuation: ValuationResult | None = None


class ImportCashflowsResponse(CapitalLensModel):
    """Response after safely importing CSV/XLSX annual cash flow overrides."""

    project_id: str
    imported_rows: int
    sanitized_cells: int
    warnings: list[str] = Field(default_factory=list)
    annual_overrides: list[YearOverride] = Field(default_factory=list)
    valuation: ValuationResult
    project: ProjectDetailResponse
