"""Single-Command Reproducible Research Pipeline for CapitalLens.

Runs end-to-end using verified ``app.finance`` and ``app.simulation`` engines,
performs independent mathematical verification & cross-reconciliation, writes
all research CSV/JSON outputs, builds publication-quality PNG & SVG figures,
audits the formula-driven Excel workbook, and builds & executes the Jupyter
Research Analysis Notebook.

Usage:
    e:\\sw\\backend\\.venv\\Scripts\\python.exe scripts\\run_research_pipeline.py
"""

from __future__ import annotations

import csv
import json
import math
import sys
from dataclasses import asdict, is_dataclass
from datetime import UTC, datetime
from enum import Enum
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT_DIR / "backend"
RESEARCH_DIR = ROOT_DIR / "research"
DATASETS_DIR = RESEARCH_DIR / "datasets"
ASSUMPTIONS_PATH = RESEARCH_DIR / "assumptions" / "case_study_assumptions.json"
RESULTS_DIR = RESEARCH_DIR / "results"
FIGURES_DIR = RESEARCH_DIR / "figures"
VERIFICATION_DIR = RESEARCH_DIR / "verification"
NOTEBOOK_PATH = RESEARCH_DIR / "notebooks" / "CapitalLens_Research_Analysis.ipynb"
EXCEL_PATH = ROOT_DIR / "artifacts" / "excel" / "CapitalLens_Financial_Model.xlsx"

for p in (str(BACKEND_DIR), str(VERIFICATION_DIR), str(ROOT_DIR / "scripts")):
    if p not in sys.path:
        sys.path.insert(0, p)

import audit_excel_model  # noqa: E402
import build_excel_model  # noqa: E402
import figure_generator  # noqa: E402
import independent_verification as iv  # noqa: E402
import notebook_runner  # noqa: E402
from app.finance import (  # noqa: E402
    CashFlowMode,
    DecisionPreferences,
    ProjectAssumptions,
    ScenarioItemInput,
    WaccInput,
    analyze_scenarios,
    calculate_breakeven,
    calculate_wacc,
    evaluate_decision,
    evaluate_project,
    get_canonical_irr_lab_cases,
    tornado_sensitivity,
    two_way_sensitivity,
)
from app.simulation import (  # noqa: E402
    DistributionParams,
    DistributionSpec,
    MonteCarloRequest,
    run_monte_carlo,
)


def _to_jsonable(obj: Any) -> Any:
    """Recursively convert dataclasses, Enums, and Paths to finite JSON-safe objects."""
    if isinstance(obj, Enum):
        return obj.value
    if is_dataclass(obj) and not isinstance(obj, type):
        return {k: _to_jsonable(v) for k, v in asdict(obj).items()}
    if isinstance(obj, dict):
        return {str(k): _to_jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_to_jsonable(x) for x in obj]
    if isinstance(obj, float):
        if not math.isfinite(obj):
            return None
        return obj
    if isinstance(obj, Path):
        return str(obj)
    return obj


def _write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(_to_jsonable(payload), indent=2), encoding="utf-8")


