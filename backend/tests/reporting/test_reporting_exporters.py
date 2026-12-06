"""Tests for JSON, CSV, Excel (.xlsx), and ReportLab PDF exporters and formatters."""

from __future__ import annotations

import csv
import json
from datetime import UTC, datetime
from io import BytesIO, StringIO

import openpyxl

from app.reporting import (
    ProjectReportBundle,
    export_project_csv_bytes,
    export_project_excel_bytes,
    export_project_json_bytes,
    export_project_pdf_bytes,
    format_currency,
    format_indian_number,
    format_pct,
    generate_cashflow_csv_template_bytes,
    generate_cashflow_xlsx_template_bytes,
)
from app.schemas import (
    BreakEvenItem,
    BreakEvenResponse,
    CashFlowPeriodRow,
    DecisionCriterion,
    DecisionRecommendation,
    MonteCarloCdfPoint,
    MonteCarloHistogramBin,
    MonteCarloPercentiles,
    MonteCarloResponse,
    NpvProfilePoint,
    ProjectAssumptions,
    ProjectDetailResponse,
    ScenarioAnalysisResponse,
    ScenarioItemResult,
    TornadoItem,
    TornadoResponse,
    ValuationResult,
    ValuationSummary,
)


def _sample_bundle() -> ProjectReportBundle:
    assumptions = ProjectAssumptions(
        mode="mode_a_direct",
        currency="INR",
        horizon_years=5,
        initial_outlay=2500000.0,
        discount_rate=0.12,
        annual_gross_savings=900000.0,
        annual_operating_cost=150000.0,
        residual_value=0.0,
    )
    rows: list[CashFlowPeriodRow] = []
    cum_cf = 0.0
    cum_pv = 0.0
    for t in range(6):
        df = 1.0 / ((1.0 + 0.12) ** t)
        if t == 0:
            gb, opex, capex, net_cf = 0.0, 0.0, 2500000.0, -2500000.0
        else:
            gb, opex, capex, net_cf = 900000.0, 150000.0, 0.0, 750000.0
        pv = net_cf * df
        cum_cf += net_cf
        cum_pv += pv
        rows.append(
            CashFlowPeriodRow(
                period=t,
                label=f"Year {t}",
                gross_benefit=gb,
                operating_cost=opex,
                ebitda=gb - opex,
                depreciation=0.0,
                ebit=gb - opex,
                tax=0.0,
                nopat=gb - opex,
                capex_outflow=capex,
                delta_working_capital=0.0,
                terminal_value=0.0,
                net_cash_flow=net_cf,
                discount_factor=df,
                present_value=pv,
                cumulative_cash_flow=cum_cf,
                cumulative_present_value=cum_pv,
            )
        )

    valuation = ValuationResult(
        discount_rate=0.12,
        npv=203582.151759,
        irr=0.15238237,
        irr_status="single_root",
        mirr=0.138192,
        profitability_index=1.08143286,
        simple_payback_years=3.33333333,
        discounted_payback_years=4.51,
        total_roi=0.50,
        annualized_roi=0.10,
        pv_of_inflows=2703582.151759,
        pv_of_outflows=2500000.0,
        irr_roots=[0.15238237],
        sign_changes_count=1,
        irr_warning=None,
        mirr_finance_rate=0.12,
        mirr_reinvestment_rate=0.12,
        npv_profile=[
            NpvProfilePoint(rate=0.0, npv=1250000.0),
            NpvProfilePoint(rate=0.12, npv=203582.151759),
            NpvProfilePoint(rate=0.15238237, npv=0.0),
            NpvProfilePoint(rate=0.20, npv=-257040.25),
        ],
        cash_flows=rows,
    )
    now = datetime.now(UTC)
    project = ProjectDetailResponse(
        id="00000000-0000-0000-0000-000000000001",
        name="=Pricing Automation Benchmark",  # Tests formula injection protection in exports!
        code="BENCH-01",
        category="Operations Automation",
        description="=CMD('calc') Hypothetical benchmark description",
        organization_label="Hypothetical Financial Services Organization",
        is_hypothetical=True,
        is_benchmark=True,
        tags=["benchmark", "hypothetical"],
        assumptions=assumptions,
        created_at=now,
        updated_at=now,
        latest_summary=ValuationSummary(**valuation.model_dump()),
        valuation=valuation,
    )
    scenarios = ScenarioAnalysisResponse(
        project_id=project.id,
        scenarios=[
            ScenarioItemResult(
                id="sc-1",
                name="Pessimistic",
                probability=0.25,
                annual_gross_savings=650000.0,
                valuation=ValuationSummary(
                    discount_rate=0.12,
                    npv=-697611.898827,
                    irr=0.0,
                    irr_status="single_root",
                    mirr=0.05,
                    profitability_index=0.72,
                    simple_payback_years=5.0,
                    discounted_payback_years=None,
                    total_roi=0.0,
                    annualized_roi=0.0,
                ),
            ),
            ScenarioItemResult(
                id="sc-2",
                name="Base",
                probability=0.50,
                annual_gross_savings=900000.0,
                valuation=ValuationSummary(**valuation.model_dump()),
            ),
            ScenarioItemResult(
                id="sc-3",
                name="Optimistic",
                probability=0.25,
                annual_gross_savings=1150000.0,
                valuation=ValuationSummary(
                    discount_rate=0.12,
                    npv=1104776.202345,
                    irr=0.2865,
                    irr_status="single_root",
                    mirr=0.19,
                    profitability_index=1.44,
                    simple_payback_years=2.5,
                    discounted_payback_years=3.2,
                    total_roi=1.0,
                    annualized_roi=0.20,
                ),
            ),
        ],
        expected_npv=203582.151759,
        npv_std_dev=637240.0,
        npv_coefficient_of_variation=3.13,
        probability_sum=1.0,
    )
    tornado = TornadoResponse(
        project_id=project.id,
        base_npv=203582.15,
        variation_pct=0.20,
        items=[
            TornadoItem(
                variable_key="annual_gross_savings",
                variable_label="Annual Gross Savings",
                base_input=900000.0,
                low_input=720000.0,
                high_input=1080000.0,
                low_npv=-445278.0,
                high_npv=852442.0,
                base_npv=203582.15,
                swing_abs=1297720.0,
            )
        ],
    )
    breakeven = BreakEvenResponse(
        project_id=project.id,
        items=[
            BreakEvenItem(
                variable_key="annual_gross_savings",
                variable_label="Annual Gross Savings",
                base_value=900000.0,
                break_even_value=843524.33,
                margin_of_safety_pct=0.06275,
                achieved=True,
                interpretation="Savings can drop 6.28% before NPV reaches zero.",
            )
        ],
    )
    mc = MonteCarloResponse(
        project_id=project.id,
        iterations=1000,
        seed=42,
        hurdle_rate=0.12,
        correlation_mode="independent",
        disclaimer="Probabilities are conditional on modeled assumptions.",
        mean_npv=201000.0,
        median_npv=203500.0,
        std_npv=350000.0,
        min_npv=-750000.0,
        max_npv=1150000.0,
        prob_npv_positive=0.72,
        prob_irr_above_hurdle=0.72,
        var_5_pct=-390000.0,
        cvar_5_pct=-510000.0,
        percentiles=MonteCarloPercentiles(
            p5=-390000.0,
            p10=-250000.0,
            p25=-40000.0,
            p50=203500.0,
            p75=440000.0,
            p90=680000.0,
            p95=810000.0,
        ),
        histogram=[
            MonteCarloHistogramBin(bin_start=-750000.0, bin_end=0.0, count=280, density=0.28)
        ],
        cdf_curve=[MonteCarloCdfPoint(value=-750000.0, cumulative_prob=0.0)],
    )
    decision = DecisionRecommendation(
        project_id=project.id,
        verdict="APPROVE",
        status_label="Financially Viable",
        confidence_score=84.5,
        headline="Financially viable investment clearing 12% hurdle rate.",
        executive_rationale="NPV is positive at ₹2,03,582.15 with 15.24% IRR.",
        criteria=[
            DecisionCriterion(
                key="npv",
                label="Net Present Value",
                actual_display="₹2,03,582.15",
                threshold_display="> ₹0.00",
                passed=True,
                weight=0.35,
                score=90.0,
                rationale="NPV exceeds break-even tolerance.",
            )
        ],
        contradictory_indicators=[],
        assumptions_impacting_decision=["Savings realization assumed 100%"],
        key_risks=["Implementation delay risk"],
        recommended_actions=["Monitor quarterly benefit realization"],
        disclaimer="Hypothetical decision support evaluation.",
    )
    return ProjectReportBundle(
        project=project,
        valuation=valuation,
        scenarios=scenarios,
        tornado=tornado,
        breakeven=breakeven,
        monte_carlo=mc,
        decision=decision,
    )


