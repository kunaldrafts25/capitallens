"""Pure domain types, enums, exceptions, and validation helpers for CapitalLens finance."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from enum import StrEnum


class DomainValidationError(ValueError):
    """Domain validation error carrying optional field path and reason for API mapping."""

    def __init__(self, message: str, *, field_name: str | None = None, reason: str | None = None):
        super().__init__(message)
        self.message = message
        self.field_name = field_name
        self.reason = reason or message


class CurrencyCode(StrEnum):
    INR = "INR"
    USD = "USD"
    EUR = "EUR"
    GBP = "GBP"


class CashFlowMode(StrEnum):
    MODE_A_DIRECT = "mode_a_direct"
    MODE_B_DETAILED_FCF = "mode_b_detailed_fcf"


class DepreciationMethod(StrEnum):
    STRAIGHT_LINE = "straight_line"
    WDV = "wdv"


class PriceBasis(StrEnum):
    NOMINAL = "nominal"
    REAL = "real"


class IrrStatus(StrEnum):
    SINGLE_ROOT = "single_root"
    MULTIPLE_ROOTS = "multiple_roots"
    NO_REAL_ROOT = "no_real_root"
    ALL_ZERO = "all_zero"
    NEGATIVE_IRR = "negative_irr"


class DistributionType(StrEnum):
    UNIFORM = "uniform"
    TRIANGULAR = "triangular"
    NORMAL = "normal"
    LOGNORMAL = "lognormal"


class CorrelationMode(StrEnum):
    INDEPENDENT = "independent"
    CORRELATED = "correlated"


class DecisionVerdict(StrEnum):
    APPROVE = "APPROVE"
    CONDITIONAL_APPROVE = "CONDITIONAL_APPROVE"
    FINANCIAL_BREAKEVEN = "FINANCIAL_BREAKEVEN"
    REJECT = "REJECT"
    DEFER_FOR_REVIEW = "DEFER_FOR_REVIEW"


class DecisionStatusLabel(StrEnum):
    FINANCIALLY_VIABLE = "Financially Viable"
    CONDITIONALLY_VIABLE = "Conditionally Viable with Risk Concerns"
    FINANCIAL_BREAKEVEN = "Financial Break-Even"
    FINANCIALLY_UNVIABLE = "Financially Unviable"
    INSUFFICIENT_INFORMATION = "Insufficient Information"


VERDICT_STATUS_LABELS: dict[DecisionVerdict, DecisionStatusLabel] = {
    DecisionVerdict.APPROVE: DecisionStatusLabel.FINANCIALLY_VIABLE,
    DecisionVerdict.CONDITIONAL_APPROVE: DecisionStatusLabel.CONDITIONALLY_VIABLE,
    DecisionVerdict.FINANCIAL_BREAKEVEN: DecisionStatusLabel.FINANCIAL_BREAKEVEN,
    DecisionVerdict.REJECT: DecisionStatusLabel.FINANCIALLY_UNVIABLE,
    DecisionVerdict.DEFER_FOR_REVIEW: DecisionStatusLabel.INSUFFICIENT_INFORMATION,
}


SensitivityVariableKey = str
MonteCarloVariableKey = str


def ensure_finite(value: float, field_name: str) -> float:
    """Validate that a numeric value is finite (not NaN or +/-Inf) and return float."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise DomainValidationError(
            f"{field_name} must be a finite numeric value.",
            field_name=field_name,
            reason="Expected a finite float or int.",
        )
    fval = float(value)
    if not math.isfinite(fval):
        raise DomainValidationError(
            f"{field_name} must be finite (received {value}).",
            field_name=field_name,
            reason="Non-finite float (NaN/Inf) is not allowed.",
        )
    return fval


def ensure_non_negative(value: float, field_name: str) -> float:
    """Validate finite numeric value >= 0."""
    fval = ensure_finite(value, field_name)
    if fval < 0.0:
        raise DomainValidationError(
            f"{field_name} must be >= 0 (received {fval}).",
            field_name=field_name,
            reason="Input must be greater than or equal to 0.",
        )
    return fval


def ensure_rate_gt_minus_one(rate: float, field_name: str) -> float:
    """Validate discount/growth rate > -1.0 (-100%)."""
    fval = ensure_finite(rate, field_name)
    if fval <= -1.0:
        raise DomainValidationError(
            f"{field_name} must be greater than -1.0 (-100%).",
            field_name=field_name,
            reason="Input should be greater than -1.",
        )
    return fval


def sanitize_finite_or_none(value: float | None) -> float | None:
    """Return float if finite, else None for strict JSON safety."""
    if value is None:
        return None
    fval = float(value)
    return fval if math.isfinite(fval) else None