def _assumptions_from_dict(mode: str, raw: dict[str, Any]) -> ProjectAssumptions:
    return ProjectAssumptions(
        mode=CashFlowMode(mode),
        currency="INR",
        horizon_years=int(raw["horizon_years"]),
        initial_outlay=float(raw["initial_outlay"]),
        one_time_implementation_cost_y0=float(raw.get("one_time_implementation_cost_y0", 0.0)),
        software_license_cost=float(raw.get("software_license_cost", 0.0)),
        infrastructure_cost=float(raw.get("infrastructure_cost", 0.0)),
        implementation_cost=float(raw.get("implementation_cost", 0.0)),
        training_cost=float(raw.get("training_cost", 0.0)),
        discount_rate=float(raw["discount_rate"]),
        reinvestment_rate=raw.get("reinvestment_rate"),
        finance_rate=raw.get("finance_rate"),
        annual_gross_savings=float(raw["annual_gross_savings"]),
        annual_operating_cost=float(raw["annual_operating_cost"]),
        residual_value=float(raw.get("residual_value", 0.0)),
        additional_annual_revenue=float(raw.get("additional_annual_revenue", 0.0)),
        savings_realization_pct=float(raw.get("savings_realization_pct", 1.0)),
        implementation_delay_months=int(raw.get("implementation_delay_months", 0)),
        replacement_capex_year=raw.get("replacement_capex_year"),
        replacement_capex_amount=float(raw.get("replacement_capex_amount", 0.0)),
        initial_working_capital=float(raw.get("initial_working_capital", 0.0)),
        allow_negative_tax_shield=bool(raw.get("allow_negative_tax_shield", False)),
        price_basis=str(raw.get("price_basis", "nominal")),
        inflation_rate=float(raw.get("inflation_rate", 0.0)),
        revenue_growth_rate=float(raw.get("revenue_growth_rate", 0.0)),
        cost_inflation_rate=float(raw.get("cost_inflation_rate", 0.0)),
        tax_rate=float(raw.get("tax_rate", 0.25)),
        depreciation_method=str(raw.get("depreciation_method", "straight_line")),
        depreciable_base=raw.get("depreciable_base"),
        useful_life_years=raw.get("useful_life_years"),
        wdv_rate=float(raw.get("wdv_rate", 0.25)),
        working_capital_pct_of_savings=float(raw.get("working_capital_pct_of_savings", 0.0)),
        recover_working_capital_at_end=bool(raw.get("recover_working_capital_at_end", True)),
    )


