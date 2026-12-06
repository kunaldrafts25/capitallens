"""Structured JSON dossier exporter with finite-float safety."""

from __future__ import annotations

import json
from typing import Any

from app.reporting.bundle import ProjectReportBundle
from app.schemas.common import ensure_finite_structure


def build_project_json_dossier(bundle: ProjectReportBundle) -> dict[str, Any]:
    """Assemble a complete, finite-safe JSON dossier for a capital budgeting project."""
    project = bundle.project
    payload: dict[str, Any] = {
        "schema_version": "1.1.0",
        "app_name": "CapitalLens",
        "app_version": bundle.app_version,
        "exported_at_utc": bundle.exported_at.isoformat(),
        "academic_context": {
            "institution": "Manipal Academy of Higher Education (MAHE)",
            "program": "MBA Finance, Semester 4",
            "course": "MBO649 — Capstone Project, Track 2B",
            "student": "Sweta Kumari",
            "report_title": (
                "Financial Feasibility and Investment Evaluation of Pricing Operations "
                "Automation Using NPV and IRR"
            ),
        },
        "case_study_notice": (
            "Hypothetical case study data for academic financial modeling only."
            if project.is_hypothetical
            else "User-defined project assumptions."
        ),
        "project": project.model_dump(mode="json", exclude={"valuation"}),
        "valuation": bundle.valuation.model_dump(mode="json"),
        "wacc": bundle.wacc.model_dump(mode="json") if bundle.wacc else None,
        "scenarios": bundle.scenarios.model_dump(mode="json") if bundle.scenarios else None,
        "sensitivity_tornado": bundle.tornado.model_dump(mode="json") if bundle.tornado else None,
        "breakeven": bundle.breakeven.model_dump(mode="json") if bundle.breakeven else None,
        "monte_carlo": bundle.monte_carlo.model_dump(mode="json") if bundle.monte_carlo else None,
        "decision": bundle.decision.model_dump(mode="json") if bundle.decision else None,
    }
    return ensure_finite_structure(payload)


def export_project_json_bytes(bundle: ProjectReportBundle) -> bytes:
    """Serialize the project dossier to UTF-8 JSON bytes rejecting NaN/Inf."""
    dossier = build_project_json_dossier(bundle)
    return json.dumps(dossier, indent=2, allow_nan=False).encode("utf-8")
