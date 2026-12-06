"""Application services for Valuation, WACC, Scenarios, Sensitivity, Monte Carlo, and Decisions."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.finance.decision import evaluate_decision
from app.finance.irr_lab import evaluate_custom_irr_lab, get_canonical_irr_lab_cases
from app.finance.scenarios import analyze_scenarios, default_benchmark_scenarios
from app.finance.sensitivity import calculate_breakeven, tornado_sensitivity, two_way_sensitivity
from app.finance.valuation import evaluate_cash_flows, evaluate_project
from app.finance.wacc import calculate_wacc
from app.models import ProjectModel
from app.reporting import ProjectReportBundle
from app.repositories import AnalysisRepository, AuditRepository, ProjectRepository
from app.schemas import (
    BreakEvenResponse,
    DecisionPreferences,
    DecisionRecommendation,
    IrrLabCaseResult,
    IrrLabCustomRequest,
    MonteCarloRequest,
    MonteCarloResponse,
    ProjectAssumptions,
    ScenarioAnalysisResponse,
    ScenarioPutRequest,
    TornadoRequest,
    TornadoResponse,
    TwoWaySensitivityRequest,
    TwoWaySensitivityResponse,
    ValuationResult,
    WaccInput,
    WaccResult,
    WaccSaveRequest,
)
from app.services.mappers import (
    compute_assumptions_hash,
    domain_breakeven_item_to_schema,
    domain_decision_to_schema,
    domain_irr_lab_to_schema,
    domain_mc_to_schema,
    domain_scenario_analysis_to_schema,
    domain_tornado_item_to_schema,
    domain_two_way_to_schema,
    domain_valuation_to_schema,
    domain_wacc_to_schema,
    orm_assumptions_to_schema,
    orm_project_to_detail,
    orm_wacc_to_domain,
    run_domain_call,
    scenario_orm_to_domain_input,
    scenario_schema_to_domain_input,
    schema_assumptions_to_domain,
    schema_decision_prefs_to_domain,
    schema_mc_to_domain,
    schema_mc_to_domain_result,
    schema_wacc_to_domain,
    valuation_to_summary,
)
from app.services.project_service import (
    ensure_fresh_valuation,
    evaluate_and_snapshot_project,
    get_project_or_404,
)
from app.simulation.monte_carlo import run_monte_carlo


def evaluate_stateless_valuation(assumptions: ProjectAssumptions) -> ValuationResult:
    """Compute valuation directly from ProjectAssumptions without persisting."""
    domain_assumptions = schema_assumptions_to_domain(assumptions)
    domain_val = run_domain_call(lambda: evaluate_project(domain_assumptions))
    return domain_valuation_to_schema(domain_val)


def recompute_project_valuation(db: Session, project_id: str) -> ValuationResult:
    """Force fresh valuation recomputation and persist a new ValuationSnapshot."""
    project = get_project_or_404(db, project_id)
    val = evaluate_and_snapshot_project(db, project)
    AuditRepository(db).log_event(
        action="VALUATION_EVALUATED",
        entity_type="valuation_snapshot",
        entity_id=project.id,
        project_id=project.id,
        details={"npv": val.npv, "irr_status": val.irr_status},
    )
    db.commit()
    return val


def calculate_stateless_wacc(payload: WaccInput) -> WaccResult:
    """Compute CAPM & WACC without database persistence."""
    domain_in = schema_wacc_to_domain(payload)
    domain_res = run_domain_call(lambda: calculate_wacc(domain_in))
    return domain_wacc_to_schema(domain_res)


def get_project_wacc(db: Session, project_id: str) -> WaccResult:
    """Return saved project WACC config or compute default baseline WACC for the project."""
    project = get_project_or_404(db, project_id)
    if project.wacc_config is not None:
        domain_in = orm_wacc_to_domain(project.wacc_config)
        domain_res = run_domain_call(lambda: calculate_wacc(domain_in))
        return domain_wacc_to_schema(domain_res)

    assert project.assumptions is not None
    default_in = WaccInput(tax_rate=project.assumptions.tax_rate)
    domain_res = run_domain_call(lambda: calculate_wacc(schema_wacc_to_domain(default_in)))
    return domain_wacc_to_schema(domain_res)


def save_project_wacc(
    db: Session,
    project_id: str,
    payload: WaccSaveRequest,
) -> WaccResult:
    """Persist project WACC config and optionally apply recommended hurdle rate to project."""
    project = get_project_or_404(db, project_id)
    assert project.assumptions is not None

    domain_in = schema_wacc_to_domain(payload)
    domain_res = run_domain_call(lambda: calculate_wacc(domain_in))
    wacc_schema = domain_wacc_to_schema(domain_res)

    wacc_fields = {
        "risk_free_rate": wacc_schema.risk_free_rate,
        "beta": wacc_schema.beta,
        "equity_risk_premium": wacc_schema.equity_risk_premium,
        "size_or_specific_premium": wacc_schema.size_or_specific_premium,
        "pre_tax_cost_of_debt": wacc_schema.pre_tax_cost_of_debt,
        "tax_rate": wacc_schema.tax_rate,
        "equity_weight": wacc_schema.equity_weight,
        "debt_weight": wacc_schema.debt_weight,
        "market_value_equity": wacc_schema.market_value_equity,
        "market_value_debt": wacc_schema.market_value_debt,
        "project_risk_adjustment": wacc_schema.project_risk_adjustment,
    }
    AnalysisRepository(db).upsert_wacc_config(
        project_id=project.id,
        wacc_fields=wacc_fields,
        result_json=wacc_schema.model_dump(mode="json"),
        apply_to_project=payload.apply_as_hurdle_rate,
    )

    if payload.apply_as_hurdle_rate:
        assumptions_schema = orm_assumptions_to_schema(project.assumptions)
        updated_dict = assumptions_schema.model_dump(mode="json")
        updated_dict["discount_rate"] = wacc_schema.recommended_hurdle_rate
        updated_assumptions = ProjectAssumptions.model_validate(updated_dict)
        new_hash = compute_assumptions_hash(updated_assumptions)
        ProjectRepository(db).update_project(
            project,
            metadata_updates={},
            assumptions_updates=updated_assumptions.model_dump(mode="json"),
            config_hash=new_hash,
        )
        evaluate_and_snapshot_project(db, project)

    AuditRepository(db).log_event(
        action="WACC_UPDATED",
        entity_type="wacc_config",
        entity_id=project.id,
        project_id=project.id,
        details={
            "wacc": wacc_schema.wacc,
            "recommended_hurdle_rate": wacc_schema.recommended_hurdle_rate,
            "applied": payload.apply_as_hurdle_rate,
        },
    )
    db.commit()
    return wacc_schema


def _evaluate_and_sync_scenarios(
    db: Session,
    project: ProjectModel,
) -> tuple[ScenarioAnalysisResponse, Any]:
    assert project.assumptions is not None
    assumptions_schema = orm_assumptions_to_schema(project.assumptions)
    domain_assumptions = schema_assumptions_to_domain(assumptions_schema)
    current_hash = compute_assumptions_hash(assumptions_schema)

    analysis_repo = AnalysisRepository(db)
    existing = analysis_repo.list_scenarios(project.id)

    if not existing:
        default_inputs = default_benchmark_scenarios(domain_assumptions)
        analysis_res = run_domain_call(
            lambda: analyze_scenarios(
                domain_assumptions,
                default_inputs,
                project_id=project.id,
                strict_probabilities=True,
            )
        )
        payload = []
        for idx, sc_in in enumerate(default_inputs):
            val_schema = domain_valuation_to_schema(analysis_res.scenarios[idx].valuation)
            payload.append(
                {
                    "name": sc_in.name,
                    "probability": sc_in.probability,
                    "annual_gross_savings": sc_in.annual_gross_savings,
                    "annual_operating_cost": sc_in.annual_operating_cost,
                    "initial_outlay": sc_in.initial_outlay,
                    "discount_rate": sc_in.discount_rate,
                    "residual_value": sc_in.residual_value,
                    "horizon_years": sc_in.horizon_years,
                    "savings_realization_pct": sc_in.savings_realization_pct,
                    "implementation_delay_months": sc_in.implementation_delay_months,
                    "revenue_growth_rate": sc_in.revenue_growth_rate,
                    "notes": sc_in.notes,
                    "valuation_summary_json": valuation_to_summary(val_schema).model_dump(
                        mode="json"
                    ),
                }
            )
        created = analysis_repo.replace_scenarios(
            project_id=project.id,
            scenarios_payload=payload,
            config_hash=current_hash,
        )
        db.commit()
        return (
            domain_scenario_analysis_to_schema(
                analysis_res, scenario_ids=[sc.id for sc in created]
            ),
            analysis_res,
        )

    domain_inputs = [scenario_orm_to_domain_input(sc) for sc in existing]
    analysis_res = run_domain_call(
        lambda: analyze_scenarios(
            domain_assumptions,
            domain_inputs,
            project_id=project.id,
            strict_probabilities=False,
        )
    )
    if any(sc.config_hash != current_hash or sc.valuation_summary_json is None for sc in existing):
        summaries = [
            valuation_to_summary(domain_valuation_to_schema(item.valuation)).model_dump(mode="json")
            for item in analysis_res.scenarios
        ]
        analysis_repo.update_scenario_valuations(existing, summaries, current_hash)
        db.commit()

    return (
        domain_scenario_analysis_to_schema(analysis_res, scenario_ids=[sc.id for sc in existing]),
        analysis_res,
    )


def get_project_scenarios(db: Session, project_id: str) -> ScenarioAnalysisResponse:
    """Return evaluated scenarios for a project (auto-recomputing if assumptions changed)."""
    project = get_project_or_404(db, project_id)
    schema_res, _ = _evaluate_and_sync_scenarios(db, project)
    return schema_res


def save_project_scenarios(
    db: Session,
    project_id: str,
    payload: ScenarioPutRequest,
) -> ScenarioAnalysisResponse:
    """Replace project scenarios, evaluate each against current assumptions, and persist."""
    project = get_project_or_404(db, project_id)
    assert project.assumptions is not None

    assumptions_schema = orm_assumptions_to_schema(project.assumptions)
    current_hash = compute_assumptions_hash(assumptions_schema)
    domain_assumptions = schema_assumptions_to_domain(assumptions_schema)
    domain_inputs = [scenario_schema_to_domain_input(s) for s in payload.scenarios]

    analysis_res = run_domain_call(
        lambda: analyze_scenarios(
            domain_assumptions,
            domain_inputs,
            project_id=project.id,
            strict_probabilities=True,
        )
    )

    scenarios_payload = []
    for idx, sc_in in enumerate(payload.scenarios):
        val_schema = domain_valuation_to_schema(analysis_res.scenarios[idx].valuation)
        scenarios_payload.append(
            {
                **sc_in.model_dump(mode="json"),
                "valuation_summary_json": valuation_to_summary(val_schema).model_dump(mode="json"),
            }
        )

    saved = AnalysisRepository(db).replace_scenarios(
        project_id=project.id,
        scenarios_payload=scenarios_payload,
        config_hash=current_hash,
    )
    AuditRepository(db).log_event(
        action="SCENARIOS_UPDATED",
        entity_type="scenario",
        entity_id=project.id,
        project_id=project.id,
        details={"count": len(saved), "expected_npv": analysis_res.expected_npv},
    )
    db.commit()
    return domain_scenario_analysis_to_schema(analysis_res, scenario_ids=[sc.id for sc in saved])


def run_project_tornado(
    db: Session,
    project_id: str,
    payload: TornadoRequest | None = None,
) -> TornadoResponse:
    """Run 1-way Tornado sensitivity analysis on project assumptions."""
    project = get_project_or_404(db, project_id)
    assert project.assumptions is not None

    req = payload or TornadoRequest()
    assumptions_schema = orm_assumptions_to_schema(project.assumptions)
    domain_assumptions = schema_assumptions_to_domain(assumptions_schema)
    base_val = ensure_fresh_valuation(db, project)

    items = run_domain_call(
        lambda: tornado_sensitivity(
            domain_assumptions,
            variation_pct=req.variation_pct,
            variables=req.variables,
        )
    )
    return TornadoResponse(
        project_id=project.id,
        base_npv=base_val.npv,
        variation_pct=req.variation_pct,
        items=[domain_tornado_item_to_schema(item) for item in items],
    )


def run_project_two_way(
    db: Session,
    project_id: str,
    payload: TwoWaySensitivityRequest,
) -> TwoWaySensitivityResponse:
    """Run 2-way sensitivity matrix across x_variable and y_variable."""
    project = get_project_or_404(db, project_id)
    assert project.assumptions is not None

    domain_assumptions = schema_assumptions_to_domain(
        orm_assumptions_to_schema(project.assumptions)
    )
    res = run_domain_call(
        lambda: two_way_sensitivity(
            domain_assumptions,
            x_variable=payload.x_variable,
            y_variable=payload.y_variable,
            x_values=payload.x_values,
            y_values=payload.y_values,
        )
    )
    return domain_two_way_to_schema(res)


def run_project_breakeven(db: Session, project_id: str) -> BreakEvenResponse:
    """Compute exact root-solved NPV = 0 break-even values for all 5 core drivers."""
    project = get_project_or_404(db, project_id)
    assert project.assumptions is not None

    domain_assumptions = schema_assumptions_to_domain(
        orm_assumptions_to_schema(project.assumptions)
    )
    items = run_domain_call(lambda: calculate_breakeven(domain_assumptions))
    return BreakEvenResponse(
        project_id=project.id,
        items=[domain_breakeven_item_to_schema(item) for item in items],
    )


def run_project_monte_carlo(
    db: Session,
    project_id: str,
    payload: MonteCarloRequest,
) -> MonteCarloResponse:
    """Execute seeded Monte Carlo risk simulation and persist summary tagged with config_hash."""
    project = get_project_or_404(db, project_id)
    assert project.assumptions is not None

    assumptions_schema = orm_assumptions_to_schema(project.assumptions)
    current_hash = compute_assumptions_hash(assumptions_schema)
    domain_assumptions = schema_assumptions_to_domain(assumptions_schema)
    domain_req = schema_mc_to_domain(payload)

    res = run_domain_call(
        lambda: run_monte_carlo(domain_assumptions, domain_req, project_id=project.id)
    )
    mc_schema = domain_mc_to_schema(res)

    AnalysisRepository(db).save_simulation_run(
        project_id=project.id,
        config_hash=current_hash,
        request_dict=payload.model_dump(mode="json"),
        result_dict=mc_schema.model_dump(mode="json"),
    )
    AuditRepository(db).log_event(
        action="MONTE_CARLO_RUN",
        entity_type="simulation_run",
        entity_id=project.id,
        project_id=project.id,
        details={
            "iterations": mc_schema.iterations,
            "seed": mc_schema.seed,
            "correlation_mode": mc_schema.correlation_mode,
            "prob_npv_positive": mc_schema.prob_npv_positive,
        },
    )
    db.commit()
    return mc_schema


def get_latest_project_monte_carlo(db: Session, project_id: str) -> MonteCarloResponse:
    """Return latest non-stale Monte Carlo run matching the project's current config_hash."""
    project = get_project_or_404(db, project_id)
    assert project.assumptions is not None

    current_hash = compute_assumptions_hash(orm_assumptions_to_schema(project.assumptions))
    run = AnalysisRepository(db).get_latest_simulation_run(project.id, config_hash=current_hash)
    if run is None:
        raise NotFoundError(
            "No Monte Carlo simulation run exists for the current project assumptions."
        )
    return MonteCarloResponse.model_validate(run.result_json)


