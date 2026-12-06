"""Adapters mapping between ORM models, Pydantic v2 DTOs, and pure domain dataclasses."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from app.core.exceptions import ValidationDomainError
from app.core.hashing import compute_config_hash
from app.finance.decision import DecisionPreferences as DomainDecisionPreferences
from app.finance.decision import DecisionRecommendation as DomainDecisionRecommendation
from app.finance.irr_lab import IrrLabCaseResult as DomainIrrLabCaseResult
from app.finance.scenarios import ScenarioAnalysisResult as DomainScenarioAnalysisResult
from app.finance.scenarios import ScenarioItemInput as DomainScenarioItemInput
from app.finance.sensitivity import BreakEvenItem as DomainBreakEvenItem
from app.finance.sensitivity import TornadoItem as DomainTornadoItem
from app.finance.sensitivity import TwoWaySensitivityResult as DomainTwoWayResult
from app.finance.types import DomainValidationError
from app.finance.types import ProjectAssumptions as DomainProjectAssumptions
from app.finance.types import ValuationResult as DomainValuationResult
from app.finance.types import YearOverride as DomainYearOverride
from app.finance.wacc import WaccInput as DomainWaccInput
from app.finance.wacc import WaccResult as DomainWaccResult
from app.models import ProjectAssumptionsModel, ProjectModel, ScenarioModel, WaccConfigModel
from app.schemas import (
    BreakEvenItem,
    CashFlowPeriodRow,
    DecisionCriterion,
    DecisionPreferences,
    DecisionRecommendation,
    IrrLabCaseResult,
    IrrLabOptionResult,
    MonteCarloCdfPoint,
    MonteCarloHistogramBin,
    MonteCarloPercentiles,
    MonteCarloRequest,
    MonteCarloResponse,
    NpvProfilePoint,
    ProjectAssumptions,
    ProjectDetailResponse,
    ProjectResponse,
    ScenarioAnalysisResponse,
    ScenarioItemInput,
    ScenarioItemResult,
    TornadoItem,
    TwoWaySensitivityResponse,
    ValuationResult,
    ValuationSummary,
    WaccInput,
    WaccResult,
    YearOverride,
    ensure_finite_structure,
)
from app.simulation.monte_carlo import DistributionParams as DomainDistributionParams
from app.simulation.monte_carlo import DistributionSpec as DomainDistributionSpec
from app.simulation.monte_carlo import MonteCarloRequest as DomainMonteCarloRequest
from app.simulation.monte_carlo import MonteCarloResult as DomainMonteCarloResult


def run_domain_call[T](fn: Callable[[], T]) -> T:
    """Execute a pure finance/simulation call and translate DomainValidationError to HTTP 422."""
    try:
        return fn()
    except DomainValidationError as exc:
        details = []
        if exc.field_name is not None or exc.reason:
            details.append({"field": exc.field_name, "reason": exc.reason})
        raise ValidationDomainError(exc.message, details=details) from exc


def orm_assumptions_to_schema(model: ProjectAssumptionsModel) -> ProjectAssumptions:
    """Convert ORM ProjectAssumptionsModel into Pydantic ProjectAssumptions."""
    overrides = [YearOverride(**ov) for ov in (model.annual_overrides_json or [])]
    return ProjectAssumptions(
        mode=model.mode,  # type: ignore[arg-type]
        currency=model.currency,  # type: ignore[arg-type]
        horizon_years=model.horizon_years,
        initial_outlay=model.initial_outlay,
        one_time_implementation_cost_y0=model.one_time_implementation_cost_y0,
        software_license_cost=model.software_license_cost,
        infrastructure_cost=model.infrastructure_cost,
        implementation_cost=model.implementation_cost,
        training_cost=model.training_cost,
        discount_rate=model.discount_rate,
        reinvestment_rate=model.reinvestment_rate,
        finance_rate=model.finance_rate,
        annual_gross_savings=model.annual_gross_savings,
        annual_operating_cost=model.annual_operating_cost,
        residual_value=model.residual_value,
        additional_annual_revenue=model.additional_annual_revenue,
        savings_realization_pct=model.savings_realization_pct,
        implementation_delay_months=model.implementation_delay_months,
        replacement_capex_year=model.replacement_capex_year,
        replacement_capex_amount=model.replacement_capex_amount,
        initial_working_capital=model.initial_working_capital,
        allow_negative_tax_shield=model.allow_negative_tax_shield,
        price_basis=model.price_basis,  # type: ignore[arg-type]
        inflation_rate=model.inflation_rate,
        revenue_growth_rate=model.revenue_growth_rate,
        cost_inflation_rate=model.cost_inflation_rate,
        tax_rate=model.tax_rate,
        depreciation_method=model.depreciation_method,  # type: ignore[arg-type]
        depreciable_base=model.depreciable_base,
        useful_life_years=model.useful_life_years,
        wdv_rate=model.wdv_rate,
        working_capital_pct_of_savings=model.working_capital_pct_of_savings,
        recover_working_capital_at_end=model.recover_working_capital_at_end,
        annual_overrides=overrides,
    )


def compute_assumptions_hash(assumptions: ProjectAssumptions) -> str:
    """Compute canonical SHA-256 hash over ProjectAssumptions for stale-snapshot prevention."""
    return compute_config_hash(assumptions.model_dump(mode="json"))


def schema_assumptions_to_domain(schema: ProjectAssumptions) -> DomainProjectAssumptions:
    """Convert Pydantic ProjectAssumptions into pure domain dataclass."""
    overrides = tuple(
        DomainYearOverride(
            period=ov.period,
            gross_benefit=ov.gross_benefit,
            operating_cost=ov.operating_cost,
            capex_outflow=ov.capex_outflow,
            delta_working_capital=ov.delta_working_capital,
            one_off_adjustment=ov.one_off_adjustment,
            direct_net_cash_flow=ov.direct_net_cash_flow,
        )
        for ov in schema.annual_overrides
    )
    return DomainProjectAssumptions(
        mode=schema.mode,
        currency=schema.currency,
        horizon_years=schema.horizon_years,
        initial_outlay=schema.initial_outlay,
        one_time_implementation_cost_y0=schema.one_time_implementation_cost_y0,
        software_license_cost=schema.software_license_cost,
        infrastructure_cost=schema.infrastructure_cost,
        implementation_cost=schema.implementation_cost,
        training_cost=schema.training_cost,
        discount_rate=schema.discount_rate,
        reinvestment_rate=schema.reinvestment_rate,
        finance_rate=schema.finance_rate,
        annual_gross_savings=schema.annual_gross_savings,
        annual_operating_cost=schema.annual_operating_cost,
        residual_value=schema.residual_value,
        additional_annual_revenue=schema.additional_annual_revenue,
        savings_realization_pct=schema.savings_realization_pct,
        implementation_delay_months=schema.implementation_delay_months,
        replacement_capex_year=schema.replacement_capex_year,
        replacement_capex_amount=schema.replacement_capex_amount,
        initial_working_capital=schema.initial_working_capital,
        allow_negative_tax_shield=schema.allow_negative_tax_shield,
        price_basis=schema.price_basis,
        inflation_rate=schema.inflation_rate,
        revenue_growth_rate=schema.revenue_growth_rate,
        cost_inflation_rate=schema.cost_inflation_rate,
        tax_rate=schema.tax_rate,
        depreciation_method=schema.depreciation_method,
        depreciable_base=schema.depreciable_base,
        useful_life_years=schema.useful_life_years,
        wdv_rate=schema.wdv_rate,
        working_capital_pct_of_savings=schema.working_capital_pct_of_savings,
        recover_working_capital_at_end=schema.recover_working_capital_at_end,
        annual_overrides=overrides,
    )


def domain_valuation_to_schema(res: DomainValuationResult) -> ValuationResult:
    """Convert pure domain ValuationResult dataclass into Pydantic ValuationResult."""
    payload: dict[str, Any] = {
        "discount_rate": res.discount_rate,
        "npv": res.npv,
        "irr": res.irr,
        "irr_status": str(
            res.irr_status.value if hasattr(res.irr_status, "value") else res.irr_status
        ),
        "mirr": res.mirr,
        "profitability_index": res.profitability_index,
        "simple_payback_years": res.simple_payback_years,
        "discounted_payback_years": res.discounted_payback_years,
        "total_roi": res.total_roi,
        "annualized_roi": res.annualized_roi,
        "pv_of_inflows": res.pv_of_inflows,
        "pv_of_outflows": res.pv_of_outflows,
        "irr_roots": list(res.irr_roots),
        "sign_changes_count": res.sign_changes_count,
        "irr_warning": res.irr_warning,
        "mirr_finance_rate": res.mirr_finance_rate,
        "mirr_reinvestment_rate": res.mirr_reinvestment_rate,
        "npv_profile": [NpvProfilePoint(rate=pt.rate, npv=pt.npv) for pt in res.npv_profile],
        "cash_flows": [
            CashFlowPeriodRow(
                period=row.period,
                label=row.label,
                gross_benefit=row.gross_benefit,
                operating_cost=row.operating_cost,
                ebitda=row.ebitda,
                depreciation=row.depreciation,
                ebit=row.ebit,
                tax=row.tax,
                nopat=row.nopat,
                capex_outflow=row.capex_outflow,
                delta_working_capital=row.delta_working_capital,
                terminal_value=row.terminal_value,
                net_cash_flow=row.net_cash_flow,
                discount_factor=row.discount_factor,
                present_value=row.present_value,
                cumulative_cash_flow=row.cumulative_cash_flow,
                cumulative_present_value=row.cumulative_present_value,
            )
            for row in res.cash_flows
        ],
        "warnings": list(res.warnings),
    }
    return ValuationResult.model_validate(ensure_finite_structure(payload))


def valuation_to_summary(val: ValuationResult) -> ValuationSummary:
    """Extract compact ValuationSummary from full ValuationResult."""
    return ValuationSummary(
        discount_rate=val.discount_rate,
        npv=val.npv,
        irr=val.irr,
        irr_status=val.irr_status,
        mirr=val.mirr,
        profitability_index=val.profitability_index,
        simple_payback_years=val.simple_payback_years,
        discounted_payback_years=val.discounted_payback_years,
        total_roi=val.total_roi,
        annualized_roi=val.annualized_roi,
    )


def orm_project_to_response(
    project: ProjectModel,
    *,
    latest_summary: ValuationSummary | None = None,
) -> ProjectResponse:
    """Convert ORM ProjectModel into Pydantic ProjectResponse."""
    assert project.assumptions is not None
    return ProjectResponse(
        id=project.id,
        name=project.name,
        code=project.code,
        category=project.category,
        description=project.description,
        organization_label=project.organization_label,
        is_hypothetical=project.is_hypothetical,
        is_benchmark=project.is_benchmark,
        is_locked=project.is_locked,
        config_hash=project.config_hash,
        tags=list(project.tags_json or []),
        assumptions=orm_assumptions_to_schema(project.assumptions),
        created_at=project.created_at,
        updated_at=project.updated_at,
        latest_summary=latest_summary,
    )


def orm_project_to_detail(
    project: ProjectModel,
    *,
    valuation: ValuationResult,
) -> ProjectDetailResponse:
    """Convert ORM ProjectModel + fresh ValuationResult into ProjectDetailResponse."""
    assert project.assumptions is not None
    return ProjectDetailResponse(
        id=project.id,
        name=project.name,
        code=project.code,
        category=project.category,
        description=project.description,
        organization_label=project.organization_label,
        is_hypothetical=project.is_hypothetical,
        is_benchmark=project.is_benchmark,
        is_locked=project.is_locked,
        config_hash=project.config_hash,
        tags=list(project.tags_json or []),
        assumptions=orm_assumptions_to_schema(project.assumptions),
        created_at=project.created_at,
        updated_at=project.updated_at,
        latest_summary=valuation_to_summary(valuation),
        valuation=valuation,
    )


def schema_wacc_to_domain(schema: WaccInput) -> DomainWaccInput:
    """Convert Pydantic WaccInput into pure domain WaccInput."""
    return DomainWaccInput(
        risk_free_rate=schema.risk_free_rate,
        beta=schema.beta,
        equity_risk_premium=schema.equity_risk_premium,
        size_or_specific_premium=schema.size_or_specific_premium,
        pre_tax_cost_of_debt=schema.pre_tax_cost_of_debt,
        tax_rate=schema.tax_rate,
        equity_weight=schema.equity_weight,
        debt_weight=schema.debt_weight,
        market_value_equity=schema.market_value_equity,
        market_value_debt=schema.market_value_debt,
        project_risk_adjustment=schema.project_risk_adjustment,
    )


def orm_wacc_to_domain(model: WaccConfigModel) -> DomainWaccInput:
    """Convert ORM WaccConfigModel into pure domain WaccInput."""
    return DomainWaccInput(
        risk_free_rate=model.risk_free_rate,
        beta=model.beta,
        equity_risk_premium=model.equity_risk_premium,
        size_or_specific_premium=model.size_or_specific_premium,
        pre_tax_cost_of_debt=model.pre_tax_cost_of_debt,
        tax_rate=model.tax_rate,
        equity_weight=model.equity_weight,
        debt_weight=model.debt_weight,
        market_value_equity=model.market_value_equity,
        market_value_debt=model.market_value_debt,
        project_risk_adjustment=model.project_risk_adjustment,
    )


def domain_wacc_to_schema(res: DomainWaccResult) -> WaccResult:
    """Convert domain WaccResult into Pydantic WaccResult."""
    return WaccResult.model_validate(
        ensure_finite_structure(
            {
                "risk_free_rate": res.risk_free_rate,
                "beta": res.beta,
                "equity_risk_premium": res.equity_risk_premium,
                "size_or_specific_premium": res.size_or_specific_premium,
                "pre_tax_cost_of_debt": res.pre_tax_cost_of_debt,
                "tax_rate": res.tax_rate,
                "equity_weight": res.equity_weight,
                "debt_weight": res.debt_weight,
                "market_value_equity": res.market_value_equity,
                "market_value_debt": res.market_value_debt,
                "project_risk_adjustment": res.project_risk_adjustment,
                "cost_of_equity": res.cost_of_equity,
                "after_tax_cost_of_debt": res.after_tax_cost_of_debt,
                "wacc": res.wacc,
                "recommended_hurdle_rate": res.recommended_hurdle_rate,
                "warnings": list(res.warnings),
            }
        )
    )


def scenario_orm_to_domain_input(model: ScenarioModel) -> DomainScenarioItemInput:
    """Convert ORM ScenarioModel into domain ScenarioItemInput."""
    return DomainScenarioItemInput(
        id=model.id,
        name=model.name,
        probability=model.probability,
        annual_gross_savings=model.annual_gross_savings,
        annual_operating_cost=model.annual_operating_cost,
        initial_outlay=model.initial_outlay,
        discount_rate=model.discount_rate,
        residual_value=model.residual_value,
        horizon_years=model.horizon_years,
        savings_realization_pct=model.savings_realization_pct,
        implementation_delay_months=model.implementation_delay_months,
        revenue_growth_rate=model.revenue_growth_rate,
        notes=model.notes,
    )


def scenario_schema_to_domain_input(
    item: ScenarioItemInput, *, scenario_id: str | None = None
) -> DomainScenarioItemInput:
    """Convert Pydantic ScenarioItemInput into domain ScenarioItemInput."""
    return DomainScenarioItemInput(
        id=scenario_id,
        name=item.name,
        probability=item.probability,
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
    )


def domain_scenario_analysis_to_schema(
    res: DomainScenarioAnalysisResult,
    *,
    scenario_ids: list[str] | None = None,
) -> ScenarioAnalysisResponse:
    """Convert domain ScenarioAnalysisResult into Pydantic ScenarioAnalysisResponse."""
    items: list[ScenarioItemResult] = []
    for idx, item in enumerate(res.scenarios):
        val_schema = domain_valuation_to_schema(item.valuation)
        resolved_id = scenario_ids[idx] if scenario_ids and idx < len(scenario_ids) else item.id
        items.append(
            ScenarioItemResult(
                id=resolved_id,
                name=item.name,
                probability=item.probability,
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
                valuation=valuation_to_summary(val_schema),
            )
        )
    return ScenarioAnalysisResponse.model_validate(
        ensure_finite_structure(
            {
                "project_id": res.project_id,
                "scenarios": [it.model_dump(mode="json") for it in items],
                "expected_npv": res.expected_npv,
                "npv_std_dev": res.npv_std_dev,
                "npv_coefficient_of_variation": res.npv_coefficient_of_variation,
                "probability_sum": res.probability_sum,
            }
        )
    )


def domain_tornado_item_to_schema(item: DomainTornadoItem) -> TornadoItem:
    return TornadoItem.model_validate(
        ensure_finite_structure(
            {
                "variable_key": item.variable_key,
                "variable_label": item.variable_label,
                "base_input": item.base_input,
                "low_input": item.low_input,
                "high_input": item.high_input,
                "low_npv": item.low_npv,
                "high_npv": item.high_npv,
                "base_npv": item.base_npv,
                "swing_abs": item.swing_abs,
            }
        )
    )


def domain_two_way_to_schema(res: DomainTwoWayResult) -> TwoWaySensitivityResponse:
    return TwoWaySensitivityResponse.model_validate(
        ensure_finite_structure(
            {
                "x_variable": res.x_variable,
                "y_variable": res.y_variable,
                "x_values": list(res.x_values),
                "y_values": list(res.y_values),
                "npv_matrix": res.npv_matrix,
                "irr_matrix": res.irr_matrix,
            }
        )
    )


def domain_breakeven_item_to_schema(item: DomainBreakEvenItem) -> BreakEvenItem:
    return BreakEvenItem.model_validate(
        ensure_finite_structure(
            {
                "variable_key": item.variable_key,
                "variable_label": item.variable_label,
                "base_value": item.base_value,
                "break_even_value": item.break_even_value,
                "margin_of_safety_pct": item.margin_of_safety_pct,
                "achieved": item.achieved,
                "interpretation": item.interpretation,
            }
        )
    )


def schema_mc_to_domain(req: MonteCarloRequest) -> DomainMonteCarloRequest:
    specs = [
        DomainDistributionSpec(
            variable_key=spec.variable_key,
            distribution=spec.distribution,
            params=DomainDistributionParams(
                min=spec.params.min,
                mode=spec.params.mode,
                max=spec.params.max,
                mean=spec.params.mean,
                std=spec.params.std,
            ),
        )
        for spec in req.distributions
    ]
    return DomainMonteCarloRequest(
        iterations=req.iterations,
        seed=req.seed,
        bins=req.bins,
        distributions=specs,
        correlation_matrix=req.correlation_matrix,
    )


def domain_mc_to_schema(res: DomainMonteCarloResult) -> MonteCarloResponse:
    corr_mode = (
        res.correlation_mode.value
        if hasattr(res.correlation_mode, "value")
        else str(res.correlation_mode)
    )
    return MonteCarloResponse.model_validate(
        ensure_finite_structure(
            {
                "project_id": res.project_id,
                "iterations": res.iterations,
                "seed": res.seed,
                "hurdle_rate": res.hurdle_rate,
                "correlation_mode": corr_mode,
                "disclaimer": res.disclaimer,
                "mean_npv": res.mean_npv,
                "median_npv": res.median_npv,
                "std_npv": res.std_npv,
                "min_npv": res.min_npv,
                "max_npv": res.max_npv,
                "prob_npv_positive": res.prob_npv_positive,
                "prob_irr_above_hurdle": res.prob_irr_above_hurdle,
                "var_5_pct": res.var_5_pct,
                "cvar_5_pct": res.cvar_5_pct,
                "percentiles": MonteCarloPercentiles(
                    p5=res.percentiles.p5,
                    p10=res.percentiles.p10,
                    p25=res.percentiles.p25,
                    p50=res.percentiles.p50,
                    p75=res.percentiles.p75,
                    p90=res.percentiles.p90,
                    p95=res.percentiles.p95,
                ).model_dump(mode="json"),
                "histogram": [
                    MonteCarloHistogramBin(
                        bin_start=b.bin_start,
                        bin_end=b.bin_end,
                        count=b.count,
                        density=b.density,
                    ).model_dump(mode="json")
                    for b in res.histogram
                ],
                "cdf_curve": [
                    MonteCarloCdfPoint(
                        value=pt.value, cumulative_prob=pt.cumulative_prob
                    ).model_dump(mode="json")
                    for pt in res.cdf_curve
                ],
            }
        )
    )


def schema_mc_to_domain_result(schema: MonteCarloResponse) -> DomainMonteCarloResult:
    """Hydrate pure domain MonteCarloResult from persisted MonteCarloResponse JSON."""
    from app.finance.types import CorrelationMode as DomainCorrelationMode
    from app.simulation.monte_carlo import (
        CdfPoint as DomainCdfPoint,
    )
    from app.simulation.monte_carlo import (
        HistogramBin as DomainHistogramBin,
    )
    from app.simulation.monte_carlo import (
        PercentileSummary as DomainPercentileSummary,
    )

    return DomainMonteCarloResult(
        project_id=schema.project_id,
        iterations=schema.iterations,
        seed=schema.seed,
        hurdle_rate=schema.hurdle_rate,
        correlation_mode=DomainCorrelationMode(schema.correlation_mode),
        disclaimer=schema.disclaimer,
        mean_npv=schema.mean_npv,
        median_npv=schema.median_npv,
        std_npv=schema.std_npv,
        min_npv=schema.min_npv,
        max_npv=schema.max_npv,
        prob_npv_positive=schema.prob_npv_positive,
        prob_irr_above_hurdle=schema.prob_irr_above_hurdle,
        var_5_pct=schema.var_5_pct,
        cvar_5_pct=schema.cvar_5_pct,
        percentiles=DomainPercentileSummary(
            p5=schema.percentiles.p5,
            p10=schema.percentiles.p10,
            p25=schema.percentiles.p25,
            p50=schema.percentiles.p50,
            p75=schema.percentiles.p75,
            p90=schema.percentiles.p90,
            p95=schema.percentiles.p95,
        ),
        histogram=[
            DomainHistogramBin(
                bin_start=b.bin_start,
                bin_end=b.bin_end,
                count=b.count,
                density=b.density,
            )
            for b in schema.histogram
        ],
        cdf_curve=[
            DomainCdfPoint(value=pt.value, cumulative_prob=pt.cumulative_prob)
            for pt in schema.cdf_curve
        ],
    )


def domain_irr_lab_to_schema(case: DomainIrrLabCaseResult) -> IrrLabCaseResult:
    options = [
        IrrLabOptionResult(
            label=opt.label,
            cash_flows=list(opt.cash_flows),
            valuation=domain_valuation_to_schema(opt.valuation),
        )
        for opt in case.options
    ]
    inc_val = (
        domain_valuation_to_schema(case.incremental_valuation)
        if case.incremental_valuation is not None
        else None
    )
    return IrrLabCaseResult.model_validate(
        ensure_finite_structure(
            {
                "case_id": case.case_id,
                "title": case.title,
                "academic_concept": case.academic_concept,
                "discount_rate": case.discount_rate,
                "options": [o.model_dump(mode="json") for o in options],
                "crossover_rate": case.crossover_rate,
                "incremental_cash_flows": (
                    list(case.incremental_cash_flows)
                    if case.incremental_cash_flows is not None
                    else None
                ),
                "incremental_valuation": inc_val.model_dump(mode="json") if inc_val else None,
                "naive_irr_choice": case.naive_irr_choice,
                "npv_recommended_choice": case.npv_recommended_choice,
                "explanation": case.explanation,
            }
        )
    )


def schema_decision_prefs_to_domain(prefs: DecisionPreferences | None) -> DomainDecisionPreferences:
    if prefs is None:
        return DomainDecisionPreferences()
    return DomainDecisionPreferences(
        max_payback_years=prefs.max_payback_years,
        max_negative_npv_prob=prefs.max_negative_npv_prob,
        npv_breakeven_tolerance=prefs.npv_breakeven_tolerance,
        min_pi=prefs.min_pi,
    )


def domain_decision_to_schema(rec: DomainDecisionRecommendation) -> DecisionRecommendation:
    verdict = rec.verdict.value if hasattr(rec.verdict, "value") else str(rec.verdict)
    status_label = (
        rec.status_label.value if hasattr(rec.status_label, "value") else str(rec.status_label)
    )
    return DecisionRecommendation.model_validate(
        ensure_finite_structure(
            {
                "project_id": rec.project_id,
                "verdict": verdict,
                "status_label": status_label,
                "confidence_score": rec.confidence_score,
                "headline": rec.headline,
                "executive_rationale": rec.executive_rationale,
                "criteria": [
                    DecisionCriterion(
                        key=c.key,
                        label=c.label,
                        actual_display=c.actual_display,
                        threshold_display=c.threshold_display,
                        passed=c.passed,
                        weight=c.weight,
                        score=c.score,
                        rationale=c.rationale,
                    ).model_dump(mode="json")
                    for c in rec.criteria
                ],
                "contradictory_indicators": list(rec.contradictory_indicators),
                "assumptions_impacting_decision": list(rec.assumptions_impacting_decision),
                "key_risks": list(rec.key_risks),
                "recommended_actions": list(rec.recommended_actions),
                "disclaimer": rec.disclaimer,
            }
        )
    )