def test_indian_currency_and_percentage_formatting() -> None:
    assert format_indian_number(2500000.0, decimals=0) == "25,00,000"
    assert format_currency(203582.151759, "INR", decimals=2) == "₹2,03,582.15"
    assert format_currency(-697611.898827, "INR", decimals=2) == "-₹6,97,611.90"
    assert format_pct(0.15238237, decimals=4) == "15.2382%"


def test_json_exporter_valid_finite_and_metadata() -> None:
    bundle = _sample_bundle()
    raw = export_project_json_bytes(bundle)
    parsed = json.loads(raw.decode("utf-8"))
    assert parsed["schema_version"] == "1.1.0"
    assert parsed["valuation"]["npv"] == 203582.151759
    assert "Hypothetical" in parsed["case_study_notice"]


def test_csv_exporter_neutralizes_formula_injection() -> None:
    bundle = _sample_bundle()
    raw = export_project_csv_bytes(bundle)
    text = raw.decode("utf-8-sig")
    rows = list(csv.reader(StringIO(text)))
    name_rows = [r for r in rows if len(r) >= 3 and r[1] == "Project Name"]
    assert name_rows
    assert name_rows[0][2] == "'=Pricing Automation Benchmark"
    desc_rows = [r for r in rows if len(r) >= 3 and r[1] == "Description"]
    assert desc_rows[0][2].startswith("'=CMD")


