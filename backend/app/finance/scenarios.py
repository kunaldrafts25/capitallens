"""Scenario analysis engine: Base/Pessimistic/Optimistic/Custom & probabilistic NPV stats."""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass, field, replace

from app.finance.types import (
    DomainValidationError,
    ProjectAssumptions,
    ValuationResult,
    ensure_finite,
    ensure_non_negative,
    ensure_rate_gt_minus_one,
    sanitize_finite_or_none,
)
from app.finance.valuation import evaluate_project


@dataclass(frozen=True, slots=True)
class ScenarioItemInput:
    """Scenario specification with optional overrides over base ProjectAssumptions."""

    name: str
    probability: float
    annual_gross_savings: float | None = None
    annual_operating_cost: float | None = None
    initial_outlay: float | None = None
    discount_rate: float | None = None
    residual_value: float | None = None
    horizon_years: int | None = None
    savings_realization_pct: float | None = None
    implementation_delay_months: int | None = None
    revenue_growth_rate: float | None = None
    notes: str | None = None
    id: str | None = None


@dataclass(frozen=True, slots=True)
class ScenarioItemResult:
    """Evaluated scenario with its input overrides and computed ValuationResult."""

    id: str
    name: str
    probability: float
    annual_gross_savings: float | None
    annual_operating_cost: float | None
    initial_outlay: float | None
    discount_rate: float | None
    residual_value: float | None
    horizon_years: int | None
    savings_realization_pct: float | None
    implementation_delay_months: int | None
    revenue_growth_rate: float | None
    notes: str | None
    valuation: ValuationResult


@dataclass(frozen=True, slots=True)
class ScenarioAnalysisResult:
    """Aggregate scenario analysis metrics including expected NPV, std dev, and CV."""

    project_id: str
    scenarios: list[ScenarioItemResult]
    expected_npv: float
    npv_std_dev: float
    npv_coefficient_of_variation: float | None
    probability_sum: float
    warnings: list[str] = field(default_factory=list)


def default_benchmark_scenarios(
    assumptions: ProjectAssumptions | None = None,
) -> list[ScenarioItemInput]:
    """Return canonical Pessimistic (0.25), Base (0.50), Optimistic (0.25) scenarios."""
    base_savings = assumptions.annual_gross_savings if assumptions else 900000.0
    delta = 250000.0 if assumptions is None else max(0.0, base_savings * (250000.0 / 900000.0))
    return [
        ScenarioItemInput(
            id="pessimistic",
            name="Pessimistic",
            probability=0.25,
            annual_gross_savings=max(0.0, base_savings - delta),
            notes="Downside scenario with lower annual gross savings realization.",
        ),
        ScenarioItemInput(
            id="base",
            name="Base",
            probability=0.50,
            annual_gross_savings=base_savings,
            notes="Canonical baseline assumptions.",
        ),
        ScenarioItemInput(
            id="optimistic",
            name="Optimistic",
            probability=0.25,
            annual_gross_savings=base_savings + delta,
            notes="Upside scenario with stronger gross savings capture.",
        ),
    ]


