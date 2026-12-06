"""CSV exporter and cash flow upload template generator with formula-injection protection."""

from __future__ import annotations

import csv
from io import StringIO
from typing import Any

from app.core.security import sanitize_csv_cell
from app.reporting.bundle import ProjectReportBundle


def _write_sanitized_row(writer: Any, row: list[Any]) -> None:
    writer.writerow([sanitize_csv_cell(cell) for cell in row])


def export_project_csv_bytes(bundle: ProjectReportBundle) -> bytes:
    """Export project summary, cash flow schedule, and analytical tables as UTF-8 BOM CSV."""
    output = StringIO()
    writer = csv.writer(output, lineterminator="\n")
    project = bundle.project
    val = bundle.valuation
    assumptions = project.assumptions

    _write_sanitized_row(writer, ["Section", "Metric / Field", "Value", "Unit / Notes"])
    _write_sanitized_row(writer, ["Metadata", "Application", "CapitalLens", bundle.app_version])
    _write_sanitized_row(
        writer, ["Metadata", "Exported At (UTC)", bundle.exported_at.isoformat(), "ISO-8601"]
    )
    _write_sanitized_row(writer, ["Metadata", "Project ID", project.id, ""])
    _write_sanitized_row(writer, ["Metadata", "Project Name", project.name, ""])
    _write_sanitized_row(writer, ["Metadata", "Code", project.code or "", ""])
    _write_sanitized_row(writer, ["Metadata", "Category", project.category, ""])
    _write_sanitized_row(
        writer,
        [
            "Metadata",
            "Organization Label",
            project.organization_label,
            "Hypothetical case study" if project.is_hypothetical else "User project",
        ],
    )
    _write_sanitized_row(writer, ["Metadata", "Description", project.description, ""])
    _write_sanitized_row(writer, ["Metadata", "Mode", assumptions.mode, assumptions.currency])
    _write_sanitized_row(writer, ["Metadata", "Price Basis", assumptions.price_basis, ""])

    _write_sanitized_row(writer, [])
    _write_sanitized_row(
        writer, ["Valuation KPI", "Discount / Hurdle Rate", val.discount_rate, "decimal"]
    )
    _write_sanitized_row(writer, ["Valuation KPI", "NPV", val.npv, assumptions.currency])
    _write_sanitized_row(
        writer, ["Valuation KPI", "IRR", val.irr if val.irr is not None else "", val.irr_status]
    )
    _write_sanitized_row(
        writer,
        ["Valuation KPI", "IRR Roots", "; ".join(f"{r:.8f}" for r in val.irr_roots), "decimal"],
    )
    _write_sanitized_row(
        writer, ["Valuation KPI", "MIRR", val.mirr if val.mirr is not None else "", "decimal"]
    )
    _write_sanitized_row(
        writer,
        [
            "Valuation KPI",
            "Profitability Index (PI)",
            val.profitability_index if val.profitability_index is not None else "",
            "ratio",
        ],
    )
    _write_sanitized_row(
        writer,
        [
            "Valuation KPI",
            "Simple Payback (Years)",
            val.simple_payback_years if val.simple_payback_years is not None else "",
            "years",
        ],
    )
    _write_sanitized_row(
        writer,
        [
            "Valuation KPI",
            "Discounted Payback (Years)",
            val.discounted_payback_years if val.discounted_payback_years is not None else "",
            "years",
        ],
    )
    _write_sanitized_row(
        writer,
        [
            "Valuation KPI",
            "Total ROI",
            val.total_roi if val.total_roi is not None else "",
            "decimal",
        ],
    )
    _write_sanitized_row(
        writer,
        [
            "Valuation KPI",
            "Annualized ROI",
            val.annualized_roi if val.annualized_roi is not None else "",
            "decimal",
        ],
    )
    _write_sanitized_row(
        writer, ["Valuation KPI", "PV of Inflows", val.pv_of_inflows, assumptions.currency]
    )
    _write_sanitized_row(
        writer, ["Valuation KPI", "PV of Outflows", val.pv_of_outflows, assumptions.currency]
    )

    _write_sanitized_row(writer, [])
    _write_sanitized_row(writer, ["Cash Flow Schedule"])
    _write_sanitized_row(
        writer,
        [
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
            "notes",
        ],
    )
    for row in val.cash_flows:
        _write_sanitized_row(
            writer,
            [
                row.period,
                row.label,
                row.gross_benefit,
                row.operating_cost,
                row.ebitda,
                row.depreciation,
                row.ebit,
                row.tax,
                row.nopat,
                row.capex_outflow,
                row.delta_working_capital,
                row.terminal_value,
                row.net_cash_flow,
                row.discount_factor,
                row.present_value,
                row.cumulative_cash_flow,
                row.cumulative_present_value,
                row.notes or "",
            ],
        )

    if bundle.scenarios is not None and bundle.scenarios.scenarios:
        _write_sanitized_row(writer, [])
        _write_sanitized_row(
            writer,
            [
                "Scenarios",
                "Expected NPV",
                bundle.scenarios.expected_npv,
                "StdDev",
                bundle.scenarios.npv_std_dev,
            ],
        )
        _write_sanitized_row(
            writer,
            [
                "scenario_name",
                "probability",
                "npv",
                "irr",
                "irr_status",
                "mirr",
                "profitability_index",
                "simple_payback_years",
                "notes",
            ],
        )
        for item in bundle.scenarios.scenarios:
            _write_sanitized_row(
                writer,
                [
                    item.name,
                    item.probability,
                    item.valuation.npv,
                    item.valuation.irr if item.valuation.irr is not None else "",
                    item.valuation.irr_status,
                    item.valuation.mirr if item.valuation.mirr is not None else "",
                    item.valuation.profitability_index
                    if item.valuation.profitability_index is not None
                    else "",
                    item.valuation.simple_payback_years
                    if item.valuation.simple_payback_years is not None
                    else "",
                    item.notes or "",
                ],
            )

    if bundle.breakeven is not None and bundle.breakeven.items:
        _write_sanitized_row(writer, [])
        _write_sanitized_row(writer, ["Break-Even Analysis"])
        _write_sanitized_row(
            writer,
            [
                "variable_key",
                "variable_label",
                "base_value",
                "break_even_value",
                "margin_of_safety_pct",
                "achieved",
                "interpretation",
            ],
        )
        for be in bundle.breakeven.items:
            _write_sanitized_row(
                writer,
                [
                    be.variable_key,
                    be.variable_label,
                    be.base_value,
                    be.break_even_value if be.break_even_value is not None else "",
                    be.margin_of_safety_pct if be.margin_of_safety_pct is not None else "",
                    be.achieved,
                    be.interpretation,
                ],
            )

    if bundle.decision is not None:
        _write_sanitized_row(writer, [])
        _write_sanitized_row(
            writer,
            [
                "Decision Engine",
                bundle.decision.verdict,
                bundle.decision.status_label,
                f"Confidence {bundle.decision.confidence_score:.1f}/100",
            ],
        )
        _write_sanitized_row(writer, ["Decision Headline", bundle.decision.headline])
        _write_sanitized_row(writer, ["Decision Rationale", bundle.decision.executive_rationale])
        _write_sanitized_row(writer, ["Disclaimer", bundle.decision.disclaimer])

    return output.getvalue().encode("utf-8-sig")


def generate_cashflow_csv_template_bytes(horizon_years: int = 5) -> bytes:
    """Generate a clean CSV cash flow import template for Year 0..horizon_years."""
    output = StringIO()
    writer = csv.writer(output, lineterminator="\n")
    _write_sanitized_row(
        writer,
        [
            "period",
            "label",
            "gross_benefit",
            "operating_cost",
            "capex_outflow",
            "delta_working_capital",
            "one_off_adjustment",
            "direct_net_cash_flow",
            "notes",
        ],
    )
    _write_sanitized_row(
        writer,
        [0, "Year 0", 0.0, 0.0, 2500000.0, 0.0, 0.0, -2500000.0, "Initial outlay (Year 0)"],
    )
    for year in range(1, horizon_years + 1):
        _write_sanitized_row(
            writer,
            [
                year,
                f"Year {year}",
                900000.0,
                150000.0,
                0.0,
                0.0,
                0.0,
                750000.0,
                f"Operating Year {year}",
            ],
        )
    return output.getvalue().encode("utf-8-sig")
