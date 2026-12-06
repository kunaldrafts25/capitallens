"""Pydantic v2 schemas for WACC, scenarios, sensitivity, Monte Carlo, IRR Lab, and decisions."""

from __future__ import annotations

from typing import Any

import numpy as np
from pydantic import Field, model_validator

from app.schemas.common import (
    CapitalLensModel,
    CorrelationMode,
    DecisionStatusLabel,
    DecisionVerdict,
    DistributionType,
    FiniteFloat,
    IrrLabCaseId,
    MonteCarloVariableKey,
    SensitivityVariableKey,
)
from app.schemas.project import ProjectResponse
from app.schemas.valuation import ValuationResult, ValuationSummary


class WaccInput(CapitalLensModel):
    """CAPM and weighted-average cost of capital input parameters (all rates as decimals)."""

    risk_free_rate: FiniteFloat = Field(default=0.07, ge=-0.1, le=1.0)
    beta: FiniteFloat = Field(default=1.10, ge=-5.0, le=10.0)
    equity_risk_premium: FiniteFloat = Field(default=0.065, ge=0.0, le=1.0)
    size_or_specific_premium: FiniteFloat = Field(default=0.0, ge=-0.2, le=1.0)
    pre_tax_cost_of_debt: FiniteFloat = Field(default=0.09, ge=0.0, le=1.0)
    tax_rate: FiniteFloat = Field(default=0.25, ge=0.0, le=1.0)
    equity_weight: FiniteFloat = Field(default=0.70, ge=0.0, le=1.0)
    debt_weight: FiniteFloat = Field(default=0.30, ge=0.0, le=1.0)
    market_value_equity: FiniteFloat | None = Field(default=None, ge=0.0)
    market_value_debt: FiniteFloat | None = Field(default=None, ge=0.0)
    project_risk_adjustment: FiniteFloat = Field(default=0.0, ge=-0.5, le=1.0)

    @model_validator(mode="after")
    def validate_weights(self) -> WaccInput:
        has_mv = (
            self.market_value_equity is not None
            and self.market_value_debt is not None
            and (self.market_value_equity + self.market_value_debt) > 0
        )
        if not has_mv and abs((self.equity_weight + self.debt_weight) - 1.0) > 1e-4:
            raise ValueError(
                "equity_weight + debt_weight must equal 1.0 (or provide positive market values)."
            )
        return self


class WaccResult(WaccInput):
    """Calculated CAPM & WACC output."""

    cost_of_equity: FiniteFloat
    after_tax_cost_of_debt: FiniteFloat
    wacc: FiniteFloat
    recommended_hurdle_rate: FiniteFloat
    warnings: list[str] = Field(default_factory=list)


class WaccSaveRequest(WaccInput):
    """Save project WACC configuration and optionally apply as hurdle rate."""

    apply_as_hurdle_rate: bool = False


class ScenarioItemInput(CapitalLensModel):
    """Individual scenario definition overriding selected project assumptions."""

    name: str = Field(min_length=1, max_length=120)
    probability: FiniteFloat = Field(ge=0.0, le=1.0)
    annual_gross_savings: FiniteFloat | None = Field(default=None, ge=0.0)
    annual_operating_cost: FiniteFloat | None = Field(default=None, ge=0.0)
    initial_outlay: FiniteFloat | None = Field(default=None, ge=0.0)
    discount_rate: FiniteFloat | None = Field(default=None, gt=-1.0, le=10.0)
    residual_value: FiniteFloat | None = None
    horizon_years: int | None = Field(default=None, ge=1, le=50)
    savings_realization_pct: FiniteFloat | None = Field(default=None, ge=0.0, le=5.0)
    implementation_delay_months: int | None = Field(default=None, ge=0, le=24)
    revenue_growth_rate: FiniteFloat | None = Field(default=None, gt=-1.0, le=5.0)
    notes: str | None = Field(default=None, max_length=2000)


class ScenarioPutRequest(CapitalLensModel):
    """Replace all scenarios for a project."""

    scenarios: list[ScenarioItemInput] = Field(min_length=1, max_length=20)

    @model_validator(mode="after")
    def validate_probabilities(self) -> ScenarioPutRequest:
        total = sum(s.probability for s in self.scenarios)
        if total <= 0.0:
            raise ValueError("Sum of scenario probabilities must be strictly positive.")
        if total > 1.0001:
            raise ValueError("Sum of scenario probabilities cannot exceed 1.0.")
        return self