def get_irr_lab_cases() -> list[IrrLabCaseResult]:
    """Return all 7 canonical IRR Limitations Laboratory cases."""
    cases = get_canonical_irr_lab_cases()
    return [domain_irr_lab_to_schema(case) for case in cases]


def evaluate_irr_lab_custom(payload: IrrLabCustomRequest) -> IrrLabCaseResult:
    """Evaluate custom single or dual cash flow streams in the IRR Laboratory."""
    case = run_domain_call(
        lambda: evaluate_custom_irr_lab(
            payload.cash_flows,
            discount_rate=payload.discount_rate,
            label=payload.label,
            compare_cash_flows=payload.comparison_cash_flows,
            compare_label=payload.comparison_label or "Option B (Comparison Stream)",
        )
    )
    result = domain_irr_lab_to_schema(case)

    # Apply optional custom MIRR finance/reinvestment rates for single-stream tests
    if payload.comparison_cash_flows is None and (
        payload.finance_rate is not None or payload.reinvestment_rate is not None
    ):
        custom_val = run_domain_call(
            lambda: evaluate_cash_flows(
                payload.cash_flows,
                payload.discount_rate,
                finance_rate=payload.finance_rate,
                reinvestment_rate=payload.reinvestment_rate,
            )
        )
        result.options[0].valuation = domain_valuation_to_schema(custom_val)
    return result


