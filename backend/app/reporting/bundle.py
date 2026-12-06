"""Shared report bundle container passed across CapitalLens exporters."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime

from app import __version__
from app.schemas.analysis import (
    BreakEvenResponse,
    DecisionRecommendation,
    MonteCarloResponse,
    ScenarioAnalysisResponse,
    TornadoResponse,
    WaccResult,
)
from app.schemas.project import ProjectDetailResponse
from app.schemas.valuation import ValuationResult


@dataclass(slots=True)
class ProjectReportBundle:
    """Normalized bundle of project state and analysis outputs for export generation."""

    project: ProjectDetailResponse
    valuation: ValuationResult
    wacc: WaccResult | None = None
    scenarios: ScenarioAnalysisResponse | None = None
    tornado: TornadoResponse | None = None
    breakeven: BreakEvenResponse | None = None
    monte_carlo: MonteCarloResponse | None = None
    decision: DecisionRecommendation | None = None
    exported_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    app_version: str = __version__