class ScenarioItemResult(ScenarioItemInput):
    """Persisted scenario paired with its deterministic valuation summary."""

    id: str
    valuation: ValuationSummary


class ScenarioAnalysisResponse(CapitalLensModel):
    """Project scenario comparison and probability-weighted risk statistics."""

    project_id: str
    scenarios: list[ScenarioItemResult]
    expected_npv: FiniteFloat
    npv_std_dev: FiniteFloat
    npv_coefficient_of_variation: FiniteFloat | None = None
    probability_sum: FiniteFloat


class TornadoRequest(CapitalLensModel):
    """1-variable tornado sensitivity request."""

    variation_pct: FiniteFloat = Field(default=0.20, gt=0.0, le=0.95)
    variables: list[SensitivityVariableKey] | None = None


class TornadoItem(CapitalLensModel):
    """Single row of a 1-way tornado sensitivity analysis."""

    variable_key: SensitivityVariableKey
    variable_label: str
    base_input: FiniteFloat
    low_input: FiniteFloat
    high_input: FiniteFloat
    low_npv: FiniteFloat
    high_npv: FiniteFloat
    base_npv: FiniteFloat
    swing_abs: FiniteFloat


class TornadoResponse(CapitalLensModel):
    """Ranked 1-way sensitivity tornado results."""

    project_id: str | None = None
    base_npv: FiniteFloat | None = None
    variation_pct: FiniteFloat | None = None
    items: list[TornadoItem]


class TwoWaySensitivityRequest(CapitalLensModel):
    """2-variable sensitivity grid request."""

    x_variable: SensitivityVariableKey
    y_variable: SensitivityVariableKey
    x_values: list[FiniteFloat] = Field(min_length=2, max_length=25)
    y_values: list[FiniteFloat] = Field(min_length=2, max_length=25)


class TwoWaySensitivityResponse(CapitalLensModel):
    """2-variable NPV and IRR matrix."""

    x_variable: SensitivityVariableKey
    y_variable: SensitivityVariableKey
    x_values: list[FiniteFloat]
    y_values: list[FiniteFloat]
    npv_matrix: list[list[FiniteFloat]]
    irr_matrix: list[list[FiniteFloat | None]]


class BreakEvenItem(CapitalLensModel):
    """Root-solved NPV = 0 break-even value for a single value driver."""

    variable_key: SensitivityVariableKey
    variable_label: str
    base_value: FiniteFloat
    break_even_value: FiniteFloat | None = None
    margin_of_safety_pct: FiniteFloat | None = None
    achieved: bool
    interpretation: str


class BreakEvenResponse(CapitalLensModel):
    """Collection of root-solved NPV = 0 break-even analyses."""

    project_id: str | None = None
    items: list[BreakEvenItem]


class DistributionParams(CapitalLensModel):
    """Distribution parameters for a stochastic Monte Carlo driver."""

    min: FiniteFloat | None = None
    mode: FiniteFloat | None = None
    max: FiniteFloat | None = None
    mean: FiniteFloat | None = None
    std: FiniteFloat | None = None


class DistributionSpec(CapitalLensModel):
    """Stochastic specification for a single Monte Carlo driver."""

    variable_key: MonteCarloVariableKey
    distribution: DistributionType
    params: DistributionParams

    @model_validator(mode="after")
    def validate_distribution_params(self) -> DistributionSpec:
        p = self.params
        if self.distribution == "uniform":
            if p.min is None or p.max is None:
                raise ValueError("Uniform distribution requires 'min' and 'max'.")
            if p.min > p.max:
                raise ValueError("Uniform distribution requires min <= max.")
        elif self.distribution == "triangular":
            if p.min is None or p.mode is None or p.max is None:
                raise ValueError("Triangular distribution requires 'min', 'mode', and 'max'.")
            if not (p.min <= p.mode <= p.max):
                raise ValueError("Triangular distribution requires min <= mode <= max.")
        elif self.distribution == "normal":
            if p.mean is None or p.std is None:
                raise ValueError("Normal distribution requires 'mean' and 'std'.")
            if p.std < 0.0:
                raise ValueError("Normal distribution requires std >= 0.")
        elif self.distribution == "lognormal":
            if p.mean is None or p.std is None:
                raise ValueError("Lognormal distribution requires 'mean' and 'std'.")
            if p.mean <= 0.0 or p.std < 0.0:
                raise ValueError("Lognormal distribution requires mean > 0 and std >= 0.")
        return self