def evaluate_project_decision(
    db: Session,
    project_id: str,
    preferences: DecisionPreferences | None = None,
) -> DecisionRecommendation:
    """Evaluate deterministic explainable decision recommendation using non-stale inputs."""
    project = get_project_or_404(db, project_id)
    assert project.assumptions is not None

    assumptions_schema = orm_assumptions_to_schema(project.assumptions)
    current_hash = compute_assumptions_hash(assumptions_schema)
    domain_assumptions = schema_assumptions_to_domain(assumptions_schema)

    # Fresh valuation (ensure snapshot matches current config_hash)
    val_schema = ensure_fresh_valuation(db, project)
    domain_val = run_domain_call(lambda: evaluate_project(domain_assumptions))

    # Fresh scenarios & break-even
    _, domain_scenarios = _evaluate_and_sync_scenarios(db, project)
    domain_breakeven = run_domain_call(lambda: calculate_breakeven(domain_assumptions))

    # Only attach Monte Carlo run if it matches current config_hash (stale prevention)
    analysis_repo = AnalysisRepository(db)
    sim_run = analysis_repo.get_latest_simulation_run(project.id, config_hash=current_hash)
    domain_mc = None
    if sim_run is not None:
        mc_schema = MonteCarloResponse.model_validate(sim_run.result_json)
        domain_mc = schema_mc_to_domain_result(mc_schema)

    domain_prefs = schema_decision_prefs_to_domain(preferences)
    domain_rec = run_domain_call(
        lambda: evaluate_decision(
            domain_assumptions,
            domain_val,
            project_id=project.id,
            preferences=domain_prefs,
            scenarios=domain_scenarios,
            monte_carlo=domain_mc,
            breakeven=domain_breakeven,
            is_hypothetical=project.is_hypothetical,
        )
    )
    rec_schema = domain_decision_to_schema(domain_rec)

    prefs_dict = (preferences or DecisionPreferences()).model_dump(mode="json")
    analysis_repo.save_decision_snapshot(
        project_id=project.id,
        config_hash=current_hash,
        simulation_run_id=sim_run.id if sim_run is not None else None,
        preferences_dict=prefs_dict,
        result_dict=rec_schema.model_dump(mode="json"),
    )
    AuditRepository(db).log_event(
        action="DECISION_EVALUATED",
        entity_type="decision_snapshot",
        entity_id=project.id,
        project_id=project.id,
        details={
            "verdict": rec_schema.verdict,
            "confidence_score": rec_schema.confidence_score,
            "used_valuation_npv": val_schema.npv,
            "used_simulation": sim_run.id if sim_run is not None else None,
        },
    )
    db.commit()
    return rec_schema


def build_project_report_bundle(db: Session, project_id: str) -> ProjectReportBundle:
    """Assemble full non-stale ProjectReportBundle for JSON/CSV/Excel/PDF exports."""
    project = get_project_or_404(db, project_id)
    val = ensure_fresh_valuation(db, project)
    detail = orm_project_to_detail(project, valuation=val)
    wacc = get_project_wacc(db, project_id)
    scenarios = get_project_scenarios(db, project_id)
    tornado = run_project_tornado(db, project_id, TornadoRequest(variation_pct=0.20))
    breakeven = run_project_breakeven(db, project_id)

    current_hash = compute_assumptions_hash(detail.assumptions)
    sim_run = AnalysisRepository(db).get_latest_simulation_run(project.id, config_hash=current_hash)
    monte_carlo = MonteCarloResponse.model_validate(sim_run.result_json) if sim_run else None
    decision = evaluate_project_decision(db, project_id)

    return ProjectReportBundle(
        project=detail,
        valuation=val,
        wacc=wacc,
        scenarios=scenarios,
        tornado=tornado,
        breakeven=breakeven,
        monte_carlo=monte_carlo,
        decision=decision,
    )
