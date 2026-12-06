"""Service for reading verified research artifacts from research/results/."""

from __future__ import annotations

import csv
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.core.config import get_settings
from app.schemas import ResearchSummaryResponse, ensure_finite_structure


def _read_json_if_exists(path: Path) -> Any | None:
    if not path.is_file():
        return None
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        return ensure_finite_structure(raw)
    except (OSError, json.JSONDecodeError):
        return None


def _read_csv_if_exists(path: Path) -> list[dict[str, Any]] | None:
    if not path.is_file():
        return None
    try:
        with path.open("r", encoding="utf-8-sig", newline="") as handle:
            rows = list(csv.DictReader(handle))
        converted: list[dict[str, Any]] = []
        for row in rows:
            parsed: dict[str, Any] = {}
            for key, val in row.items():
                if val is None or val == "":
                    parsed[key] = None
                else:
                    try:
                        parsed[key] = float(val)
                    except ValueError:
                        parsed[key] = val
            converted.append(parsed)
        return ensure_finite_structure(converted)
    except OSError:
        return None


def get_research_summary(research_dir: Path | None = None) -> ResearchSummaryResponse:
    """Read research results, verification report, and figure manifest safely."""
    base_dir = research_dir or get_settings().resolved_research_dir
    results_dir = base_dir / "results"
    verification_dir = base_dir / "verification"
    figures_dir = base_dir / "figures"

    base_case = _read_json_if_exists(results_dir / "base_case_results.json")
    detailed_case = _read_json_if_exists(results_dir / "detailed_case_results.json")
    if isinstance(detailed_case, dict) and isinstance(detailed_case.get("valuation"), dict):
        # Surface top-level valuation KPIs alongside nested valuation for UI summary tables
        for kpi_key in (
            "discount_rate",
            "npv",
            "irr",
            "irr_status",
            "mirr",
            "profitability_index",
            "simple_payback_years",
            "discounted_payback_years",
            "total_roi",
            "annualized_roi",
        ):
            if kpi_key not in detailed_case and kpi_key in detailed_case["valuation"]:
                detailed_case[kpi_key] = detailed_case["valuation"][kpi_key]
    scenario_rows = _read_csv_if_exists(results_dir / "scenario_results.csv")
    breakeven = _read_json_if_exists(results_dir / "breakeven_results.json")
    monte_carlo = _read_json_if_exists(results_dir / "monte_carlo_summary.json")
    irr_lab = _read_json_if_exists(results_dir / "irr_limitation_results.json")
    recommendation = _read_json_if_exists(results_dir / "final_recommendation.json")
    reconciliation = _read_json_if_exists(verification_dir / "reconciliation_report.json")

    figures: list[str] = []
    if figures_dir.is_dir():
        figures = sorted(
            f.name
            for f in figures_dir.iterdir()
            if f.is_file() and f.suffix.lower() in {".png", ".svg"}
        )

    available = any(
        x is not None
        for x in (
            base_case,
            detailed_case,
            scenario_rows,
            breakeven,
            monte_carlo,
            irr_lab,
            recommendation,
            reconciliation,
        )
    )

    generated_at: str | None = None
    candidate_file = results_dir / "base_case_results.json"
    if candidate_file.is_file():
        mtime = datetime.fromtimestamp(candidate_file.stat().st_mtime, tz=UTC)
        generated_at = mtime.isoformat()

    return ResearchSummaryResponse(
        available=available,
        generated_at=generated_at,
        academic_context={
            "institution": "Manipal Academy of Higher Education (MAHE)",
            "program": "MBA Finance, Semester 4",
            "course": "MBO649 — Capstone Project, Track 2B",
            "student": "Sweta Kumari",
            "report_title": (
                "Financial Feasibility and Investment Evaluation of Pricing Operations "
                "Automation Using NPV and IRR"
            ),
            "submission_format": "Annexure 6",
            "case_study_notice": (
                "Hypothetical financial services organization — illustrative academic analysis."
            ),
        },
        base_case_results=base_case,
        detailed_case_results=detailed_case,
        scenario_results=scenario_rows,
        breakeven_results=breakeven,
        monte_carlo_summary=monte_carlo,
        irr_limitation_results=irr_lab,
        final_recommendation=recommendation,
        reconciliation_report=reconciliation,
        figures=figures,
    )