def run_pipeline() -> dict[str, Any]:
    """Execute the full CapitalLens reproducible research pipeline end-to-end."""
    assumptions_doc = json.loads(ASSUMPTIONS_PATH.read_text(encoding="utf-8"))
    integrity = assumptions_doc["case_study_integrity"]
    academic = assumptions_doc["academic_context"]

    # 1. Independent mathematical verification & cross-reconciliation against app.finance/simulation
    rec_report = iv.reconcile_with_backend()
    _write_json(VERIFICATION_DIR / "reconciliation_report.json", rec_report)
    if rec_report.get("status") != "PASS":
        raise RuntimeError(
            f"Independent reconciliation failed: status={rec_report.get('status')}. "
            f"Check {VERIFICATION_DIR / 'reconciliation_report.json'}"
        )

    # 2. Evaluate Mode A Benchmark & Mode B Detailed FCF via app.finance
    base_assumptions = _assumptions_from_dict(
        "mode_a_direct", assumptions_doc["benchmark_mode_a_direct"]["assumptions"]
    )
    detailed_assumptions = _assumptions_from_dict(
        "mode_b_detailed_fcf", assumptions_doc["detailed_mode_b_fcf"]["assumptions"]
    )
    base_val = evaluate_project(base_assumptions)
    detailed_val = evaluate_project(detailed_assumptions)

    w_raw = assumptions_doc["wacc_reference"]
    wacc_res = calculate_wacc(
        WaccInput(
            risk_free_rate=float(w_raw["risk_free_rate"]),
            beta=float(w_raw["beta"]),
            equity_risk_premium=float(w_raw["equity_risk_premium"]),
            size_or_specific_premium=float(w_raw["size_or_specific_premium"]),
            pre_tax_cost_of_debt=float(w_raw["pre_tax_cost_of_debt"]),
            tax_rate=float(w_raw["tax_rate"]),
            equity_weight=float(w_raw["equity_weight"]),
            debt_weight=float(w_raw["debt_weight"]),
            project_risk_adjustment=float(w_raw["project_risk_adjustment"]),
        )
    )

    # Export combined annual_cash_flows.csv (Mode A & Mode B)
    cf_csv_path = DATASETS_DIR / "annual_cash_flows.csv"
    cf_fields = [
        "case_id",
        "is_hypothetical",
        "mode",
        "period",
        "label",
        "gross_benefit",
        "operating_cost",
        "ebitda",
        "depreciation",
        "ebit",
        "tax",
        "nopat",
        "capex_outflow",
        "delta_working_capital",
        "terminal_value",
        "net_cash_flow",
        "discount_factor",
        "present_value",
        "cumulative_cash_flow",
        "cumulative_present_value",
    ]
    with cf_csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=cf_fields)
        writer.writeheader()
        for case_id, mode_str, rows in (
            ("base_mode_a_benchmark", "mode_a_direct", base_val.cash_flows),
            ("detailed_mode_b_enterprise", "mode_b_detailed_fcf", detailed_val.cash_flows),
        ):
            for row in rows:
                r_dict = _to_jsonable(row)
                r_dict["case_id"] = case_id
                r_dict["is_hypothetical"] = True
                r_dict["mode"] = mode_str
                writer.writerow(r_dict)

    base_payload = {
        "case_id": "base_mode_a_benchmark",
        "is_hypothetical": True,
        "organization_label": integrity["organization_label"],
        "disclaimer": integrity["disclaimer"],
        "academic_context": academic,
        **_to_jsonable(base_val),
    }
    _write_json(RESULTS_DIR / "base_case_results.json", base_payload)

    detailed_payload = {
        "case_id": "detailed_mode_b_enterprise",
        "is_hypothetical": True,
        "organization_label": integrity["organization_label"],
        "disclaimer": integrity["disclaimer"],
        "rationale": assumptions_doc["detailed_mode_b_fcf"]["rationale"],
        "wacc_reference": _to_jsonable(wacc_res),
        "valuation": _to_jsonable(detailed_val),
    }
    _write_json(RESULTS_DIR / "detailed_case_results.json", detailed_payload)

    # 3. Scenario Analysis (via app.finance.scenarios)
    scen_inputs: list[ScenarioItemInput] = []
    with (DATASETS_DIR / "scenario_assumptions.csv").open("r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            scen_inputs.append(
                ScenarioItemInput(
                    id=row["scenario_name"].lower(),
                    name=row["scenario_name"],
                    probability=float(row["probability"]),
                    annual_gross_savings=float(row["annual_gross_savings"]),
                    annual_operating_cost=float(row["annual_operating_cost"]),
                    initial_outlay=float(row["initial_outlay"]),
                    discount_rate=float(row["discount_rate"]),
                    residual_value=float(row["residual_value"]),
                    horizon_years=int(row["horizon_years"]),
                    notes=row["notes"],
                )
            )
    scen_res = analyze_scenarios(base_assumptions, scen_inputs, project_id="benchmark-mode-a")
    scen_csv_path = RESULTS_DIR / "scenario_results.csv"
    with scen_csv_path.open("w", newline="", encoding="utf-8") as f:
        s_fields = [
            "scenario_name",
            "is_hypothetical",
            "probability",
            "annual_gross_savings",
            "annual_operating_cost",
            "initial_outlay",
            "discount_rate",
            "npv",
            "irr",
            "irr_status",
            "mirr",
            "profitability_index",
            "simple_payback_years",
            "discounted_payback_years",
            "expected_npv",
            "npv_std_dev",
        ]
        writer = csv.DictWriter(f, fieldnames=s_fields)
        writer.writeheader()
        for item in scen_res.scenarios:
            writer.writerow(
                {
                    "scenario_name": item.name,
                    "is_hypothetical": True,
                    "probability": item.probability,
                    "annual_gross_savings": item.annual_gross_savings,
                    "annual_operating_cost": item.annual_operating_cost,
                    "initial_outlay": item.initial_outlay,
                    "discount_rate": item.valuation.discount_rate,
                    "npv": item.valuation.npv,
                    "irr": item.valuation.irr,
                    "irr_status": item.valuation.irr_status.value,
                    "mirr": item.valuation.mirr,
                    "profitability_index": item.valuation.profitability_index,
                    "simple_payback_years": item.valuation.simple_payback_years,
                    "discounted_payback_years": item.valuation.discounted_payback_years,
                    "expected_npv": scen_res.expected_npv,
                    "npv_std_dev": scen_res.npv_std_dev,
                }
            )

    # 4. Sensitivity (Tornado ±20%, Two-Way Matrix) & Break-Even (all 5 drivers)
    tornado_items = tornado_sensitivity(base_assumptions, variation_pct=0.20)
    with (RESULTS_DIR / "sensitivity_results.csv").open("w", newline="", encoding="utf-8") as f:
        t_fields = [
            "variable_key",
            "variable_label",
            "base_input",
            "low_input",
            "high_input",
            "low_npv",
            "high_npv",
            "base_npv",
            "swing_abs",
        ]
        writer = csv.DictWriter(f, fieldnames=t_fields)
        writer.writeheader()
        for t_item in tornado_items:
            writer.writerow(_to_jsonable(t_item))

    two_way_res = two_way_sensitivity(
        base_assumptions,
        x_variable="discount_rate",
        y_variable="annual_gross_savings",
        x_values=[round(0.08 + 0.01 * i, 4) for i in range(11)],
        y_values=[650000.0 + 50000.0 * i for i in range(11)],
    )

    be_mode_a = calculate_breakeven(base_assumptions)
    be_mode_b = calculate_breakeven(detailed_assumptions)
    _write_json(
        RESULTS_DIR / "breakeven_results.json",
        {
            "is_hypothetical": True,
            "mode_a_items": be_mode_a,
            "mode_b_items": be_mode_b,
            "items": be_mode_a,
            "two_way_grid": two_way_res,
        },
    )

    # 5. Monte Carlo Risk Simulation (seed=42, 10,000 runs)
    mc_design = assumptions_doc["monte_carlo_design"]
    mc_specs = [
        DistributionSpec(
            variable_key=d["variable_key"],
            distribution=d["distribution"],
            params=DistributionParams(**d["params"]),
        )
        for d in mc_design["distributions"]
    ]
    mc_req = MonteCarloRequest(
        iterations=int(mc_design["iterations"]),
        seed=int(mc_design["seed"]),
        bins=int(mc_design["bins"]),
        distributions=mc_specs,
    )
    mc_mode_a = run_monte_carlo(base_assumptions, mc_req, project_id="benchmark-mode-a")

    # Also run a Mode B Monte Carlo risk simulation (seed=42) for comparative risk context
    mc_mode_b_req = MonteCarloRequest(
        iterations=int(mc_design["iterations"]),
        seed=int(mc_design["seed"]),
        bins=int(mc_design["bins"]),
        distributions=[
            DistributionSpec(
                "annual_gross_savings",
                "triangular",
                DistributionParams(min=900000.0, mode=1200000.0, max=1450000.0),
            ),
            DistributionSpec(
                "annual_operating_cost",
                "triangular",
                DistributionParams(min=180000.0, mode=220000.0, max=300000.0),
            ),
            DistributionSpec(
                "initial_outlay",
                "triangular",
                DistributionParams(min=2600000.0, mode=2850000.0, max=3350000.0),
            ),
            DistributionSpec("discount_rate", "normal", DistributionParams(mean=0.12, std=0.015)),
            DistributionSpec(
                "implementation_delay_months", "uniform", DistributionParams(min=1.0, max=6.0)
            ),
        ],
    )
    mc_mode_b = run_monte_carlo(detailed_assumptions, mc_mode_b_req, project_id="detailed-mode-b")

    _write_json(
        RESULTS_DIR / "monte_carlo_summary.json",
        {
            "is_hypothetical": True,
            **_to_jsonable(mc_mode_a),
            "mode_b_simulation": _to_jsonable(mc_mode_b),
        },
    )

    # 6. IRR Limitations Laboratory (All 7 Canonical Cases)
    irr_cases = get_canonical_irr_lab_cases()
    _write_json(
        RESULTS_DIR / "irr_limitation_results.json",
        {
            "case_count": len(irr_cases),
            "cases": irr_cases,
        },
    )

    # 7. Explainable Decision Engine Recommendation (Mode A & Mode B)
    prefs = DecisionPreferences(
        max_payback_years=4.0,
        max_negative_npv_prob=0.35,
        npv_breakeven_tolerance=10000.0,
        min_pi=1.0,
    )
    dec_mode_a = evaluate_decision(
        base_assumptions,
        base_val,
        project_id="benchmark-mode-a",
        preferences=prefs,
        scenarios=scen_res,
        monte_carlo=mc_mode_a,
        breakeven=be_mode_a,
        is_hypothetical=True,
    )
    dec_mode_b = evaluate_decision(
        detailed_assumptions,
        detailed_val,
        project_id="detailed-mode-b",
        preferences=prefs,
        monte_carlo=mc_mode_b,
        breakeven=be_mode_b,
        is_hypothetical=True,
    )
    _write_json(
        RESULTS_DIR / "final_recommendation.json",
        {
            "generated_at_utc": datetime.now(UTC).isoformat(),
            "is_hypothetical": True,
            "academic_context": academic,
            "organization_label": integrity["organization_label"],
            "mode_a_benchmark": dec_mode_a,
            "mode_b_detailed": dec_mode_b,
        },
    )

    # 8. Generate Publication-Quality PNG & SVG Figures
    generated_figs: list[str] = []
    generated_figs.extend(
        figure_generator.generate_cash_flow_figure(
            _to_jsonable(base_val.cash_flows),
            _to_jsonable(detailed_val.cash_flows),
            _to_jsonable(base_val),
            FIGURES_DIR,
        )
    )
    generated_figs.extend(
        figure_generator.generate_scenario_figure(_to_jsonable(scen_res), FIGURES_DIR)
    )
    generated_figs.extend(
        figure_generator.generate_sensitivity_figure(
            _to_jsonable(tornado_items),
            _to_jsonable(two_way_res),
            FIGURES_DIR,
        )
    )
    generated_figs.extend(
        figure_generator.generate_monte_carlo_figure(_to_jsonable(mc_mode_a), FIGURES_DIR)
    )
    generated_figs.extend(
        figure_generator.generate_irr_limitations_figure(_to_jsonable(irr_cases), FIGURES_DIR)
    )

    # 9. Rebuild & Audit Standalone Reference Excel Model
    build_excel_model.build_workbook(EXCEL_PATH)
    excel_audit = audit_excel_model.audit_workbook(EXCEL_PATH)
    _write_json(VERIFICATION_DIR / "excel_audit_report.json", excel_audit)
    if excel_audit.get("status") != "PASS":
        raise RuntimeError(f"Excel formula audit failed: {excel_audit}")

    # 10. Build & Execute Jupyter Research Analysis Notebook
    executed_nb = notebook_runner.build_and_execute_notebook(NOTEBOOK_PATH, cwd=ROOT_DIR)

    return {
        "status": "PASS",
        "reconciliation_status": rec_report["status"],
        "reconciliation_checks": f"{rec_report['passed_checks']}/{rec_report['total_checks']}",
        "excel_audit_status": excel_audit["status"],
        "excel_formula_cells": excel_audit["total_formula_cells"],
        "figures_generated": generated_figs,
        "notebook_path": str(executed_nb),
        "mode_a_npv": base_val.npv,
        "mode_a_irr": base_val.irr,
        "mode_b_npv": detailed_val.npv,
        "mode_b_irr": detailed_val.irr,
        "mc_mode_a_prob_npv_positive": mc_mode_a.prob_npv_positive,
    }


def main() -> int:
    summary = run_pipeline()
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