def test_excel_exporter_contains_live_formulas_and_irr_warning() -> None:
    bundle = _sample_bundle()
    xlsx_bytes = export_project_excel_bytes(bundle)
    wb = openpyxl.load_workbook(BytesIO(xlsx_bytes), data_only=False)
    try:
        assert "Cash_Flow_Model" in wb.sheetnames
        assert "Assumptions_Inputs" in wb.sheetnames
        assert "Executive_Summary" in wb.sheetnames

        ws_exec = wb["Executive_Summary"]
        assert str(ws_exec["A1"].value).startswith("CapitalLens")

        ws_cf = wb["Cash_Flow_Model"]
        all_cells = [
            str(cell.value)
            for row in ws_cf.iter_rows(values_only=False)
            for cell in row
            if cell.value is not None
        ]
        assert any(v.startswith("=NPV(") and "+M4" in v for v in all_cells)
        assert any("IRR(M4:M9)" in v for v in all_cells)
        assert any("MIRR(M4:M9" in v for v in all_cells)
        assert any("INITIAL-GUESS LIMITATION" in v for v in all_cells)
    finally:
        wb.close()


def test_pdf_exporter_produces_valid_pdf_document() -> None:
    bundle = _sample_bundle()
    pdf_bytes = export_project_pdf_bytes(bundle)
    assert pdf_bytes.startswith(b"%PDF-")
    assert len(pdf_bytes) > 15000


def test_cashflow_templates_generation() -> None:
    csv_bytes = generate_cashflow_csv_template_bytes(horizon_years=5)
    rows = list(csv.reader(StringIO(csv_bytes.decode("utf-8-sig"))))
    assert rows[0][0] == "period"
    assert len(rows) == 7  # header + Year 0..5

    xlsx_bytes = generate_cashflow_xlsx_template_bytes(horizon_years=5)
    wb = openpyxl.load_workbook(BytesIO(xlsx_bytes), data_only=True)
    try:
        ws = wb["CashFlows_Template"]
        assert ws["A1"].value == "period"
        assert ws["A2"].value == 0
        assert ws["A7"].value == 5
    finally:
        wb.close()
