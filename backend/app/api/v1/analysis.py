"""Analysis endpoints: Valuation, WACC, Scenarios, Sensitivity, Monte Carlo, IRR Lab, Decision."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Body

from app.api.v1.deps import DbSession
from app.schemas import (
    BreakEvenResponse,
    DecisionPreferences,
    DecisionRecommendation,
    IrrLabCaseResult,
    IrrLabCustomRequest,
    MonteCarloRequest,
    MonteCarloResponse,
    ProjectAssumptions,
    ResearchSummaryResponse,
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
from app.services import analysis_service, get_research_summary

router = APIRouter(tags=["analysis"])


@router.post("/valuation/evaluate", response_model=ValuationResult)
def evaluate_stateless_valuation(payload: ProjectAssumptions) -> ValuationResult:
    """Stateless preview valuation directly from ProjectAssumptions."""
    return analysis_service.evaluate_stateless_valuation(payload)


@router.post("/projects/{project_id}/evaluate", response_model=ValuationResult)
def evaluate_project_valuation(
    project_id: str,
    db: DbSession,
) -> ValuationResult:
    """Recompute and persist fresh valuation snapshot for a saved project."""
    return analysis_service.recompute_project_valuation(db, project_id)


@router.post("/wacc/calculate", response_model=WaccResult)
def calculate_stateless_wacc(payload: WaccInput) -> WaccResult:
    """Stateless CAPM & WACC calculator."""
    return analysis_service.calculate_stateless_wacc(payload)


@router.get("/projects/{project_id}/wacc", response_model=WaccResult)
def get_project_wacc(
    project_id: str,
    db: DbSession,
) -> WaccResult:
    """Retrieve persisted or default CAPM & WACC calculation for a project."""
    return analysis_service.get_project_wacc(db, project_id)


@router.put("/projects/{project_id}/wacc", response_model=WaccResult)
def save_project_wacc(
    project_id: str,
    payload: WaccSaveRequest,
    db: DbSession,
) -> WaccResult:
    """Save project WACC config and optionally apply recommended hurdle rate."""
    return analysis_service.save_project_wacc(db, project_id, payload)


@router.get("/projects/{project_id}/scenarios", response_model=ScenarioAnalysisResponse)
def get_project_scenarios(
    project_id: str,
    db: DbSession,
) -> ScenarioAnalysisResponse:
    """Fetch and evaluate project scenarios against current assumptions."""
    return analysis_service.get_project_scenarios(db, project_id)


@router.put("/projects/{project_id}/scenarios", response_model=ScenarioAnalysisResponse)
def save_project_scenarios(
    project_id: str,
    payload: ScenarioPutRequest,
    db: DbSession,
) -> ScenarioAnalysisResponse:
    """Replace project scenarios, evaluate, and persist summaries."""
    return analysis_service.save_project_scenarios(db, project_id, payload)


@router.post("/projects/{project_id}/sensitivity/tornado", response_model=TornadoResponse)
def run_tornado_sensitivity(
    project_id: str,
    db: DbSession,
    payload: Annotated[TornadoRequest | None, Body()] = None,
) -> TornadoResponse:
    """Run 1-variable tornado sensitivity ranked by absolute NPV swing."""
    return analysis_service.run_project_tornado(db, project_id, payload)


@router.post("/projects/{project_id}/sensitivity/two-way", response_model=TwoWaySensitivityResponse)
def run_two_way_sensitivity(
    project_id: str,
    payload: TwoWaySensitivityRequest,
    db: DbSession,
) -> TwoWaySensitivityResponse:
    """Run 2-variable NPV and IRR sensitivity matrix."""
    return analysis_service.run_project_two_way(db, project_id, payload)


@router.post("/projects/{project_id}/breakeven", response_model=BreakEvenResponse)
def run_breakeven_analysis(
    project_id: str,
    db: DbSession,
) -> BreakEvenResponse:
    """Solve exact NPV = 0 break-even values across all 5 core value drivers."""
    return analysis_service.run_project_breakeven(db, project_id)


@router.post("/projects/{project_id}/monte-carlo", response_model=MonteCarloResponse)
def run_monte_carlo_simulation(
    project_id: str,
    payload: MonteCarloRequest,
    db: DbSession,
) -> MonteCarloResponse:
    """Run seeded Monte Carlo risk simulation and persist summary."""
    return analysis_service.run_project_monte_carlo(db, project_id, payload)


@router.get("/projects/{project_id}/monte-carlo/latest", response_model=MonteCarloResponse)
def get_latest_monte_carlo_simulation(
    project_id: str,
    db: DbSession,
) -> MonteCarloResponse:
    """Retrieve the latest non-stale Monte Carlo run for a project."""
    return analysis_service.get_latest_project_monte_carlo(db, project_id)


@router.get("/irr-lab/cases", response_model=list[IrrLabCaseResult])
def get_irr_lab_cases() -> list[IrrLabCaseResult]:
    """Return all 7 canonical IRR Limitations Laboratory cases."""
    return analysis_service.get_irr_lab_cases()


@router.post("/irr-lab/evaluate", response_model=IrrLabCaseResult)
def evaluate_irr_lab_custom(payload: IrrLabCustomRequest) -> IrrLabCaseResult:
    """Evaluate custom single or dual cash flow streams in the IRR Laboratory."""
    return analysis_service.evaluate_irr_lab_custom(payload)


@router.get("/projects/{project_id}/decision", response_model=DecisionRecommendation)
def get_project_decision(
    project_id: str,
    db: DbSession,
) -> DecisionRecommendation:
    """Evaluate explainable investment decision with default governance thresholds."""
    return analysis_service.evaluate_project_decision(db, project_id)


@router.post("/projects/{project_id}/decision", response_model=DecisionRecommendation)
def evaluate_project_decision_custom(
    project_id: str,
    db: DbSession,
    payload: Annotated[DecisionPreferences | None, Body()] = None,
) -> DecisionRecommendation:
    """Evaluate explainable investment decision with custom risk-tolerance preferences."""
    return analysis_service.evaluate_project_decision(db, project_id, preferences=payload)


@router.get("/research/summary", response_model=ResearchSummaryResponse)
def read_research_summary() -> ResearchSummaryResponse:
    """Read verified research benchmark results and figure inventory."""
    return get_research_summary()
