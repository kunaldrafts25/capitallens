"""Shared Pydantic v2 types, enumerations, finite-float validators, and error envelopes."""

from __future__ import annotations

import math
from typing import Annotated, Any, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field


def validate_finite_float(value: float) -> float:
    """Reject NaN, +Inf, and -Inf in numeric fields."""
    if not math.isfinite(value):
        raise ValueError("Value must be a finite number (NaN and Infinity are not allowed).")
    return float(value)


FiniteFloat = Annotated[float, AfterValidator(validate_finite_float)]


def ensure_finite_structure(obj: Any) -> Any:
    """Recursively verify/convert any nested structure contains no NaN or Inf floats."""
    if isinstance(obj, float):
        if not math.isfinite(obj):
            return None
        return obj
    if isinstance(obj, dict):
        return {k: ensure_finite_structure(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [ensure_finite_structure(item) for item in obj]
    if isinstance(obj, tuple):
        return [ensure_finite_structure(item) for item in obj]
    return obj


CurrencyCode = Literal["INR", "USD", "EUR", "GBP"]
CashFlowMode = Literal["mode_a_direct", "mode_b_detailed_fcf"]
DepreciationMethod = Literal["straight_line", "wdv"]
PriceBasis = Literal["nominal", "real"]
IrrStatus = Literal[
    "single_root",
    "multiple_roots",
    "no_real_root",
    "all_zero",
    "negative_irr",
]
DistributionType = Literal["uniform", "triangular", "normal", "lognormal"]
CorrelationMode = Literal["independent", "correlated"]
DecisionVerdict = Literal[
    "APPROVE",
    "CONDITIONAL_APPROVE",
    "FINANCIAL_BREAKEVEN",
    "REJECT",
    "DEFER_FOR_REVIEW",
]
DecisionStatusLabel = Literal[
    "Financially Viable",
    "Conditionally Viable with Risk Concerns",
    "Financial Break-Even",
    "Financially Unviable",
    "Insufficient Information",
]
SensitivityVariableKey = Literal[
    "annual_gross_savings",
    "annual_operating_cost",
    "initial_outlay",
    "discount_rate",
    "residual_value",
    "horizon_years",
    "savings_realization_pct",
    "revenue_growth_rate",
    "implementation_delay_months",
]
MonteCarloVariableKey = Literal[
    "annual_gross_savings",
    "annual_operating_cost",
    "initial_outlay",
    "discount_rate",
    "residual_value",
    "revenue_growth_rate",
    "implementation_delay_months",
]
IrrLabCaseId = Literal[
    "multiple_roots",
    "no_real_irr",
    "scale_disparity",
    "timing_crossover",
    "reinvestment_assumption",
    "negative_irr",
    "npv_irr_ranking_conflict",
]


class CapitalLensModel(BaseModel):
    """Base schema with strict finite-float JSON handling."""

    model_config = ConfigDict(
        from_attributes=True,
        populate_by_name=True,
        ser_json_inf_nan="null",
    )


class ErrorDetail(CapitalLensModel):
    """Individual validation or domain error item."""

    field: str | None = None
    reason: str


class ErrorBody(CapitalLensModel):
    """Standard error payload body."""

    code: str
    message: str
    details: list[ErrorDetail] = Field(default_factory=list)


class ErrorEnvelope(CapitalLensModel):
    """Standard error envelope returned on all 4xx/5xx responses."""

    error: ErrorBody


class HealthResponse(CapitalLensModel):
    """Service & database health check response."""

    status: str
    app: str
    version: str
    database: str
    database_connected: bool = True