def _apply_scenario_overrides(
    base: ProjectAssumptions,
    item: ScenarioItemInput,
) -> ProjectAssumptions:
    """Apply scenario field overrides cleanly while keeping base assumptions immutable."""
    updates: dict[str, object] = {}
    if item.annual_gross_savings is not None:
        updates["annual_gross_savings"] = ensure_finite(
            item.annual_gross_savings, f"scenario[{item.name}].annual_gross_savings"
        )
    if item.annual_operating_cost is not None:
        updates["annual_operating_cost"] = ensure_finite(
            item.annual_operating_cost, f"scenario[{item.name}].annual_operating_cost"
        )
    if item.initial_outlay is not None:
        updates["initial_outlay"] = ensure_non_negative(
            item.initial_outlay, f"scenario[{item.name}].initial_outlay"
        )
    if item.discount_rate is not None:
        updates["discount_rate"] = ensure_rate_gt_minus_one(
            item.discount_rate, f"scenario[{item.name}].discount_rate"
        )
    if item.residual_value is not None:
        updates["residual_value"] = ensure_finite(
            item.residual_value, f"scenario[{item.name}].residual_value"
        )
    if item.horizon_years is not None:
        if isinstance(item.horizon_years, bool) or not isinstance(item.horizon_years, int):
            raise DomainValidationError(
                "Scenario horizon_years must be an integer >= 1.",
                field_name=f"scenario[{item.name}].horizon_years",
            )
        if item.horizon_years < 1:
            raise DomainValidationError(
                "Scenario horizon_years must be >= 1.",
                field_name=f"scenario[{item.name}].horizon_years",
            )
        updates["horizon_years"] = item.horizon_years
        if base.annual_overrides:
            updates["annual_overrides"] = tuple(
                ov for ov in base.annual_overrides if ov.period <= item.horizon_years
            )
        if (
            base.replacement_capex_year is not None
            and base.replacement_capex_year > item.horizon_years
        ):
            updates["replacement_capex_year"] = None
            updates["replacement_capex_amount"] = 0.0
    if item.savings_realization_pct is not None:
        updates["savings_realization_pct"] = ensure_non_negative(
            item.savings_realization_pct, f"scenario[{item.name}].savings_realization_pct"
        )
    if item.implementation_delay_months is not None:
        if (
            isinstance(item.implementation_delay_months, bool)
            or not isinstance(item.implementation_delay_months, int)
            or not (0 <= item.implementation_delay_months <= 24)
        ):
            raise DomainValidationError(
                "Scenario implementation_delay_months must be an integer between 0 and 24.",
                field_name=f"scenario[{item.name}].implementation_delay_months",
            )
        updates["implementation_delay_months"] = item.implementation_delay_months
    if item.revenue_growth_rate is not None:
        updates["revenue_growth_rate"] = ensure_rate_gt_minus_one(
            item.revenue_growth_rate, f"scenario[{item.name}].revenue_growth_rate"
        )

    return replace(base, **updates)


def analyze_scenarios(
    assumptions: ProjectAssumptions,
    scenarios: Sequence[ScenarioItemInput],
    *,
    project_id: str = "stateless",
    strict_probabilities: bool = True,
) -> ScenarioAnalysisResult:
    """Evaluate scenarios and compute probability-weighted Expected NPV, Std Dev, and CV."""
    if not scenarios:
        raise DomainValidationError(
            "At least one scenario is required.",
            field_name="scenarios",
        )

    probs = [
        ensure_non_negative(s.probability, f"scenarios[{i}].probability")
        for i, s in enumerate(scenarios)
    ]
    prob_sum = float(sum(probs))
    warnings: list[str] = []

    if strict_probabilities and abs(prob_sum - 1.0) > 1e-3:
        raise DomainValidationError(
            f"Scenario probabilities must sum to 1.0 (received {prob_sum:.6f}).",
            field_name="scenarios",
        )
    if prob_sum <= 0.0:
        raise DomainValidationError(
            "Sum of scenario probabilities must be > 0.",
            field_name="scenarios",
        )
    if abs(prob_sum - 1.0) > 1e-6:
        warnings.append(
            f"Scenario probabilities sum to {prob_sum:.4f}; weights normalized for E[NPV] "
            "and σ(NPV)."
        )

    norm_weights = [p / prob_sum for p in probs]
    results: list[ScenarioItemResult] = []
    for idx, item in enumerate(scenarios):
        scenario_assumptions = _apply_scenario_overrides(assumptions, item)
        val = evaluate_project(scenario_assumptions)
        scenario_id = item.id or f"scenario-{idx + 1}"
        results.append(
            ScenarioItemResult(
                id=scenario_id,
                name=item.name,
                probability=probs[idx],
                annual_gross_savings=item.annual_gross_savings,
                annual_operating_cost=item.annual_operating_cost,
                initial_outlay=item.initial_outlay,
                discount_rate=item.discount_rate,
                residual_value=item.residual_value,
                horizon_years=item.horizon_years,
                savings_realization_pct=item.savings_realization_pct,
                implementation_delay_months=item.implementation_delay_months,
                revenue_growth_rate=item.revenue_growth_rate,
                notes=item.notes,
                valuation=val,
            )
        )

    expected_npv = float(
        sum(w * r.valuation.npv for w, r in zip(norm_weights, results, strict=True))
    )
    variance = sum(
        w * ((r.valuation.npv - expected_npv) ** 2)
        for w, r in zip(norm_weights, results, strict=True)
    )
    std_dev = math.sqrt(max(0.0, float(variance)))
    cv = sanitize_finite_or_none(std_dev / abs(expected_npv)) if abs(expected_npv) > 1e-9 else None

    return ScenarioAnalysisResult(
        project_id=project_id,
        scenarios=results,
        expected_npv=expected_npv,
        npv_std_dev=std_dev,
        npv_coefficient_of_variation=cv,
        probability_sum=prob_sum,
        warnings=warnings,
    )
