"""Build the standalone, formula-driven CapitalLens reference Excel workbook.

Generates:
    artifacts/excel/CapitalLens_Financial_Model.xlsx

Every output metric, schedule, scenario, sensitivity matrix, WACC calculation,
and IRR limitation case uses live Excel formulas (=NPV(r, Y1:YN)+Y0, =IRR(...),
=MIRR(...), =PMT(...), =SUM(...), =IF(...)) with clear visual separation of
Editable Inputs, Calculated Formulas, Cross-Sheet Links, Assumptions, and Warnings.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

from openpyxl import Workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.formatting.rule import CellIsRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

ROOT_DIR = Path(__file__).resolve().parents[1]
ASSUMPTIONS_PATH = ROOT_DIR / "research" / "assumptions" / "case_study_assumptions.json"
SCENARIOS_CSV = ROOT_DIR / "research" / "datasets" / "scenario_assumptions.csv"
IRR_LAB_CSV = ROOT_DIR / "research" / "datasets" / "irr_limitation_cases.csv"
OUTPUT_XLSX = ROOT_DIR / "artifacts" / "excel" / "CapitalLens_Financial_Model.xlsx"

# Number formats
FMT_INR = '₹#,##,##0.00;[Red]-₹#,##,##0.00;"-"'
FMT_INR_INT = '₹#,##,##0;[Red]-₹#,##,##0;"-"'
FMT_PCT = "0.00%"
FMT_PCT_PRECISE = "0.000000%"
FMT_DEC = "0.0000"
FMT_DEC_2 = "0.00"
FMT_INT = "0"

# Visual palette
NAVY = "0F172A"
SLATE_HDR = "1E293B"
TEAL_ACCENT = "0F766E"
SUBHDR_BG = "E2E8F0"
INPUT_BG = "EBF3FE"
INPUT_FONT = "003399"
CALC_BG = "FFFFFF"
CALC_ALT_BG = "F8FAFC"
LINK_FONT = "065F46"
WARN_BG = "FEF3C7"
WARN_FONT = "92400E"
ERR_BG = "FEE2E2"
ERR_FONT = "991B1B"
OK_BG = "DCFCE7"
OK_FONT = "166534"
NOTE_FONT = "475569"

THIN_GRAY = Side(border_style="thin", color="CBD5E1")
MED_NAVY = Side(border_style="medium", color=NAVY)
DOUBLE_BOTTOM = Side(border_style="double", color=NAVY)

BORDER_DATA = Border(left=THIN_GRAY, right=THIN_GRAY, top=THIN_GRAY, bottom=THIN_GRAY)
BORDER_HDR = Border(left=THIN_GRAY, right=THIN_GRAY, top=MED_NAVY, bottom=MED_NAVY)
BORDER_TOTAL = Border(left=THIN_GRAY, right=THIN_GRAY, top=THIN_GRAY, bottom=DOUBLE_BOTTOM)

FONT_TITLE = Font(name="Calibri", size=15, bold=True, color="FFFFFF")
FONT_SUBTITLE = Font(name="Calibri", size=10, italic=True, color="E2E8F0")
FONT_SECTION = Font(name="Calibri", size=11, bold=True, color=NAVY)
FONT_TH = Font(name="Calibri", size=10, bold=True, color="FFFFFF")
FONT_INPUT = Font(name="Calibri", size=10, bold=False, color=INPUT_FONT)
FONT_CALC = Font(name="Calibri", size=10, bold=False, color="111827")
FONT_CALC_BOLD = Font(name="Calibri", size=10, bold=True, color="111827")
FONT_LINK = Font(name="Calibri", size=10, bold=False, color=LINK_FONT)
FONT_LINK_BOLD = Font(name="Calibri", size=10, bold=True, color=LINK_FONT)
FONT_NOTE = Font(name="Calibri", size=9, italic=True, color=NOTE_FONT)
FONT_WARN = Font(name="Calibri", size=10, bold=True, color=WARN_FONT)

FILL_TITLE = PatternFill("solid", fgColor=NAVY)
FILL_TH = PatternFill("solid", fgColor=SLATE_HDR)
FILL_SUBHDR = PatternFill("solid", fgColor=SUBHDR_BG)
FILL_INPUT = PatternFill("solid", fgColor=INPUT_BG)
FILL_CALC = PatternFill("solid", fgColor=CALC_BG)
FILL_ALT = PatternFill("solid", fgColor=CALC_ALT_BG)
FILL_WARN = PatternFill("solid", fgColor=WARN_BG)
FILL_ERR = PatternFill("solid", fgColor=ERR_BG)
FILL_OK = PatternFill("solid", fgColor=OK_BG)


def _style_banner(ws: Any, title: str, subtitle: str, max_col: int) -> None:
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=max_col)
    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=max_col)
    c1 = ws.cell(row=1, column=1, value=title)
    c1.font = FONT_TITLE
    c1.fill = FILL_TITLE
    c1.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    c2 = ws.cell(row=2, column=1, value=subtitle)
    c2.font = FONT_SUBTITLE
    c2.fill = FILL_TITLE
    c2.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    for col in range(1, max_col + 1):
        ws.cell(row=1, column=col).fill = FILL_TITLE
        ws.cell(row=2, column=col).fill = FILL_TITLE
    ws.row_dimensions[1].height = 28
    ws.row_dimensions[2].height = 20
    ws.views.sheetView[0].showGridLines = True


def _style_section(ws: Any, row: int, text: str, max_col: int) -> None:
    ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=max_col)
    c = ws.cell(row=row, column=1, value=text)
    c.font = FONT_SECTION
    c.fill = FILL_SUBHDR
    c.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    for col in range(1, max_col + 1):
        cell = ws.cell(row=row, column=col)
        cell.fill = FILL_SUBHDR
        cell.border = BORDER_HDR
    ws.row_dimensions[row].height = 22


def _style_table_headers(ws: Any, row: int, headers: list[str], start_col: int = 1) -> None:
    for idx, h in enumerate(headers):
        cell = ws.cell(row=row, column=start_col + idx, value=h)
        cell.font = FONT_TH
        cell.fill = FILL_TH
        cell.border = BORDER_HDR
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws.row_dimensions[row].height = 24


def _set_input(cell: Any, value: Any, num_format: str | None = None) -> None:
    cell.value = value
    cell.font = FONT_INPUT
    cell.fill = FILL_INPUT
    cell.border = BORDER_DATA
    if num_format:
        cell.number_format = num_format
    cell.alignment = Alignment(
        horizontal="right" if isinstance(value, (int, float)) else "left",
        vertical="center",
    )


def _set_calc(
    cell: Any,
    formula_or_val: Any,
    num_format: str | None = None,
    *,
    bold: bool = False,
    link: bool = False,
    total: bool = False,
    alt: bool = False,
) -> None:
    cell.value = formula_or_val
    if link:
        cell.font = FONT_LINK_BOLD if bold else FONT_LINK
    else:
        cell.font = FONT_CALC_BOLD if bold else FONT_CALC
    cell.fill = FILL_ALT if alt else FILL_CALC
    cell.border = BORDER_TOTAL if total else BORDER_DATA
    if num_format:
        cell.number_format = num_format
    cell.alignment = Alignment(
        horizontal="right" if num_format else "left",
        vertical="center",
    )


def _auto_fit_columns(ws: Any, min_width: int = 12, max_width: int = 44) -> None:
    for col in ws.columns:
        col_idx = col[0].column
        letter = get_column_letter(col_idx)
        longest = 0
        for cell in col:
            if cell.row in (1, 2):
                continue
            val = "" if cell.value is None else str(cell.value)
            if val.startswith("="):
                longest = max(longest, 14)
            else:
                longest = max(longest, len(val))
        ws.column_dimensions[letter].width = max(min_width, min(max_width, longest + 4))


def _build_base_case_sheet(wb: Workbook, assumptions: dict[str, Any]) -> Any:
    ws = wb.create_sheet("Base_Case_Model")
    _style_banner(
        ws,
        "Mode A Direct — Canonical Simplified Benchmark Model (Hypothetical)",
        "Hypothetical Financial Services Organization | Pricing Operations Automation "
        "(Excludes tax, dep., inflation, NWC)",
        max_col=13,
    )

    base = assumptions["benchmark_mode_a_direct"]["assumptions"]

    _style_section(ws, 4, "1. Editable Project Assumptions & Modeling Parameters", 5)
    _style_table_headers(
        ws, 5, ["Parameter", "Input / Value", "Unit", "Classification", "Rationale / Scope Note"]
    )

    rows_meta = [
        (
            "Initial Capital Outlay (Year 0 Magnitude)",
            float(base["initial_outlay"]),
            FMT_INR,
            "Editable Input",
            "Converted to -₹25,00,000 at Period 0 (hypothetical)",
        ),
        (
            "Evaluation Horizon",
            int(base["horizon_years"]),
            FMT_INT,
            "Editable Input",
            "5-year operating horizon (Years 1..5)",
        ),
        (
            "Annual Gross Operational Savings",
            float(base["annual_gross_savings"]),
            FMT_INR,
            "Editable Input",
            "Hypothetical annual recurring pricing automation savings",
        ),
        (
            "Annual Operating Cost (Opex)",
            float(base["annual_operating_cost"]),
            FMT_INR,
            "Editable Input",
            "Hypothetical annual support, maintenance & hosting opex",
        ),
        (
            "Residual / Salvage Value (Year 5)",
            float(base["residual_value"]),
            FMT_INR,
            "Editable Input",
            "Conservative zero terminal salvage value",
        ),
        (
            "Discount / Hurdle Rate",
            float(base["discount_rate"]),
            FMT_PCT,
            "Editable Input",
            "12.00% corporate hurdle rate stored as decimal 0.12",
        ),
        (
            "MIRR Finance Rate",
            "=B11",
            FMT_PCT,
            "Calculated Link",
            "Defaults to corporate hurdle rate",
        ),
        (
            "MIRR Reinvestment Rate",
            "=B11",
            FMT_PCT,
            "Calculated Link",
            "Defaults to corporate hurdle rate",
        ),
        (
            "Annual Recurring Net Cash Flow (Years 1–5)",
            "=B8-B9",
            FMT_INR,
            "Calculated Formula",
            "Gross Savings minus Annual Opex",
        ),
    ]
    # Row indices: B6=outlay, B7=horizon, B8=savings, B9=opex, B10=residual, B11=rate, B14=net_cf
    for idx, (label, val, fmt, cls_txt, note) in enumerate(rows_meta, start=6):
        ws.cell(row=idx, column=1, value=label).font = FONT_CALC
        ws.cell(row=idx, column=1).border = BORDER_DATA
        c_val = ws.cell(row=idx, column=2)
        if cls_txt == "Editable Input":
            _set_input(c_val, val, fmt)
        else:
            _set_calc(c_val, val, fmt, bold=(idx == 14))
        c_unit = ws.cell(
            row=idx,
            column=3,
            value="INR" if "INR" in fmt or "₹" in fmt else ("%" if "%" in fmt else "Years"),
        )
        c_unit.font = FONT_NOTE
        c_unit.border = BORDER_DATA
        c_unit.alignment = Alignment(horizontal="center", vertical="center")
        c_cls = ws.cell(row=idx, column=4, value=cls_txt)
        c_cls.font = FONT_INPUT if cls_txt == "Editable Input" else FONT_NOTE
        c_cls.border = BORDER_DATA
        c_note = ws.cell(row=idx, column=5, value=note)
        c_note.font = FONT_NOTE
        c_note.border = BORDER_DATA

    _style_section(ws, 16, "2. Explicit Year 0..5 Cash Flow & Present Value Schedule", 13)
    cf_headers = [
        "Period",
        "Label",
        "Gross Savings",
        "Operating Cost",
        "CapEx / Residual",
        "Net Cash Flow",
        "Discount Factor",
        "Present Value (PV)",
        "Cumulative CF",
        "Cumulative PV",
        "Simple Payback Incr.",
        "Disc. Payback Incr.",
        "Year Check",
    ]
    _style_table_headers(ws, 17, cf_headers)

    # Rows 18..23 represent Period 0..5
    for p in range(6):
        r = 18 + p
        alt = p % 2 == 1
        _set_calc(ws.cell(row=r, column=1), p, FMT_INT, alt=alt)
        ws.cell(row=r, column=1).alignment = Alignment(horizontal="center", vertical="center")
        _set_calc(ws.cell(row=r, column=2), f"Year {p}", alt=alt)

        if p == 0:
            _set_calc(ws.cell(row=r, column=3), 0.0, FMT_INR, alt=alt)
            _set_calc(ws.cell(row=r, column=4), 0.0, FMT_INR, alt=alt)
            _set_calc(ws.cell(row=r, column=5), "=-$B$6", FMT_INR, alt=alt)
        else:
            _set_calc(ws.cell(row=r, column=3), "=$B$8", FMT_INR, alt=alt)
            _set_calc(ws.cell(row=r, column=4), "=$B$9", FMT_INR, alt=alt)
            _set_calc(ws.cell(row=r, column=5), f"=IF(A{r}=$B$7,$B$10,0)", FMT_INR, alt=alt)

        _set_calc(ws.cell(row=r, column=6), f"=C{r}-D{r}+E{r}", FMT_INR, bold=True, alt=alt)
        _set_calc(ws.cell(row=r, column=7), f"=1/((1+$B$11)^A{r})", FMT_DEC, alt=alt)
        _set_calc(ws.cell(row=r, column=8), f"=F{r}*G{r}", FMT_INR, bold=True, alt=alt)
        if p == 0:
            _set_calc(ws.cell(row=r, column=9), f"=F{r}", FMT_INR, alt=alt)
            _set_calc(ws.cell(row=r, column=10), f"=H{r}", FMT_INR, alt=alt)
            _set_calc(ws.cell(row=r, column=11), 0.0, FMT_DEC, alt=alt)
            _set_calc(ws.cell(row=r, column=12), 0.0, FMT_DEC, alt=alt)
        else:
            prev = r - 1
            _set_calc(ws.cell(row=r, column=9), f"=I{prev}+F{r}", FMT_INR, alt=alt)
            _set_calc(ws.cell(row=r, column=10), f"=J{prev}+H{r}", FMT_INR, alt=alt)
            _set_calc(
                ws.cell(row=r, column=11),
                f"=IF(I{prev}>=0,0,IF(I{r}>=0,-I{prev}/F{r},1))",
                FMT_DEC,
                alt=alt,
            )
            _set_calc(
                ws.cell(row=r, column=12),
                f"=IF(J{prev}>=0,0,IF(J{r}>=0,-J{prev}/H{r},1))",
                FMT_DEC,
                alt=alt,
            )
        _set_calc(ws.cell(row=r, column=13), f'=IF(A{r}<=$B$7,"Active","Beyond Horizon")', alt=alt)

    # Row 24 Totals
    _set_calc(ws.cell(row=24, column=1), "Total", bold=True, total=True)
    _set_calc(ws.cell(row=24, column=2), "Sum (Y0–Y5)", bold=True, total=True)
    for col in (3, 4, 5, 6, 8):
        ltr = get_column_letter(col)
        _set_calc(
            ws.cell(row=24, column=col), f"=SUM({ltr}18:{ltr}23)", FMT_INR, bold=True, total=True
        )
    _set_calc(ws.cell(row=24, column=7), "-", total=True)
    _set_calc(ws.cell(row=24, column=9), "=I23", FMT_INR, bold=True, total=True)
    _set_calc(ws.cell(row=24, column=10), "=J23", FMT_INR, bold=True, total=True)
    _set_calc(ws.cell(row=24, column=11), "=SUM(K19:K23)", FMT_DEC, bold=True, total=True)
    _set_calc(ws.cell(row=24, column=12), "=SUM(L19:L23)", FMT_DEC, bold=True, total=True)
    _set_calc(ws.cell(row=24, column=13), "Reconciled", bold=True, total=True)

    # Section 3: Capital Budgeting Valuation KPIs (Rows 26..39)
    _style_section(
        ws, 26, "3. Capital Budgeting Valuation & Break-Even Metrics (All Formula-Driven)", 5
    )
    _style_table_headers(
        ws,
        27,
        [
            "Valuation Metric",
            "Formula Output",
            "Benchmark / Threshold",
            "Excel Formula Pattern",
            "Financial Interpretation",
        ],
    )

    kpi_rows = [
        (
            "Net Present Value (NPV)",
            "=NPV(B11,F19:F23)+F18",
            FMT_INR,
            "> ₹0.00",
            "Formula: NPV(rate, Y1:Y5) + Y0 (Year 0 kept outside NPV!)",
            "Wealth created above 12% corporate hurdle rate",
        ),
        (
            "Internal Rate of Return (IRR)",
            "=IRR(F18:F23)",
            FMT_PCT_PRECISE,
            "> 12.00%",
            "Formula: IRR(Y0:Y5)",
            "Exceeds 12.00% hurdle rate by +323.8 bps",
        ),
        (
            "Modified IRR (MIRR)",
            "=MIRR(F18:F23,B12,B13)",
            FMT_PCT_PRECISE,
            "> 12.00%",
            "Formula: MIRR(Y0:Y5, fin_rate, reinv_rate)",
            "Assumes interim inflows reinvest at realistic 12.00% hurdle",
        ),
        (
            "PV of Future Inflows (Years 1–5)",
            "=NPV(B11,F19:F23)",
            FMT_INR,
            "> ₹25,00,000",
            "Formula: NPV(rate, Y1:Y5)",
            "Present value of future operating inflows",
        ),
        (
            "Profitability Index (PI)",
            "=B31/ABS(F18)",
            FMT_DEC,
            "> 1.0000",
            "Formula: PV(Inflows) / |Year0|",
            "₹1.0814 PV generated per ₹1.00 invested",
        ),
        (
            "Simple Payback Period (Years)",
            '=IF(I23<0,"Unrecovered",SUM(K19:K23))',
            FMT_DEC,
            "<= 5.00 yrs",
            "Fractional interpolation over Cumulative CF",
            "3 years, 4 months (3.3333 years)",
        ),
        (
            "Discounted Payback Period (Years)",
            '=IF(J23<0,"Unrecovered",SUM(L19:L23))',
            FMT_DEC,
            "<= 5.00 yrs",
            "Fractional interpolation over Cumulative PV",
            "Recovers full cost of capital within 4.5216 years",
        ),
        (
            "Total Accounting ROI (%)",
            "=(SUM(F19:F23)-ABS(F18))/ABS(F18)",
            FMT_PCT,
            "> 0.00%",
            "Formula: (Sum(Y1:Y5) - |Y0|) / |Y0|",
            "Undiscounted cumulative net return over outlay",
        ),
        (
            "Annualized ROI (%)",
            "=B35/B7",
            FMT_PCT,
            "> 0.00%",
            "Formula: Total_ROI / Horizon",
            "Average simple annual return ignoring time value",
        ),
        (
            "Break-Even Annual Net Cash Flow",
            "=PMT(B11,B7,-ABS(F18),B10)",
            FMT_INR,
            "< ₹7,50,000",
            "Formula: PMT(rate, horizon, -|Y0|, residual)",
            "Minimum annual net CF required for NPV = 0",
        ),
        (
            "Break-Even Annual Gross Savings",
            "=B37+B9",
            FMT_INR,
            "< ₹9,00,000",
            "Formula: BreakEven_NetCF + Opex",
            "Margin of safety = 6.28% below ₹9,00,000 base savings",
        ),
        (
            "Decision Verdict",
            '=IF(B28>0,"APPROVE (Financially Viable)",IF(B28=0,"FINANCIAL BREAK-EVEN","REJECT"))',
            None,
            "NPV > 0",
            "Formula: IF(NPV>0, APPROVE, ...)",
            "Clear accept under simplified benchmark assumptions",
        ),
    ]
    # B28=NPV, B29=IRR, B30=MIRR, B31=PV_Inflows, B32=PI, B33=SimplePB, B34=DiscPB, B38=BE_Gross
    for idx, (label, formula, fmt, thresh, pat, interp) in enumerate(kpi_rows, start=28):
        alt = idx % 2 == 1
        _set_calc(ws.cell(row=idx, column=1), label, bold=(idx in (28, 29, 32, 38, 39)), alt=alt)
        c_out = ws.cell(row=idx, column=2)
        _set_calc(c_out, formula, fmt, bold=(idx in (28, 29, 32, 38, 39)), alt=alt)
        if idx == 39:
            c_out.fill = FILL_OK
            c_out.font = Font(name="Calibri", size=10, bold=True, color=OK_FONT)
        _set_calc(ws.cell(row=idx, column=3), thresh, alt=alt)
        ws.cell(row=idx, column=3).alignment = Alignment(horizontal="center", vertical="center")
        ws.cell(row=idx, column=4, value=pat).font = FONT_NOTE
        ws.cell(row=idx, column=4).border = BORDER_DATA
        ws.cell(row=idx, column=5, value=interp).font = FONT_NOTE
        ws.cell(row=idx, column=5).border = BORDER_DATA

    # Chart placed cleanly to the right (G26)
    chart = BarChart()
    chart.type = "col"
    chart.style = 10
    chart.title = "Base Case Cash Flows & Cumulative PV (INR)"
    chart.y_axis.title = "INR"
    chart.x_axis.title = "Period"
    data = Reference(ws, min_col=6, max_col=6, min_row=17, max_row=23)
    pv_data = Reference(ws, min_col=8, max_col=8, min_row=17, max_row=23)
    cats = Reference(ws, min_col=2, min_row=18, max_row=23)
    chart.add_data(data, titles_from_data=True)
    chart.add_data(pv_data, titles_from_data=True)
    chart.set_categories(cats)
    chart.width = 18
    chart.height = 10
    ws.add_chart(chart, "G26")

    _auto_fit_columns(ws)
    ws.column_dimensions["A"].width = 42
    ws.column_dimensions["B"].width = 20
    return ws


def _build_mode_b_sheet(wb: Workbook, assumptions: dict[str, Any]) -> Any:
    ws = wb.create_sheet("Detailed_ModeB_FCF")
    _style_banner(
        ws,
        "Mode B Detailed — Unlevered Free Cash Flow (FCF) Model (Hypothetical)",
        "Hypothetical Financial Services Org | Year 0 Breakdown, 85% Realization, "
        "3-Mo Delay, 25% Tax, Dep. & NWC",
        max_col=21,
    )

    mb = assumptions["detailed_mode_b_fcf"]["assumptions"]

    _style_section(ws, 4, "1. Detailed Mode B Assumptions & Year 0 CapEx Breakdown", 5)
    _style_table_headers(
        ws,
        5,
        ["Parameter", "Input / Value", "Unit", "Classification", "Academic / Economic Rationale"],
    )

    mb_inputs = [
        (
            "Year 0 Software License Cost",
            float(mb["software_license_cost"]),
            FMT_INR,
            "Editable Input",
            "Pricing rules engine & workflow orchestration license",
        ),
        (
            "Year 0 Infrastructure & Security Cost",
            float(mb["infrastructure_cost"]),
            FMT_INR,
            "Editable Input",
            "Production compute, encrypted DB & HA failover",
        ),
        (
            "Year 0 Integration & Implementation Cost",
            float(mb["implementation_cost"]),
            FMT_INR,
            "Editable Input",
            "Core pricing feed adapters, ETL, UAT & cutover",
        ),
        (
            "Year 0 Training & Change Management Cost",
            float(mb["training_cost"]),
            FMT_INR,
            "Editable Input",
            "Analyst training, exception SOPs & governance",
        ),
        (
            "Canonical Initial Outlay (Year 0 Total CapEx)",
            "=SUM(B6:B9)",
            FMT_INR,
            "Calculated Formula",
            "Sum of 4 Year-0 components (never double-counted)",
        ),
        (
            "Gross Operational Savings Capacity (Full Run-Rate)",
            float(mb["annual_gross_savings"]),
            FMT_INR,
            "Editable Input",
            "Theoretical annual capacity before realization haircut",
        ),
        (
            "Cash-Realizable Savings Ratio",
            float(mb["savings_realization_pct"]),
            FMT_PCT,
            "Editable Input",
            "85% cash-realizable; 15% non-monetizable capacity excluded",
        ),
        (
            "Incremental Annual Revenue / Fee Capture",
            float(mb["additional_annual_revenue"]),
            FMT_INR,
            "Editable Input",
            "Reduced fee leakage from faster institutional quotes",
        ),
        (
            "Implementation Delay",
            int(mb["implementation_delay_months"]),
            FMT_INT,
            "Editable Input",
            "3-month stabilization reduces Year 1 active fraction to 75%",
        ),
        (
            "Base Annual Operating Cost (Opex)",
            float(mb["annual_operating_cost"]),
            FMT_INR,
            "Editable Input",
            "Vendor AMC, cloud runtime & L2 support starting Year 1",
        ),
        (
            "Annual Benefit Escalation Rate",
            float(mb["revenue_growth_rate"]),
            FMT_PCT,
            "Editable Input",
            "4.0% nominal escalation (wage/volume growth)",
        ),
        (
            "Annual Opex Inflation Rate",
            float(mb["cost_inflation_rate"]),
            FMT_PCT,
            "Editable Input",
            "5.0% annual vendor support & cloud inflation",
        ),
        (
            "Corporate Income Tax Rate",
            float(mb["tax_rate"]),
            FMT_PCT,
            "Editable Input",
            "25.0% baseline corporate tax applied to positive EBIT",
        ),
        (
            "Depreciable Asset Base",
            "=B10",
            FMT_INR,
            "Calculated Link",
            "Initial Year 0 CapEx depreciated over 5-year useful life",
        ),
        (
            "Depreciation Useful Life",
            int(mb["useful_life_years"]),
            FMT_INT,
            "Editable Input",
            "5-year straight-line depreciation (₹5,70,000/yr)",
        ),
        (
            "Mid-Cycle Replacement CapEx Amount",
            float(mb["replacement_capex_amount"]),
            FMT_INR,
            "Editable Input",
            "Planned Year 3 connector & security refresh",
        ),
        (
            "Mid-Cycle Replacement CapEx Year",
            int(mb["replacement_capex_year"]),
            FMT_INT,
            "Editable Input",
            "Occurs in Period 3",
        ),
        (
            "Initial Onboarding Working Capital (Year 0)",
            float(mb["initial_working_capital"]),
            FMT_INR,
            "Editable Input",
            "Operational settlement buffer committed at Year 0",
        ),
        (
            "Incremental Working Capital % of Benefit",
            float(mb["working_capital_pct_of_savings"]),
            FMT_PCT,
            "Editable Input",
            "5.0% working capital intensity tied to realized benefits",
        ),
        (
            "Pre-Tax Terminal Salvage Value (Year 5)",
            float(mb["residual_value"]),
            FMT_INR,
            "Editable Input",
            "Reusable infrastructure/license value taxed on gain over NBV",
        ),
        (
            "Nominal Discount / Hurdle Rate",
            float(mb["discount_rate"]),
            FMT_PCT,
            "Editable Input",
            "12.00% benchmark hurdle rate",
        ),
        (
            "Evaluation Horizon",
            int(mb["horizon_years"]),
            FMT_INT,
            "Editable Input",
            "5-year operating horizon",
        ),
    ]
    # B6..B9 components; B10=Total CapEx; B11=GrossSavings; B12=Realiz; B13=AddRev; B14=Delay;
    # B15=Opex; B16=RevGrowth; B17=CostInfl; B18=TaxRate; B19=DepBase; B20=UsefulLife;
    # B21=ReplCapex; B22=ReplYear; B23=InitWC; B24=WCPct; B25=Residual; B26=Rate; B27=Horizon
    for idx, (label, val, fmt, cls_txt, note) in enumerate(mb_inputs, start=6):
        ws.cell(row=idx, column=1, value=label).font = FONT_CALC
        ws.cell(row=idx, column=1).border = BORDER_DATA
        c_val = ws.cell(row=idx, column=2)
        if cls_txt == "Editable Input":
            _set_input(c_val, val, fmt)
        else:
            _set_calc(c_val, val, fmt, bold=(idx == 10))
        unit = (
            "Months"
            if "Delay" in label
            else ("Years" if fmt == FMT_INT else ("%" if "%" in fmt else "INR"))
        )
        c_u = ws.cell(row=idx, column=3, value=unit)
        c_u.font = FONT_NOTE
        c_u.border = BORDER_DATA
        c_u.alignment = Alignment(horizontal="center", vertical="center")
        c_c = ws.cell(row=idx, column=4, value=cls_txt)
        c_c.font = FONT_INPUT if cls_txt == "Editable Input" else FONT_NOTE
        c_c.border = BORDER_DATA
        c_n = ws.cell(row=idx, column=5, value=note)
        c_n.font = FONT_NOTE
        c_n.border = BORDER_DATA

    _style_section(ws, 29, "2. Year 0..5 Unlevered Free Cash Flow (FCF) Waterfall Schedule", 21)
    headers = [
        "Period",
        "Label",
        "Active Frac",
        "Gross Benefit",
        "Opex",
        "EBITDA",
        "Depreciation",
        "EBIT",
        "Tax (25%)",
        "NOPAT",
        "CapEx",
        "End NWC",
        "Delta NWC",
        "Terminal Val",
        "Net FCF",
        "Discount Factor",
        "Present Value",
        "Cumulative FCF",
        "Cumulative PV",
        "Simple PB Incr",
        "Disc PB Incr",
    ]
    _style_table_headers(ws, 30, headers)

    # Period 0..5 at rows 31..36
    # Columns: A=Period, B=Label, C=ActiveFrac, D=GrossBenefit, E=Opex, F=EBITDA, G=Dep,
    # H=EBIT, I=Tax, J=NOPAT, K=CapEx, L=EndNWC, M=DeltaNWC, N=TerminalVal, O=NetFCF,
    # P=DF, Q=PV, R=CumFCF, S=CumPV, T=SimplePB, U=DiscPB
    for p in range(6):
        r = 31 + p
        alt = p % 2 == 1
        _set_calc(ws.cell(row=r, column=1), p, FMT_INT, alt=alt)
        ws.cell(row=r, column=1).alignment = Alignment(horizontal="center", vertical="center")
        _set_calc(ws.cell(row=r, column=2), f"Year {p}", alt=alt)

        if p == 0:
            _set_calc(ws.cell(row=r, column=3), 0.0, FMT_PCT, alt=alt)
            for c_idx in range(4, 11):
                _set_calc(ws.cell(row=r, column=c_idx), 0.0, FMT_INR, alt=alt)
            _set_calc(ws.cell(row=r, column=11), "=$B$10", FMT_INR, alt=alt)  # CapEx
            _set_calc(ws.cell(row=r, column=12), "=$B$23", FMT_INR, alt=alt)  # End NWC
            _set_calc(ws.cell(row=r, column=13), "=$B$23", FMT_INR, alt=alt)  # Delta NWC
            _set_calc(ws.cell(row=r, column=14), 0.0, FMT_INR, alt=alt)  # Terminal
            _set_calc(ws.cell(row=r, column=15), "=-(K31+M31)", FMT_INR, bold=True, alt=alt)
            _set_calc(ws.cell(row=r, column=16), f"=1/((1+$B$26)^A{r})", FMT_DEC, alt=alt)
            _set_calc(ws.cell(row=r, column=17), f"=O{r}*P{r}", FMT_INR, bold=True, alt=alt)
            _set_calc(ws.cell(row=r, column=18), f"=O{r}", FMT_INR, alt=alt)
            _set_calc(ws.cell(row=r, column=19), f"=Q{r}", FMT_INR, alt=alt)
            _set_calc(ws.cell(row=r, column=20), 0.0, FMT_DEC, alt=alt)
            _set_calc(ws.cell(row=r, column=21), 0.0, FMT_DEC, alt=alt)
        else:
            prev = r - 1
            _set_calc(
                ws.cell(row=r, column=3), f"=MAX(0,MIN(12,12*A{r}-$B$14))/12", FMT_PCT, alt=alt
            )
            _set_calc(
                ws.cell(row=r, column=4),
                f"=($B$11*$B$12+$B$13)*((1+$B$16)^(A{r}-1))*C{r}",
                FMT_INR,
                alt=alt,
            )
            _set_calc(ws.cell(row=r, column=5), f"=$B$15*((1+$B$17)^(A{r}-1))", FMT_INR, alt=alt)
            _set_calc(ws.cell(row=r, column=6), f"=D{r}-E{r}", FMT_INR, alt=alt)
            _set_calc(
                ws.cell(row=r, column=7),
                f"=IF(A{r}<=$B$20,$B$19/$B$20,0)+IF(A{r}>=$B$22,IF($B$21>0,$B$21/($B$27-$B$22+1),0),0)",
                FMT_INR,
                alt=alt,
            )
            _set_calc(ws.cell(row=r, column=8), f"=F{r}-G{r}", FMT_INR, alt=alt)
            _set_calc(ws.cell(row=r, column=9), f"=MAX(0,H{r}*$B$18)", FMT_INR, alt=alt)
            _set_calc(ws.cell(row=r, column=10), f"=H{r}-I{r}", FMT_INR, alt=alt)
            _set_calc(ws.cell(row=r, column=11), f"=IF(A{r}=$B$22,$B$21,0)", FMT_INR, alt=alt)
            _set_calc(
                ws.cell(row=r, column=12), f"=IF(A{r}=$B$27,0,$B$23+$B$24*D{r})", FMT_INR, alt=alt
            )
            _set_calc(ws.cell(row=r, column=13), f"=L{r}-L{prev}", FMT_INR, alt=alt)
            _set_calc(
                ws.cell(row=r, column=14),
                f"=IF(A{r}=$B$27,$B$25-($B$25-MAX(0,$B$19+IF($B$22<=$B$27,$B$21,0)-SUM($G$32:G{r})))*$B$18,0)",
                FMT_INR,
                alt=alt,
            )
            _set_calc(
                ws.cell(row=r, column=15), f"=J{r}+G{r}-K{r}-M{r}+N{r}", FMT_INR, bold=True, alt=alt
            )
            _set_calc(ws.cell(row=r, column=16), f"=1/((1+$B$26)^A{r})", FMT_DEC, alt=alt)
            _set_calc(ws.cell(row=r, column=17), f"=O{r}*P{r}", FMT_INR, bold=True, alt=alt)
            _set_calc(ws.cell(row=r, column=18), f"=R{prev}+O{r}", FMT_INR, alt=alt)
            _set_calc(ws.cell(row=r, column=19), f"=S{prev}+Q{r}", FMT_INR, alt=alt)
            _set_calc(
                ws.cell(row=r, column=20),
                f"=IF(R{prev}>=0,0,IF(R{r}>=0,-R{prev}/O{r},1))",
                FMT_DEC,
                alt=alt,
            )
            _set_calc(
                ws.cell(row=r, column=21),
                f"=IF(S{prev}>=0,0,IF(S{r}>=0,-S{prev}/Q{r},1))",
                FMT_DEC,
                alt=alt,
            )

    # Row 37 Total Row
    _set_calc(ws.cell(row=37, column=1), "Total", bold=True, total=True)
    _set_calc(ws.cell(row=37, column=2), "Sum (Y0–Y5)", bold=True, total=True)
    _set_calc(ws.cell(row=37, column=3), "-", total=True)
    for col in range(4, 16):
        if col == 12:
            _set_calc(ws.cell(row=37, column=col), "=L36", FMT_INR, bold=True, total=True)
        else:
            ltr = get_column_letter(col)
            _set_calc(
                ws.cell(row=37, column=col),
                f"=SUM({ltr}31:{ltr}36)",
                FMT_INR,
                bold=True,
                total=True,
            )
    _set_calc(ws.cell(row=37, column=16), "-", total=True)
    _set_calc(ws.cell(row=37, column=17), "=SUM(Q31:Q36)", FMT_INR, bold=True, total=True)
    _set_calc(ws.cell(row=37, column=18), "=R36", FMT_INR, bold=True, total=True)
    _set_calc(ws.cell(row=37, column=19), "=S36", FMT_INR, bold=True, total=True)
    _set_calc(ws.cell(row=37, column=20), "=SUM(T32:T36)", FMT_DEC, bold=True, total=True)
    _set_calc(ws.cell(row=37, column=21), "=SUM(U32:U36)", FMT_DEC, bold=True, total=True)

    # Section 3: Mode B Valuation KPIs (Rows 39..51)
    _style_section(ws, 39, "3. Mode B Valuation KPIs (All Formula-Driven)", 5)
    _style_table_headers(
        ws, 40, ["Valuation Metric", "Formula Output", "Formula Pattern", "Notes / Mode A Contrast"]
    )

    mb_kpis = [
        (
            "Net Present Value (NPV)",
            "=NPV(B26,O32:O36)+O31",
            FMT_INR,
            "Formula: NPV(rate, Y1:Y5) + Y0",
            "Substantially tighter than Mode A due to tax, delay & NWC",
        ),
        (
            "Internal Rate of Return (IRR)",
            "=IRR(O31:O36)",
            FMT_PCT_PRECISE,
            "Formula: IRR(Y0:Y5)",
            "Modest spread above 12.00% hurdle rate",
        ),
        (
            "Modified IRR (MIRR)",
            "=MIRR(O31:O36,B26,B26)",
            FMT_PCT_PRECISE,
            "Formula: MIRR(Y0:Y5, r, r)",
            "Assumes interim FCFs reinvest at 12.00%",
        ),
        (
            "PV of Future Inflows (Years 1–5)",
            "=NPV(B26,O32:O36)",
            FMT_INR,
            "Formula: NPV(rate, Y1:Y5)",
            "Present value of post-tax unlevered FCFs",
        ),
        (
            "Profitability Index (PI)",
            "=B44/ABS(O31)",
            FMT_DEC,
            "Formula: PV(Y1:Y5) / |Y0|",
            "Includes initial working capital in |Y0| outflow",
        ),
        (
            "Simple Payback Period (Years)",
            '=IF(R36<0,"Unrecovered",SUM(T32:T36))',
            FMT_DEC,
            "Cum FCF crossing",
            "Longer payback due to 3-mo delay & tax",
        ),
        (
            "Discounted Payback Period (Years)",
            '=IF(S36<0,"Unrecovered",SUM(U32:U36))',
            FMT_DEC,
            "Cum PV crossing",
            "Nearly consumes full 5-year evaluation horizon",
        ),
        (
            "Total Accounting ROI (%)",
            "=(SUM(O32:O36)-ABS(O31))/ABS(O31)",
            FMT_PCT,
            "Formula: (Sum(Y1:Y5)-|Y0|)/|Y0|",
            "Undiscounted net FCF return on Year 0 capital",
        ),
        (
            "Annualized ROI (%)",
            "=B48/B27",
            FMT_PCT,
            "Formula: Total_ROI / Horizon",
            "Simple annual average",
        ),
        (
            "Decision Verdict",
            '=IF(B41>0,"CONDITIONAL / APPROVE (Monitor Delay & Realization)","REJECT")',
            None,
            "NPV > 0 check",
            "Positive NPV but tight margin of safety",
        ),
    ]
    # B41=NPV, B42=IRR, B43=MIRR, B44=PV_Inflows, B45=PI, B46=SimplePB, B47=DiscPB, B50=Verdict
    for idx, (label, formula, fmt, pat, note) in enumerate(mb_kpis, start=41):
        alt = idx % 2 == 1
        _set_calc(ws.cell(row=idx, column=1), label, bold=(idx in (41, 42, 45, 50)), alt=alt)
        c_v = ws.cell(row=idx, column=2)
        _set_calc(c_v, formula, fmt, bold=(idx in (41, 42, 45, 50)), alt=alt)
        if idx == 50:
            c_v.fill = FILL_WARN
            c_v.font = FONT_WARN
        ws.cell(row=idx, column=3, value=pat).font = FONT_NOTE
        ws.cell(row=idx, column=3).border = BORDER_DATA
        ws.merge_cells(start_row=idx, start_column=4, end_row=idx, end_column=5)
        ws.cell(row=idx, column=4, value=note).font = FONT_NOTE
        ws.cell(row=idx, column=4).border = BORDER_DATA
        ws.cell(row=idx, column=5).border = BORDER_DATA

    _auto_fit_columns(ws)
    ws.column_dimensions["A"].width = 44
    ws.column_dimensions["B"].width = 20
    return ws


def _build_wacc_sheet(wb: Workbook, assumptions: dict[str, Any]) -> Any:
    ws = wb.create_sheet("WACC_Cost_of_Capital")
    _style_banner(
        ws,
        "Cost of Capital (CAPM + WACC) Reference Model",
        "Hypothetical Financial Services Org | Derives hurdle rate from CAPM & target structure",
        max_col=5,
    )

    w = assumptions["wacc_reference"]
    _style_section(ws, 4, "1. Capital Asset Pricing Model (CAPM) & Capital Structure Inputs", 5)
    _style_table_headers(ws, 5, ["Parameter", "Value", "Unit", "Classification", "Rationale"])

    w_rows = [
        (
            "Risk-Free Rate (Rf)",
            float(w["risk_free_rate"]),
            FMT_PCT,
            "Editable Input",
            "Indicative 10-year sovereign bond yield benchmark",
        ),
        (
            "Equity Beta (β)",
            float(w["beta"]),
            FMT_DEC_2,
            "Editable Input",
            "Financial-services technology & operations equity beta",
        ),
        (
            "Equity Risk Premium (ERP)",
            float(w["equity_risk_premium"]),
            FMT_PCT,
            "Editable Input",
            "Long-horizon India market equity risk premium",
        ),
        (
            "Size / Project Execution Premium",
            float(w["size_or_specific_premium"]),
            FMT_PCT,
            "Editable Input",
            "Modest operational automation execution premium",
        ),
        (
            "Pre-Tax Cost of Debt (Kd)",
            float(w["pre_tax_cost_of_debt"]),
            FMT_PCT,
            "Editable Input",
            "Marginal corporate borrowing cost",
        ),
        (
            "Marginal Corporate Tax Rate (T)",
            float(w["tax_rate"]),
            FMT_PCT,
            "Editable Input",
            "Statutory 25% interest tax shield",
        ),
        (
            "Target Equity Weight (E/V)",
            float(w["equity_weight"]),
            FMT_PCT,
            "Editable Input",
            "75% equity financing weight",
        ),
        (
            "Target Debt Weight (D/V)",
            "=1-B12",
            FMT_PCT,
            "Calculated Formula",
            "Complementary 25% debt weight (E/V + D/V = 100%)",
        ),
        (
            "Project-Specific Risk Adjustment",
            float(w["project_risk_adjustment"]),
            FMT_PCT,
            "Editable Input",
            "Additional risk buffer (0.00% baseline)",
        ),
    ]
    # B6=Rf, B7=Beta, B8=ERP, B9=Specific, B10=Kd, B11=Tax, B12=We, B13=Wd, B14=ProjAdj
    for idx, (lbl, val, fmt, cls_txt, note) in enumerate(w_rows, start=6):
        ws.cell(row=idx, column=1, value=lbl).font = FONT_CALC
        ws.cell(row=idx, column=1).border = BORDER_DATA
        c_v = ws.cell(row=idx, column=2)
        if cls_txt == "Editable Input":
            _set_input(c_v, val, fmt)
        else:
            _set_calc(c_v, val, fmt)
        c_u = ws.cell(row=idx, column=3, value="Ratio" if fmt == FMT_DEC_2 else "%")
        c_u.font = FONT_NOTE
        c_u.border = BORDER_DATA
        c_u.alignment = Alignment(horizontal="center", vertical="center")
        c_c = ws.cell(row=idx, column=4, value=cls_txt)
        c_c.font = FONT_INPUT if cls_txt == "Editable Input" else FONT_NOTE
        c_c.border = BORDER_DATA
        c_n = ws.cell(row=idx, column=5, value=note)
        c_n.font = FONT_NOTE
        c_n.border = BORDER_DATA

    _style_section(ws, 16, "2. Calculated Cost of Capital & Recommended Hurdle Rate", 5)
    _style_table_headers(
        ws,
        17,
        ["Output Metric", "Formula Output", "Formula Expression", "Validation", "Interpretation"],
    )

    out_rows = [
        (
            "CAPM Cost of Equity (Ke)",
            "=B6+B7*B8+B9",
            FMT_PCT_PRECISE,
            "Formula: Rf + Beta*ERP + Specific",
            "Verified CAPM",
            "Required return to equity holders",
        ),
        (
            "After-Tax Cost of Debt (Kd_at)",
            "=B10*(1-B11)",
            FMT_PCT_PRECISE,
            "Formula: Kd * (1 - Tax)",
            "Tax Shield Applied",
            "Net debt cost after 25% corporate tax shield",
        ),
        (
            "Capital Weight Sum Check",
            "=B12+B13",
            FMT_PCT,
            "Formula: E/V + D/V",
            '=IF(ABS(B20-1)<0.0001,"VALID (100%)","ERROR")',
            "Weights must sum exactly to 100.00%",
        ),
        (
            "Weighted Average Cost of Capital (WACC)",
            "=B12*B18+B13*B19",
            FMT_PCT_PRECISE,
            "Formula: We*Ke + Wd*Kd_at",
            "Baseline WACC",
            "Supports canonical 12.00% benchmark hurdle rate",
        ),
        (
            "Recommended Project Hurdle Rate",
            "=B21+B14",
            FMT_PCT_PRECISE,
            "Formula: WACC + Risk_Adj",
            "Active Hurdle",
            "Compare against Mode A (15.24% IRR) & Mode B (13.17% IRR)",
        ),
    ]
    # B18=Ke, B19=Kd_at, B20=WeightSum, B21=WACC, B22=RecHurdle
    for idx, (lbl, formula, fmt, expr, val_check, interp) in enumerate(out_rows, start=18):
        alt = idx % 2 == 1
        _set_calc(ws.cell(row=idx, column=1), lbl, bold=(idx in (21, 22)), alt=alt)
        _set_calc(ws.cell(row=idx, column=2), formula, fmt, bold=(idx in (21, 22)), alt=alt)
        ws.cell(row=idx, column=3, value=expr).font = FONT_NOTE
        ws.cell(row=idx, column=3).border = BORDER_DATA
        c_chk = ws.cell(row=idx, column=4)
        _set_calc(c_chk, val_check, alt=alt)
        ws.cell(row=idx, column=5, value=interp).font = FONT_NOTE
        ws.cell(row=idx, column=5).border = BORDER_DATA

    _auto_fit_columns(ws)
    ws.column_dimensions["A"].width = 40
    return ws


def _build_scenarios_sheet(wb: Workbook) -> Any:
    ws = wb.create_sheet("Scenarios_Analysis")
    _style_banner(
        ws,
        "Scenario Analysis — Canonical Simplified Benchmark (Hypothetical)",
        "Probability-Weighted Expected NPV E[NPV], Standard Deviation & Scenario Cash Flows",
        max_col=12,
    )

    with SCENARIOS_CSV.open("r", encoding="utf-8") as f:
        scenarios = list(csv.DictReader(f))

    _style_section(ws, 4, "1. Scenario Assumptions & Formula-Driven Valuation Table", 12)
    headers = [
        "Scenario",
        "Probability",
        "Gross Savings",
        "Opex",
        "Initial Outlay",
        "Discount Rate",
        "Residual",
        "Net CF (Y1–Y5)",
        "NPV",
        "IRR",
        "MIRR",
        "Prob × (NPV - E[NPV])²",
    ]
    _style_table_headers(ws, 5, headers)

    # Cash flow schedules at rows 16..21 (Col C=Pessimistic, D=Base, E=Optimistic)
    # Columns for each scenario at rows 16..21:
    # Col B = Period (0..5), Col C = Pessimistic CF, Col D = Base CF, Col E = Optimistic CF!
    _style_section(ws, 15, "2. Scenario Cash Flow Schedules (Year 0..5)", 6)
    _style_table_headers(
        ws,
        16,
        [
            "Period",
            "Label",
            "Pessimistic Net CF",
            "Base Net CF",
            "Optimistic Net CF",
            "Expected CF",
        ],
    )

    for p in range(6):
        r_cf = 17 + p
        alt = p % 2 == 1
        _set_calc(ws.cell(row=r_cf, column=1), p, FMT_INT, alt=alt)
        ws.cell(row=r_cf, column=1).alignment = Alignment(horizontal="center", vertical="center")
        _set_calc(ws.cell(row=r_cf, column=2), f"Year {p}", alt=alt)
        for s_idx in range(3):
            scen_row = 6 + s_idx
            col = 3 + s_idx
            if p == 0:
                _set_calc(ws.cell(row=r_cf, column=col), f"=-E{scen_row}", FMT_INR, alt=alt)
            elif p == 5:
                _set_calc(
                    ws.cell(row=r_cf, column=col), f"=H{scen_row}+G{scen_row}", FMT_INR, alt=alt
                )
            else:
                _set_calc(ws.cell(row=r_cf, column=col), f"=H{scen_row}", FMT_INR, alt=alt)
        _set_calc(
            ws.cell(row=r_cf, column=6),
            f"=B6*C{r_cf}+B7*D{r_cf}+B8*E{r_cf}",
            FMT_INR,
            bold=True,
            alt=alt,
        )

    for s_idx, row in enumerate(scenarios):
        r = 6 + s_idx
        cf_col_ltr = get_column_letter(3 + s_idx)  # C, D, E
        alt = s_idx % 2 == 1
        _set_calc(ws.cell(row=r, column=1), row["scenario_name"], bold=True, alt=alt)
        _set_input(ws.cell(row=r, column=2), float(row["probability"]), FMT_PCT)
        _set_input(ws.cell(row=r, column=3), float(row["annual_gross_savings"]), FMT_INR)
        _set_input(ws.cell(row=r, column=4), float(row["annual_operating_cost"]), FMT_INR)
        _set_input(ws.cell(row=r, column=5), float(row["initial_outlay"]), FMT_INR)
        _set_input(ws.cell(row=r, column=6), float(row["discount_rate"]), FMT_PCT)
        _set_input(ws.cell(row=r, column=7), float(row["residual_value"]), FMT_INR)
        _set_calc(ws.cell(row=r, column=8), f"=C{r}-D{r}", FMT_INR, alt=alt)
        _set_calc(
            ws.cell(row=r, column=9),
            f"=NPV(F{r},{cf_col_ltr}18:{cf_col_ltr}22)+{cf_col_ltr}17",
            FMT_INR,
            bold=True,
            alt=alt,
        )
        _set_calc(
            ws.cell(row=r, column=10),
            f"=IRR({cf_col_ltr}17:{cf_col_ltr}22)",
            FMT_PCT_PRECISE,
            alt=alt,
        )
        _set_calc(
            ws.cell(row=r, column=11),
            f"=MIRR({cf_col_ltr}17:{cf_col_ltr}22,F{r},F{r})",
            FMT_PCT_PRECISE,
            alt=alt,
        )
        _set_calc(ws.cell(row=r, column=12), f"=B{r}*((I{r}-$B$10)^2)", FMT_DEC_2, alt=alt)

    # Summary rows 9..13
    _set_calc(ws.cell(row=9, column=1), "Probability Sum Check", bold=True, total=True)
    _set_calc(ws.cell(row=9, column=2), "=SUM(B6:B8)", FMT_PCT, bold=True, total=True)
    _set_calc(
        ws.cell(row=9, column=3),
        '=IF(ABS(B9-1)<0.0001,"VALID (100%)","CHECK SUM")',
        bold=True,
        total=True,
    )
    for c in range(4, 13):
        _set_calc(ws.cell(row=9, column=c), "", total=True)

    _set_calc(ws.cell(row=10, column=1), "Expected NPV (E[NPV])", bold=True)
    _set_calc(ws.cell(row=10, column=2), "=SUMPRODUCT(B6:B8,I6:I8)", FMT_INR, bold=True)

    _set_calc(ws.cell(row=11, column=1), "NPV Variance (σ²)", bold=False)
    _set_calc(ws.cell(row=11, column=2), "=SUM(L6:L8)", FMT_DEC_2)

    _set_calc(ws.cell(row=12, column=1), "NPV Standard Deviation (σ)", bold=True)
    _set_calc(ws.cell(row=12, column=2), "=SQRT(B11)", FMT_INR, bold=True)

    _set_calc(ws.cell(row=13, column=1), "Coefficient of Variation (σ / |E[NPV]|)", bold=False)
    _set_calc(ws.cell(row=13, column=2), "=B12/ABS(B10)", FMT_DEC)

    chart = BarChart()
    chart.type = "col"
    chart.style = 10
    chart.title = "Scenario NPV Comparison (INR)"
    chart.y_axis.title = "NPV (INR)"
    data = Reference(ws, min_col=9, max_col=9, min_row=5, max_row=8)
    cats = Reference(ws, min_col=1, min_row=6, max_row=8)
    chart.add_data(data, titles_from_data=True)
    chart.set_categories(cats)
    chart.width = 16
    chart.height = 9
    ws.add_chart(chart, "H15")

    _auto_fit_columns(ws)
    ws.column_dimensions["A"].width = 34
    return ws


def _build_sensitivity_sheet(wb: Workbook) -> Any:
    ws = wb.create_sheet("Sensitivity_Grid")
    _style_banner(
        ws,
        "Sensitivity & Break-Even Analysis — Mode A Direct Benchmark",
        "1-Way Tornado (±20% / ±30%) & Live 2-Way NPV Heatmap (Gross Savings vs Discount Rate)",
        max_col=13,
    )

    # Section 1: 1-Way Tornado Summary (Rows 4..9)
    _style_section(ws, 4, "1. One-Way Tornado Sensitivity (±20% Around Base Benchmark)", 7)
    _style_table_headers(
        ws,
        5,
        [
            "Driver Variable",
            "Low Input (-20%)",
            "Base Input",
            "High Input (+20%)",
            "Low NPV",
            "High NPV",
            "Abs NPV Swing",
        ],
    )

    tornado_specs = [
        (
            "Annual Gross Savings",
            "='Base_Case_Model'!B8*0.8",
            "='Base_Case_Model'!B8",
            "='Base_Case_Model'!B8*1.2",
            "=-'Base_Case_Model'!$B$6+(B6-'Base_Case_Model'!$B$9)*(1-(1+'Base_Case_Model'!$B$11)^(-'Base_Case_Model'!$B$7))/'Base_Case_Model'!$B$11+'Base_Case_Model'!$B$10/(1+'Base_Case_Model'!$B$11)^'Base_Case_Model'!$B$7",
            "=-'Base_Case_Model'!$B$6+(D6-'Base_Case_Model'!$B$9)*(1-(1+'Base_Case_Model'!$B$11)^(-'Base_Case_Model'!$B$7))/'Base_Case_Model'!$B$11+'Base_Case_Model'!$B$10/(1+'Base_Case_Model'!$B$11)^'Base_Case_Model'!$B$7",
            FMT_INR,
        ),
        (
            "Initial Capital Outlay",
            "='Base_Case_Model'!B6*0.8",
            "='Base_Case_Model'!B6",
            "='Base_Case_Model'!B6*1.2",
            "=-B7+('Base_Case_Model'!$B$8-'Base_Case_Model'!$B$9)*(1-(1+'Base_Case_Model'!$B$11)^(-'Base_Case_Model'!$B$7))/'Base_Case_Model'!$B$11+'Base_Case_Model'!$B$10/(1+'Base_Case_Model'!$B$11)^'Base_Case_Model'!$B$7",
            "=-D7+('Base_Case_Model'!$B$8-'Base_Case_Model'!$B$9)*(1-(1+'Base_Case_Model'!$B$11)^(-'Base_Case_Model'!$B$7))/'Base_Case_Model'!$B$11+'Base_Case_Model'!$B$10/(1+'Base_Case_Model'!$B$11)^'Base_Case_Model'!$B$7",
            FMT_INR,
        ),
        (
            "Discount / Hurdle Rate",
            "='Base_Case_Model'!B11*0.8",
            "='Base_Case_Model'!B11",
            "='Base_Case_Model'!B11*1.2",
            "=-'Base_Case_Model'!$B$6+('Base_Case_Model'!$B$8-'Base_Case_Model'!$B$9)*(1-(1+B8)^(-'Base_Case_Model'!$B$7))/B8+'Base_Case_Model'!$B$10/(1+B8)^'Base_Case_Model'!$B$7",
            "=-'Base_Case_Model'!$B$6+('Base_Case_Model'!$B$8-'Base_Case_Model'!$B$9)*(1-(1+D8)^(-'Base_Case_Model'!$B$7))/D8+'Base_Case_Model'!$B$10/(1+D8)^'Base_Case_Model'!$B$7",
            FMT_PCT,
        ),
        (
            "Annual Operating Cost",
            "='Base_Case_Model'!B9*0.8",
            "='Base_Case_Model'!B9",
            "='Base_Case_Model'!B9*1.2",
            "=-'Base_Case_Model'!$B$6+('Base_Case_Model'!$B$8-B9)*(1-(1+'Base_Case_Model'!$B$11)^(-'Base_Case_Model'!$B$7))/'Base_Case_Model'!$B$11+'Base_Case_Model'!$B$10/(1+'Base_Case_Model'!$B$11)^'Base_Case_Model'!$B$7",
            "=-'Base_Case_Model'!$B$6+('Base_Case_Model'!$B$8-D9)*(1-(1+'Base_Case_Model'!$B$11)^(-'Base_Case_Model'!$B$7))/'Base_Case_Model'!$B$11+'Base_Case_Model'!$B$10/(1+'Base_Case_Model'!$B$11)^'Base_Case_Model'!$B$7",
            FMT_INR,
        ),
    ]
    for idx, (lbl, f_low, f_base, f_high, f_npv_low, f_npv_high, in_fmt) in enumerate(
        tornado_specs, start=6
    ):
        alt = idx % 2 == 1
        _set_calc(ws.cell(row=idx, column=1), lbl, bold=True, alt=alt)
        _set_calc(ws.cell(row=idx, column=2), f_low, in_fmt, link=True, alt=alt)
        _set_calc(ws.cell(row=idx, column=3), f_base, in_fmt, link=True, alt=alt)
        _set_calc(ws.cell(row=idx, column=4), f_high, in_fmt, link=True, alt=alt)
        _set_calc(ws.cell(row=idx, column=5), f_npv_low, FMT_INR, alt=alt)
        _set_calc(ws.cell(row=idx, column=6), f_npv_high, FMT_INR, alt=alt)
        _set_calc(ws.cell(row=idx, column=7), f"=ABS(F{idx}-E{idx})", FMT_INR, bold=True, alt=alt)

    # Section 2: 2-Way Sensitivity Matrix (Rows 12..24, Cols A..L)
    _style_section(
        ws,
        12,
        "2. Two-Way NPV Sensitivity Matrix: Annual Gross Savings (Rows) vs Discount Rate (Columns)",
        12,
    )
    ws.cell(row=13, column=1, value="Gross Savings \\ Rate").font = FONT_TH
    ws.cell(row=13, column=1).fill = FILL_TH
    ws.cell(row=13, column=1).border = BORDER_HDR
    ws.cell(row=13, column=1).alignment = Alignment(horizontal="center", vertical="center")

    rates = [0.08 + 0.01 * i for i in range(11)]  # 8%..18% -> Cols B..L (cols 2..12)
    for j, r_val in enumerate(rates):
        c = ws.cell(row=13, column=2 + j)
        _set_input(c, round(r_val, 4), FMT_PCT)
        c.font = Font(name="Calibri", size=10, bold=True, color=INPUT_FONT)
        c.alignment = Alignment(horizontal="center", vertical="center")

    savings_vals = [650000.0 + 50000.0 * i for i in range(11)]  # 6.5L..11.5L -> Rows 14..24
    for i, s_val in enumerate(savings_vals):
        r = 14 + i
        c_sav = ws.cell(row=r, column=1)
        _set_input(c_sav, s_val, FMT_INR_INT)
        c_sav.font = Font(name="Calibri", size=10, bold=True, color=INPUT_FONT)
        for j in range(11):
            col_idx = 2 + j
            col_ltr = get_column_letter(col_idx)
            formula = (
                f"=-'Base_Case_Model'!$B$6"
                f"+($A{r}-'Base_Case_Model'!$B$9)*(1-(1+{col_ltr}$13)^(-'Base_Case_Model'!$B$7))/{col_ltr}$13"
                f"+'Base_Case_Model'!$B$10/(1+{col_ltr}$13)^'Base_Case_Model'!$B$7"
            )
            cell = ws.cell(row=r, column=col_idx)
            is_base = i == 5 and j == 4  # 9,00,000 savings x 12% rate
            _set_calc(cell, formula, FMT_INR_INT, bold=is_base)

    # Conditional formatting for positive vs negative NPV regions
    ws.conditional_formatting.add(
        "B14:L24",
        CellIsRule(
            operator="greaterThan",
            formula=["0"],
            stopIfTrue=True,
            fill=FILL_OK,
            font=Font(color=OK_FONT),
        ),
    )
    ws.conditional_formatting.add(
        "B14:L24",
        CellIsRule(
            operator="lessThan",
            formula=["0"],
            stopIfTrue=True,
            fill=FILL_ERR,
            font=Font(color=ERR_FONT),
        ),
    )

    _auto_fit_columns(ws)
    ws.column_dimensions["A"].width = 26
    return ws


def _build_irr_lab_sheet(wb: Workbook) -> Any:
    ws = wb.create_sheet("IRR_Limitations_Lab")
    _style_banner(
        ws,
        "IRR Limitations Laboratory — All 7 Canonical Academic Cases",
        "Multiple IRRs (guess sensitivity), No Real Root, Scale Disparity, Crossover, "
        "Reinvestment Bias, Neg IRR & Ranking Conflict",
        max_col=15,
    )

    with IRR_LAB_CSV.open("r", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    _style_section(
        ws,
        4,
        "1. All 7 IRR Limitation Cases with Live Excel =IRR(), =MIRR(), and =NPV() Formulas",
        15,
    )
    headers = [
        "Case ID",
        "Option / Stream",
        "Hurdle Rate",
        "Year 0",
        "Year 1",
        "Year 2",
        "Year 3",
        "Year 4",
        "Year 5",
        "NPV (=NPV+Y0)",
        "IRR (Default Guess)",
        "IRR (Guess 25%)",
        "MIRR",
        "Expected Status",
        "Academic Note",
    ]
    _style_table_headers(ws, 5, headers)

    # Rows 6..15 hold the 10 rows from irr_limitation_cases.csv
    for idx, row in enumerate(rows, start=6):
        alt = idx % 2 == 1
        _set_calc(ws.cell(row=idx, column=1), row["case_id"], bold=True, alt=alt)
        _set_calc(ws.cell(row=idx, column=2), row["option_label"], alt=alt)
        _set_input(ws.cell(row=idx, column=3), float(row["discount_rate"]), FMT_PCT)

        cfs = [float(row[f"cf_{p}"]) if row[f"cf_{p}"] != "" else None for p in range(6)]
        last_non_empty_col = 4
        for p, val in enumerate(cfs):
            c_idx = 4 + p
            cell = ws.cell(row=idx, column=c_idx)
            if val is not None:
                _set_input(cell, val, FMT_INR)
                last_non_empty_col = c_idx
            else:
                _set_calc(cell, "", alt=alt)

        end_ltr = get_column_letter(last_non_empty_col)
        # NPV formula: Year 0 is D{idx}, Years 1..k are E{idx}:{end_ltr}{idx}
        _set_calc(
            ws.cell(row=idx, column=10),
            f"=NPV(C{idx},E{idx}:{end_ltr}{idx})+D{idx}",
            FMT_INR,
            bold=True,
            alt=alt,
        )
        # IRR default guess (or 0.05 for multiple_roots so we show 10% vs 25% guess -> 20%)
        if row["case_id"] == "multiple_roots":
            _set_calc(
                ws.cell(row=idx, column=11),
                f"=IRR(D{idx}:{end_ltr}{idx},0.05)",
                FMT_PCT_PRECISE,
                bold=True,
                alt=alt,
            )
            _set_calc(
                ws.cell(row=idx, column=12),
                f"=IRR(D{idx}:{end_ltr}{idx},0.25)",
                FMT_PCT_PRECISE,
                bold=True,
                alt=alt,
            )
        elif row["case_id"] == "no_real_irr":
            _set_calc(
                ws.cell(row=idx, column=11),
                f'=IFERROR(IRR(D{idx}:{end_ltr}{idx}),"No Real Root (#NUM!)")',
                None,
                bold=True,
                alt=alt,
            )
            _set_calc(
                ws.cell(row=idx, column=12),
                f'=IFERROR(IRR(D{idx}:{end_ltr}{idx},0.25),"No Real Root (#NUM!)")',
                None,
                alt=alt,
            )
        else:
            _set_calc(
                ws.cell(row=idx, column=11),
                f'=IFERROR(IRR(D{idx}:{end_ltr}{idx}),"N/A")',
                FMT_PCT_PRECISE,
                alt=alt,
            )
            _set_calc(
                ws.cell(row=idx, column=12),
                f'=IFERROR(IRR(D{idx}:{end_ltr}{idx},0.25),"N/A")',
                FMT_PCT_PRECISE,
                alt=alt,
            )

        _set_calc(
            ws.cell(row=idx, column=13),
            f'=IFERROR(MIRR(D{idx}:{end_ltr}{idx},C{idx},C{idx}),"No Neg/Pos Pair")',
            FMT_PCT_PRECISE,
            alt=alt,
        )
        _set_calc(ws.cell(row=idx, column=14), row["expected_irr_status"], alt=alt)
        ws.cell(row=idx, column=15, value=row["notes"]).font = FONT_NOTE
        ws.cell(row=idx, column=15).border = BORDER_DATA

    # Section 2: Incremental Cash Flow (B - A) Resolution Table (Rows 19..23)
    _style_section(ws, 19, "2. Incremental Cash Flow (B - A) & Fisher Crossover Resolution", 15)
    _style_table_headers(ws, 20, headers)

    # Row mappings in section 1 (rows 6..16):
    # multiple_roots: row 6
    # no_real_irr: rows 7..8
    # scale_disparity: Option A = row 9, Option B = row 10 (2 periods: D, E)
    # timing_crossover: Option A = row 11, Option B = row 12 (4 periods: D..G)
    # reinvestment_assumption: row 13
    # negative_irr: row 14
    # npv_irr_ranking_conflict: Option A = row 15, Option B = row 16 (4 periods: D..G)
    inc_specs = [
        (
            "scale_disparity",
            "Incremental (Option B - Option A)",
            9,
            10,
            5,
            (
                "Incremental IRR (28.89%) > 10% hurdle confirms Option B creates "
                "+₹1,54,545.45 extra NPV"
            ),
        ),
        (
            "timing_crossover",
            "Incremental (Option B - Option A)",
            11,
            12,
            7,
            (
                "Incremental IRR = Fisher Crossover (~16.50%); below 16.50%, "
                "Option B has superior NPV"
            ),
        ),
        (
            "npv_irr_ranking_conflict",
            "Incremental (Option B - Option A)",
            15,
            16,
            7,
            "Incremental IRR (11.81%) > 10% hurdle -> Choose Option B",
        ),
    ]
    for idx, (cid, lbl, r_a, r_b, last_col, note) in enumerate(inc_specs, start=21):
        alt = idx % 2 == 1
        _set_calc(ws.cell(row=idx, column=1), cid, bold=True, alt=alt)
        _set_calc(ws.cell(row=idx, column=2), lbl, bold=True, alt=alt)
        _set_calc(ws.cell(row=idx, column=3), f"=C{r_b}", FMT_PCT, alt=alt)
        for c_idx in range(4, 10):
            ltr = get_column_letter(c_idx)
            if c_idx <= last_col:
                _set_calc(
                    ws.cell(row=idx, column=c_idx), f"={ltr}{r_b}-{ltr}{r_a}", FMT_INR, alt=alt
                )
            else:
                _set_calc(ws.cell(row=idx, column=c_idx), "", alt=alt)
        end_ltr = get_column_letter(last_col)
        _set_calc(
            ws.cell(row=idx, column=10),
            f"=NPV(C{idx},E{idx}:{end_ltr}{idx})+D{idx}",
            FMT_INR,
            bold=True,
            alt=alt,
        )
        _set_calc(
            ws.cell(row=idx, column=11),
            f"=IRR(D{idx}:{end_ltr}{idx})",
            FMT_PCT_PRECISE,
            bold=True,
            alt=alt,
        )
        _set_calc(
            ws.cell(row=idx, column=12),
            f"=IRR(D{idx}:{end_ltr}{idx},0.25)",
            FMT_PCT_PRECISE,
            alt=alt,
        )
        _set_calc(
            ws.cell(row=idx, column=13),
            f"=MIRR(D{idx}:{end_ltr}{idx},C{idx},C{idx})",
            FMT_PCT_PRECISE,
            alt=alt,
        )
        _set_calc(ws.cell(row=idx, column=14), "incremental_resolution", alt=alt)
        ws.cell(row=idx, column=15, value=note).font = FONT_NOTE
        ws.cell(row=idx, column=15).border = BORDER_DATA

    # Multiple IRR Caution Box
    ws.merge_cells("A25:O26")
    warn = ws["A25"]
    warn.value = (
        "EXCEL IRR MULTI-ROOT PITFALL: On row 6 ([-100, +230, -132]), =IRR(D6:F6, 0.05) returns "
        "10.000000% while =IRR(D6:F6, 0.25) returns 20.000000%. Excel's =IRR() silently converges "
        "to whichever root lies nearest the guess! CapitalLens detects all roots across (-1, +inf) "
        "and sets IRR = null whenever multiple roots exist."
    )
    warn.font = FONT_WARN
    warn.fill = FILL_WARN
    warn.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True, indent=1)
    for r in (25, 26):
        for c in range(1, 16):
            ws.cell(row=r, column=c).fill = FILL_WARN
            ws.cell(row=r, column=c).border = BORDER_DATA

    _auto_fit_columns(ws)
    ws.column_dimensions["O"].width = 48
    return ws


def _build_executive_summary_sheet(wb: Workbook) -> Any:
    ws = wb.create_sheet("Executive_Summary", index=0)
    _style_banner(
        ws,
        "CapitalLens — Reference Capital Budgeting Financial Model",
        "MAHE MBA Finance (MBO649 Track 2B) | Sweta Kumari | "
        "Pricing Operations Automation (Hypothetical Case Study)",
        max_col=6,
    )

    # Hypothetical Disclaimer Banner
    ws.merge_cells("A4:F5")
    disc = ws["A4"]
    disc.value = (
        "HYPOTHETICAL CASE STUDY NOTICE: All schedules, assumptions, and outputs evaluate a "
        "hypothetical financial services organization's pricing operations automation initiative. "
        "No real-world confidential corporate or HSBC dataset is claimed or used."
    )
    disc.font = FONT_WARN
    disc.fill = FILL_WARN
    disc.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True, indent=1)
    for r in (4, 5):
        for c in range(1, 7):
            ws.cell(row=r, column=c).fill = FILL_WARN
            ws.cell(row=r, column=c).border = BORDER_DATA

    # Color Legend
    _style_section(ws, 7, "1. Financial Modeling Color & Formatting Legend", 6)
    _style_table_headers(ws, 8, ["Style Sample", "Meaning", "Rule", "Scope", "Notes", "Format"])
    legend_rows = [
        (
            "Editable Input",
            "Blue font (#003399) on soft blue fill",
            "Safe for user sensitivity testing",
            "Assumptions cells",
            "Updates propagate automatically",
            "INR / %",
        ),
        (
            "Calculated Formula",
            "Black font (#111827)",
            "Never overwrite manually",
            "Schedules & KPIs",
            "Uses Excel native formulas",
            "INR / %",
        ),
        (
            "Cross-Sheet Link",
            "Green font (#065F46)",
            "Links values across tabs",
            "Summary & Sensitivity",
            "Maintains single source of truth",
            "Linked",
        ),
        (
            "Warning / Pitfall",
            "Amber fill (#FEF3C7)",
            "Highlights NPV/IRR pitfalls",
            "Warnings & Multi-Root",
            "Read before interpreting IRR",
            "Alert",
        ),
    ]
    for idx, (sample, meaning, rule, scope, notes, fmt) in enumerate(legend_rows, start=9):
        c1 = ws.cell(row=idx, column=1, value=sample)
        c1.border = BORDER_DATA
        if sample == "Editable Input":
            c1.font = FONT_INPUT
            c1.fill = FILL_INPUT
        elif sample == "Cross-Sheet Link":
            c1.font = FONT_LINK_BOLD
            c1.fill = FILL_CALC
        elif sample == "Warning / Pitfall":
            c1.font = FONT_WARN
            c1.fill = FILL_WARN
        else:
            c1.font = FONT_CALC_BOLD
            c1.fill = FILL_CALC
        for c_i, txt in enumerate([meaning, rule, scope, notes, fmt], start=2):
            c = ws.cell(row=idx, column=c_i, value=txt)
            c.font = FONT_NOTE
            c.border = BORDER_DATA

    # Executive Comparison Table (Cross-Sheet Linked Formulas)
    _style_section(
        ws, 14, "2. Executive Valuation Summary — Simplified Benchmark vs Detailed Mode B", 6
    )
    _style_table_headers(
        ws,
        15,
        [
            "Metric",
            "Mode A: Simplified Benchmark",
            "Mode B: Detailed FCF Model",
            "Benchmark Rule / Hurdle",
            "Scenario Expected NPV",
            "Notes",
        ],
    )

    summary_rows = [
        (
            "Initial Year 0 Cash Outflow",
            "='Base_Case_Model'!F18",
            "='Detailed_ModeB_FCF'!O31",
            "Outlay (Negative Y0)",
            "='Scenarios_Analysis'!E6*-1",
            "Mode B includes ₹50,000 initial NWC float",
            FMT_INR,
        ),
        (
            "Discount / Hurdle Rate",
            "='Base_Case_Model'!B11",
            "='Detailed_ModeB_FCF'!B26",
            "='WACC_Cost_of_Capital'!B22",
            "='Scenarios_Analysis'!F7",
            "12.00% hurdle vs 12.24% CAPM WACC",
            FMT_PCT,
        ),
        (
            "Net Present Value (NPV)",
            "='Base_Case_Model'!B28",
            "='Detailed_ModeB_FCF'!B41",
            "> ₹0.00",
            "='Scenarios_Analysis'!B10",
            "Mode A = ₹2,03,582.15; Mode B = ₹94,417.13",
            FMT_INR,
        ),
        (
            "Internal Rate of Return (IRR)",
            "='Base_Case_Model'!B29",
            "='Detailed_ModeB_FCF'!B42",
            "> 12.00%",
            "='Scenarios_Analysis'!J7",
            "Mode A = 15.238237%; Mode B = 13.171245%",
            FMT_PCT_PRECISE,
        ),
        (
            "Modified IRR (MIRR)",
            "='Base_Case_Model'!B30",
            "='Detailed_ModeB_FCF'!B43",
            "> 12.00%",
            "='Scenarios_Analysis'!K7",
            "Reinvestment assumed at 12.00% cost of capital",
            FMT_PCT_PRECISE,
        ),
        (
            "Profitability Index (PI)",
            "='Base_Case_Model'!B32",
            "='Detailed_ModeB_FCF'!B45",
            "> 1.0000",
            "N/A",
            "Wealth per rupee invested at Year 0",
            FMT_DEC,
        ),
        (
            "Simple Payback Period (Years)",
            "='Base_Case_Model'!B33",
            "='Detailed_ModeB_FCF'!B46",
            "<= 5.00 yrs",
            "N/A",
            "Mode A = 3.3333 yrs (3 yrs, 4 mos)",
            FMT_DEC,
        ),
        (
            "Discounted Payback Period (Years)",
            "='Base_Case_Model'!B34",
            "='Detailed_ModeB_FCF'!B47",
            "<= 5.00 yrs",
            "N/A",
            "Mode B recovers discounted outlay at yr 4.90",
            FMT_DEC,
        ),
        (
            "Total Accounting ROI (%)",
            "='Base_Case_Model'!B35",
            "='Detailed_ModeB_FCF'!B48",
            "> 0.00%",
            "N/A",
            "Undiscounted return over initial outlay",
            FMT_PCT,
        ),
        (
            "Break-Even Gross Savings (Mode A)",
            "='Base_Case_Model'!B38",
            "N/A",
            "< ₹9,00,000",
            "N/A",
            "Mode A break-even = ₹8,43,524.33/yr",
            FMT_INR,
        ),
        (
            "Decision Verdict",
            "='Base_Case_Model'!B39",
            "='Detailed_ModeB_FCF'!B50",
            "Explainable Rule",
            '=IF(B18>0,"VIABLE","UNVIABLE")',
            "Approve Mode A; monitor Mode B delay & realization",
            None,
        ),
    ]
    for idx, (metric, f_a, f_b, f_rule, f_scen, note, fmt) in enumerate(summary_rows, start=16):
        alt = idx % 2 == 1
        _set_calc(ws.cell(row=idx, column=1), metric, bold=(idx in (18, 19, 21, 26)), alt=alt)
        _set_calc(
            ws.cell(row=idx, column=2), f_a, fmt, bold=(idx in (18, 19, 26)), link=True, alt=alt
        )
        _set_calc(
            ws.cell(row=idx, column=3),
            f_b,
            fmt if f_b != "N/A" else None,
            bold=(idx in (18, 19, 26)),
            link=(f_b != "N/A"),
            alt=alt,
        )
        rule_fmt = FMT_PCT_PRECISE if idx == 17 else None
        _set_calc(
            ws.cell(row=idx, column=4), f_rule, rule_fmt, link=str(f_rule).startswith("="), alt=alt
        )
        scen_fmt = fmt if str(f_scen).startswith("=") else None
        _set_calc(
            ws.cell(row=idx, column=5), f_scen, scen_fmt, link=str(f_scen).startswith("="), alt=alt
        )
        ws.cell(row=idx, column=6, value=note).font = FONT_NOTE
        ws.cell(row=idx, column=6).border = BORDER_DATA

    # Excel NPV Pitfall & Host Recalc Disclosure
    ws.merge_cells("A28:F29")
    npv_warn = ws["A28"]
    npv_warn.value = (
        "EXCEL NPV CONVENTION WARNING: Excel's built-in =NPV(rate, range) discounts the first "
        "value by (1 + rate)^1. Every NPV formula in this workbook keeps Year 0 outside =NPV(): "
        "=NPV(rate, Year1:Year5) + Year0."
    )
    npv_warn.font = FONT_WARN
    npv_warn.fill = FILL_WARN
    npv_warn.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True, indent=1)
    for r in (28, 29):
        for c in range(1, 7):
            ws.cell(row=r, column=c).fill = FILL_WARN
            ws.cell(row=r, column=c).border = BORDER_DATA

    ws.merge_cells("A31:F32")
    audit_note = ws["A31"]
    audit_note.value = (
        "AUDIT & RECALCULATION DISCLOSURE: Generated programmatically via OpenPyXL with live "
        "formulas. Headless LibreOffice/Excel is not installed on the build host; all workbook "
        "formulas and numerical values were audited by scripts/audit_excel_model.py and verified "
        "against numpy_financial & CapitalLens financial engines."
    )
    audit_note.font = FONT_NOTE
    audit_note.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True, indent=1)
    for r in (31, 32):
        for c in range(1, 7):
            ws.cell(row=r, column=c).border = BORDER_DATA

    _auto_fit_columns(ws)
    ws.column_dimensions["A"].width = 36
    ws.column_dimensions["B"].width = 24
    ws.column_dimensions["C"].width = 24
    ws.column_dimensions["D"].width = 22
    ws.column_dimensions["E"].width = 22
    ws.column_dimensions["F"].width = 40
    return ws


def build_workbook(output_path: Path = OUTPUT_XLSX) -> Path:
    with ASSUMPTIONS_PATH.open("r", encoding="utf-8") as f:
        assumptions = json.load(f)

    wb = Workbook()
    # Remove default blank sheet after building named sheets
    default_ws = wb.active

    _build_base_case_sheet(wb, assumptions)
    _build_mode_b_sheet(wb, assumptions)
    _build_wacc_sheet(wb, assumptions)
    _build_scenarios_sheet(wb)
    _build_sensitivity_sheet(wb)
    _build_irr_lab_sheet(wb)
    _build_executive_summary_sheet(wb)

    if default_ws is not None and default_ws.title in wb.sheetnames:
        wb.remove(default_ws)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(output_path)
    return output_path


if __name__ == "__main__":
    out = build_workbook()
    print(f"Generated formula-driven workbook at: {out}")