def format_inr(amount: float) -> str:
    """Format INR amount with Indian lakh/crore grouping and minus sign before ₹."""
    fval = ensure_finite(amount, "amount")
    negative = fval < 0.0
    abs_val = abs(fval)
    rounded = f"{abs_val:.2f}"
    whole_str, frac_str = rounded.split(".")
    if len(whole_str) > 3:
        last_three = whole_str[-3:]
        rest = whole_str[:-3]
        groups: list[str] = []
        while len(rest) > 2:
            groups.append(rest[-2:])
            rest = rest[:-2]
        if rest:
            groups.append(rest)
        grouped = ",".join(reversed(groups)) + "," + last_three
    else:
        grouped = whole_str
    prefix = "-₹" if negative else "₹"
    return f"{prefix}{grouped}.{frac_str}"


@dataclass(frozen=True, slots=True)
class YearOverride:
    """Per-period override for Year 0..N cash flow schedule."""

    period: int
    gross_benefit: float | None = None
    operating_cost: float | None = None
    capex_outflow: float | None = None
    delta_working_capital: float | None = None
    one_off_adjustment: float | None = None
    direct_net_cash_flow: float | None = None


@dataclass(frozen=True, slots=True)
class ProjectAssumptions:
    """Canonical project assumptions supporting Mode A Direct and Mode B Detailed FCF."""

    mode: CashFlowMode | str = CashFlowMode.MODE_A_DIRECT
    currency: CurrencyCode | str = CurrencyCode.INR
    horizon_years: int = 5
    initial_outlay: float = 2500000.0
    one_time_implementation_cost_y0: float = 0.0

    # Year 0 informational CapEx component breakdown (never double-counted on top of initial_outlay)
    software_license_cost: float = 0.0
    infrastructure_cost: float = 0.0
    implementation_cost: float = 0.0
    training_cost: float = 0.0

    discount_rate: float = 0.12
    reinvestment_rate: float | None = None
    finance_rate: float | None = None

    # Mode A Direct & shared recurring benefit/cost parameters
    annual_gross_savings: float = 900000.0
    annual_operating_cost: float = 150000.0
    residual_value: float = 0.0

    # Mode B Detailed FCF parameters (ignored in Mode A Direct)
    additional_annual_revenue: float = 0.0
    savings_realization_pct: float = 1.0
    implementation_delay_months: int = 0
    replacement_capex_year: int | None = None
    replacement_capex_amount: float = 0.0
    initial_working_capital: float = 0.0
    allow_negative_tax_shield: bool = False
    price_basis: PriceBasis | str = PriceBasis.NOMINAL
    inflation_rate: float = 0.0

    revenue_growth_rate: float = 0.0
    cost_inflation_rate: float = 0.0
    tax_rate: float = 0.25
    depreciation_method: DepreciationMethod | str = DepreciationMethod.STRAIGHT_LINE
    depreciable_base: float | None = None
    useful_life_years: int | None = None
    wdv_rate: float = 0.25
    working_capital_pct_of_savings: float = 0.0
    recover_working_capital_at_end: bool = True
    annual_overrides: tuple[YearOverride, ...] = field(default_factory=tuple)


@dataclass(frozen=True, slots=True)
class CashFlowPeriodRow:
    """Single Year 0..N cash flow schedule row."""

    period: int
    label: str
    gross_benefit: float
    operating_cost: float
    ebitda: float
    depreciation: float
    ebit: float
    tax: float
    nopat: float
    capex_outflow: float
    delta_working_capital: float
    terminal_value: float
    net_cash_flow: float
    discount_factor: float
    present_value: float
    cumulative_cash_flow: float
    cumulative_present_value: float


@dataclass(frozen=True, slots=True)
class CashFlowScheduleResult:
    """Full Year 0..N cash flow schedule plus effective discount rate and modeling warnings."""

    mode: CashFlowMode
    currency: CurrencyCode
    nominal_discount_rate: float
    effective_discount_rate: float
    price_basis: PriceBasis
    rows: list[CashFlowPeriodRow]
    warnings: list[str]
    ending_book_value: float
    breakdown_total: float


@dataclass(frozen=True, slots=True)
class NpvProfilePoint:
    """Single point on the NPV vs discount rate curve."""

    rate: float
    npv: float


@dataclass(frozen=True, slots=True)
class IrrAnalysisResult:
    """Exhaustive multi-method IRR root analysis result."""

    irr: float | None
    irr_status: IrrStatus
    irr_roots: list[float]
    sign_changes_count: int
    irr_warning: str | None


@dataclass(frozen=True, slots=True)
class ValuationResult:
    """Complete capital budgeting valuation output matching ValuationResult DTO."""

    discount_rate: float
    npv: float
    irr: float | None
    irr_status: IrrStatus
    mirr: float | None
    profitability_index: float | None
    simple_payback_years: float | None
    discounted_payback_years: float | None
    total_roi: float | None
    annualized_roi: float | None
    pv_of_inflows: float
    pv_of_outflows: float
    irr_roots: list[float]
    sign_changes_count: int
    irr_warning: str | None
    mirr_finance_rate: float
    mirr_reinvestment_rate: float
    npv_profile: list[NpvProfilePoint]
    cash_flows: list[CashFlowPeriodRow]
    warnings: list[str] = field(default_factory=list)