class MonteCarloRequest(CapitalLensModel):
    """Monte Carlo simulation request with explicit seed and optional correlation matrix."""

    iterations: int = Field(default=5000, ge=100, le=50000)
    seed: int = Field(default=42, ge=0, le=2_147_483_647)
    bins: int = Field(default=30, ge=5, le=200)
    distributions: list[DistributionSpec] = Field(min_length=1, max_length=10)
    correlation_matrix: list[list[FiniteFloat]] | None = None

    @model_validator(mode="after")
    def validate_correlation_matrix(self) -> MonteCarloRequest:
        if self.correlation_matrix is None:
            return self
        k = len(self.distributions)
        if len(self.correlation_matrix) != k or any(
            len(row) != k for row in self.correlation_matrix
        ):
            raise ValueError(f"correlation_matrix must be square of shape {k}x{k}.")
        mat = np.array(self.correlation_matrix, dtype=float)
        if not np.allclose(mat, mat.T, atol=1e-6):
            raise ValueError("correlation_matrix must be symmetric.")
        if not np.allclose(np.diag(mat), np.ones(k), atol=1e-6):
            raise ValueError("correlation_matrix diagonal entries must equal 1.0.")
        if np.any(mat < -1.0 - 1e-6) or np.any(mat > 1.0 + 1e-6):
            raise ValueError("correlation_matrix entries must lie in [-1.0, 1.0].")
        eigvals = np.linalg.eigvalsh(mat)
        if float(np.min(eigvals)) < -1e-7:
            raise ValueError("correlation_matrix must be positive semi-definite (PSD).")
        return self


class MonteCarloPercentiles(CapitalLensModel):
    """Standard quantile summary of simulated NPV outcomes."""

    p5: FiniteFloat
    p10: FiniteFloat
    p25: FiniteFloat
    p50: FiniteFloat
    p75: FiniteFloat
    p90: FiniteFloat
    p95: FiniteFloat


class MonteCarloHistogramBin(CapitalLensModel):
    """Single histogram bin for simulated NPV outcomes."""

    bin_start: FiniteFloat
    bin_end: FiniteFloat
    count: int = Field(ge=0)
    density: FiniteFloat


class MonteCarloCdfPoint(CapitalLensModel):
    """Empirical CDF point for S-curve plotting."""

    value: FiniteFloat
    cumulative_prob: FiniteFloat


class MonteCarloResponse(CapitalLensModel):
    """Monte Carlo risk simulation output."""

    project_id: str
    iterations: int
    seed: int
    hurdle_rate: FiniteFloat
    correlation_mode: CorrelationMode
    disclaimer: str
    mean_npv: FiniteFloat
    median_npv: FiniteFloat
    std_npv: FiniteFloat
    min_npv: FiniteFloat
    max_npv: FiniteFloat
    prob_npv_positive: FiniteFloat
    prob_irr_above_hurdle: FiniteFloat
    var_5_pct: FiniteFloat
    cvar_5_pct: FiniteFloat
    percentiles: MonteCarloPercentiles
    histogram: list[MonteCarloHistogramBin]
    cdf_curve: list[MonteCarloCdfPoint]


class IrrLabOptionResult(CapitalLensModel):
    """Single cash flow stream option evaluated in the IRR Limitations Laboratory."""

    label: str
    cash_flows: list[FiniteFloat]
    valuation: ValuationResult


class IrrLabCaseResult(CapitalLensModel):
    """Detailed evaluation of one IRR limitation case."""

    case_id: IrrLabCaseId | str
    title: str
    academic_concept: str
    discount_rate: FiniteFloat
    options: list[IrrLabOptionResult]
    crossover_rate: FiniteFloat | None = None
    incremental_cash_flows: list[FiniteFloat] | None = None
    incremental_valuation: ValuationResult | None = None
    naive_irr_choice: str
    npv_recommended_choice: str
    explanation: str


class IrrLabCustomRequest(CapitalLensModel):
    """Custom cash flow stream evaluation request for the IRR Laboratory."""

    label: str = Field(default="Custom Stream", min_length=1, max_length=120)
    cash_flows: list[FiniteFloat] = Field(min_length=2, max_length=51)
    discount_rate: FiniteFloat = Field(default=0.12, gt=-1.0, le=10.0)
    finance_rate: FiniteFloat | None = Field(default=None, gt=-1.0, le=10.0)
    reinvestment_rate: FiniteFloat | None = Field(default=None, gt=-1.0, le=10.0)
    comparison_cash_flows: list[FiniteFloat] | None = Field(
        default=None, min_length=2, max_length=51
    )
    comparison_label: str | None = Field(default=None, max_length=120)


class DecisionPreferences(CapitalLensModel):
    """Optional risk-tolerance thresholds for the explainable decision engine."""

    max_payback_years: FiniteFloat | None = Field(default=None, gt=0.0, le=50.0)
    max_negative_npv_prob: FiniteFloat | None = Field(default=0.25, ge=0.0, le=1.0)
    npv_breakeven_tolerance: FiniteFloat | None = Field(default=10000.0, ge=0.0)
    min_pi: FiniteFloat | None = Field(default=1.0, gt=0.0)


class DecisionCriterion(CapitalLensModel):
    """Individual weighted rule criterion in the decision scorecard."""

    key: str
    label: str
    actual_display: str
    threshold_display: str
    passed: bool
    weight: FiniteFloat
    score: FiniteFloat
    rationale: str


class DecisionRecommendation(CapitalLensModel):
    """Explainable decision engine recommendation output."""

    project_id: str
    verdict: DecisionVerdict
    status_label: DecisionStatusLabel
    confidence_score: FiniteFloat = Field(ge=0.0, le=100.0)
    headline: str
    executive_rationale: str
    criteria: list[DecisionCriterion]
    contradictory_indicators: list[str] = Field(default_factory=list)
    assumptions_impacting_decision: list[str] = Field(default_factory=list)
    key_risks: list[str] = Field(default_factory=list)
    recommended_actions: list[str] = Field(default_factory=list)
    disclaimer: str


class CompareProjectsRequest(CapitalLensModel):
    """Multi-project side-by-side comparison request."""

    project_ids: list[str] = Field(min_length=1, max_length=20)


class CompareProjectEntry(CapitalLensModel):
    """Single project entry in a comparison matrix."""

    project: ProjectResponse
    valuation: ValuationResult


class IncrementalPairComparison(CapitalLensModel):
    """Pairwise incremental cash flow comparison between two mutually exclusive projects."""

    base_project_id: str
    challenger_project_id: str
    base_project_name: str
    challenger_project_name: str
    incremental_cash_flows: list[FiniteFloat]
    incremental_valuation: ValuationResult
    crossover_rate: FiniteFloat | None = None
    ranking_conflict: bool
    explanation: str


class CompareProjectsResponse(CapitalLensModel):
    """Side-by-side multi-project comparison output with ranking conflict detection."""

    projects: list[CompareProjectEntry]
    best_npv_project_id: str | None = None
    best_irr_project_id: str | None = None
    ranking_conflict_detected: bool
    incremental_comparisons: list[IncrementalPairComparison] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)


class ResearchSummaryResponse(CapitalLensModel):
    """Verified research pipeline outputs read from research/results/."""

    available: bool
    generated_at: str | None = None
    academic_context: dict[str, str] = Field(default_factory=dict)
    base_case_results: dict[str, Any] | None = None
    detailed_case_results: dict[str, Any] | None = None
    scenario_results: list[dict[str, Any]] | None = None
    breakeven_results: dict[str, Any] | None = None
    monte_carlo_summary: dict[str, Any] | None = None
    irr_limitation_results: list[dict[str, Any]] | dict[str, Any] | None = None
    final_recommendation: dict[str, Any] | None = None
    reconciliation_report: dict[str, Any] | None = None
    figures: list[str] = Field(default_factory=list)
