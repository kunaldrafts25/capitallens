"""Editable, formula-driven OpenPyXL Excel workbook exporter and template generator."""

from __future__ import annotations

from io import BytesIO
from typing import Any

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from app.core.security import sanitize_excel_text
from app.reporting.bundle import ProjectReportBundle
from app.reporting.formatting import excel_currency_format

# Visual color language: Input (blue), Assumption (slate), Calculated (emerald), Warning (amber)
_NAVY_FILL = PatternFill(start_color="0B132B", end_color="0B132B", fill_type="solid")
_TEAL_FILL = PatternFill(start_color="0F766E", end_color="0F766E", fill_type="solid")
_INPUT_FILL = PatternFill(start_color="EFF6FF", end_color="EFF6FF", fill_type="solid")
_ASSUMPTION_FILL = PatternFill(start_color="F8FAFC", end_color="F8FAFC", fill_type="solid")
_CALC_FILL = PatternFill(start_color="ECFDF5", end_color="ECFDF5", fill_type="solid")
_WARN_FILL = PatternFill(start_color="FFFBEB", end_color="FFFBEB", fill_type="solid")

_WHITE_BOLD = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
_TITLE_FONT = Font(name="Calibri", size=14, bold=True, color="FFFFFF")
_SECTION_FONT = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
_INPUT_FONT = Font(name="Calibri", size=10, bold=False, color="1D4ED8")
_ASSUMPTION_FONT = Font(name="Calibri", size=10, bold=False, color="0F172A")
_ASSUMPTION_BOLD = Font(name="Calibri", size=10, bold=True, color="0F172A")
_CALC_FONT = Font(name="Calibri", size=10, bold=True, color="065F46")
_WARN_FONT = Font(name="Calibri", size=10, bold=True, color="92400E")

_THIN_SIDE = Side(border_style="thin", color="CBD5E1")
_WARN_SIDE = Side(border_style="thin", color="F59E0B")
_GRID_BORDER = Border(left=_THIN_SIDE, right=_THIN_SIDE, top=_THIN_SIDE, bottom=_THIN_SIDE)
_WARN_BORDER = Border(left=_WARN_SIDE, right=_WARN_SIDE, top=_WARN_SIDE, bottom=_WARN_SIDE)

_PCT_FMT = "0.00%"
_PCT_FINE_FMT = "0.0000%"
_NUM_FMT = "#,##0.00"
_YEARS_FMT = "0.00"


def _style_banner(ws: Any, title: str, max_col: int = 8) -> None:
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=max_col)
    cell = ws.cell(row=1, column=1, value=sanitize_excel_text(title))
    cell.fill = _NAVY_FILL
    cell.font = _TITLE_FONT
    cell.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[1].height = 28


def _style_section_bar(ws: Any, row: int, title: str, max_col: int = 8) -> None:
    ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=max_col)
    cell = ws.cell(row=row, column=1, value=sanitize_excel_text(title))
    cell.fill = _TEAL_FILL
    cell.font = _SECTION_FONT
    cell.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[row].height = 22


def _apply_cell_style(
    cell: Any,
    *,
    kind: str,
    number_format: str | None = None,
    align: str = "left",
) -> None:
    if kind == "input":
        cell.fill = _INPUT_FILL
        cell.font = _INPUT_FONT
        cell.border = _GRID_BORDER
    elif kind == "calculated":
        cell.fill = _CALC_FILL
        cell.font = _CALC_FONT
        cell.border = _GRID_BORDER
    elif kind == "warning":
        cell.fill = _WARN_FILL
        cell.font = _WARN_FONT
        cell.border = _WARN_BORDER
    elif kind == "header":
        cell.fill = _NAVY_FILL
        cell.font = _WHITE_BOLD
        cell.border = _GRID_BORDER
    else:
        cell.fill = _ASSUMPTION_FILL
        cell.font = _ASSUMPTION_FONT
        cell.border = _GRID_BORDER

    if number_format:
        cell.number_format = number_format
    cell.alignment = Alignment(horizontal=align, vertical="center", wrap_text=True)


def _auto_fit_columns(ws: Any, min_width: int = 12, max_width: int = 44) -> None:
    for col in ws.columns:
        col_letter = get_column_letter(col[0].column)
        longest = min_width
        for cell in col:
            if cell.row == 1:
                continue
            val = str(cell.value or "")
            if val.startswith("="):
                longest = max(longest, 16)
            else:
                longest = max(longest, min(len(val) + 3, max_width))
        ws.column_dimensions[col_letter].width = max(min_width, min(longest, max_width))


def export_project_excel_bytes(bundle: ProjectReportBundle) -> bytes:
    """Build an editable, formula-driven OpenPyXL workbook for the project."""
    wb = openpyxl.Workbook()
    project = bundle.project
    assumptions = project.assumptions
    val = bundle.valuation
    curr_fmt = excel_currency_format(assumptions.currency)

    # ------------------------------------------------------------------
    # Sheet 1: Executive_Summary
    # ------------------------------------------------------------------
    ws_exec = wb.active
    ws_exec.title = "Executive_Summary"
    ws_exec.views.sheetView[0].showGridLines = True
    _style_banner(ws_exec, f"CapitalLens — Financial Appraisal Workbook: {project.name}", max_col=6)

    if project.is_hypothetical:
        ws_exec.merge_cells(start_row=2, start_column=1, end_row=2, end_column=6)
        warn_banner = ws_exec.cell(
            row=2,
            column=1,
            value=(
                "HYPOTHETICAL CASE STUDY NOTICE: Figures represent illustrative academic "
                "modeling for a hypothetical financial services organization (MAHE MBO649)."
            ),
        )
        _apply_cell_style(warn_banner, kind="warning")
        ws_exec.row_dimensions[2].height = 24

    # Color Legend
    _style_section_bar(ws_exec, 4, "Workbook Color & Formula Convention Legend", max_col=6)
    legend_rows = [
        ("Editable Input", "input", "Blue text / soft blue fill — safe to edit and test scenarios"),
        ("Assumption / Metadata", "assumption", "Slate fill — reference parameters and labels"),
        (
            "Calculated Output",
            "calculated",
            "Bold green/teal — live Excel formulas (=NPV, =IRR, =MIRR)",
        ),
        ("Warning / Limitation", "warning", "Amber highlight — Excel limitations or risk cautions"),
    ]
    for idx, (label, style_kind, desc) in enumerate(legend_rows, start=5):
        c1 = ws_exec.cell(row=idx, column=1, value=label)
        _apply_cell_style(c1, kind=style_kind)
        ws_exec.merge_cells(start_row=idx, start_column=2, end_row=idx, end_column=6)
        c2 = ws_exec.cell(row=idx, column=2, value=desc)
        _apply_cell_style(c2, kind="assumption")

    _style_section_bar(ws_exec, 10, "Project Identification & Export Metadata", max_col=6)
    meta_rows = [
        ("Project Name", project.name, "Project Code", project.code or "N/A"),
        ("Category", project.category, "Organization", project.organization_label),
        (
            "Cash Flow Mode",
            assumptions.mode,
            "Currency / Basis",
            f"{assumptions.currency} ({assumptions.price_basis})",
        ),
        (
            "Exported At (UTC)",
            bundle.exported_at.strftime("%Y-%m-%d %H:%M:%S UTC"),
            "App Version",
            f"CapitalLens v{bundle.app_version}",
        ),
    ]
    for offset, (k1, v1, k2, v2) in enumerate(meta_rows, start=11):
        _apply_cell_style(ws_exec.cell(row=offset, column=1, value=k1), kind="assumption")
        ws_exec.cell(row=offset, column=1).font = _ASSUMPTION_BOLD
        _apply_cell_style(
            ws_exec.cell(row=offset, column=2, value=sanitize_excel_text(str(v1))),
            kind="assumption",
        )
        _apply_cell_style(ws_exec.cell(row=offset, column=3, value=k2), kind="assumption")
        ws_exec.cell(row=offset, column=3).font = _ASSUMPTION_BOLD
        ws_exec.merge_cells(start_row=offset, start_column=4, end_row=offset, end_column=6)
        _apply_cell_style(
            ws_exec.cell(row=offset, column=4, value=sanitize_excel_text(str(v2))),
            kind="assumption",
        )

    # ------------------------------------------------------------------
    # Sheet 2: Assumptions_Inputs
    # ------------------------------------------------------------------
    ws_assump = wb.create_sheet(title="Assumptions_Inputs")
    _style_banner(ws_assump, f"Editable Project Assumptions — {project.name}", max_col=5)
    headers_assump = ["Parameter", "Key", "Value", "Format / Unit", "Notes"]
    for col_idx, text in enumerate(headers_assump, start=1):
        _apply_cell_style(ws_assump.cell(row=3, column=col_idx, value=text), kind="header")

    assump_rows: list[tuple[str, str, Any, str, str, str]] = [
        (
            "Cash Flow Mode",
            "mode",
            assumptions.mode,
            "text",
            "mode_a_direct or mode_b_detailed_fcf",
            "assumption",
        ),
        (
            "Currency",
            "currency",
            assumptions.currency,
            "text",
            "Display currency (no implicit FX conversion)",
            "assumption",
        ),
        (
            "Horizon (Years)",
            "horizon_years",
            assumptions.horizon_years,
            "0",
            "Evaluation period length (Year 1..N)",
            "input",
        ),
        (
            "Initial Outlay (Year 0)",
            "initial_outlay",
            assumptions.initial_outlay,
            curr_fmt,
            "Positive magnitude converted to -CF0",
            "input",
        ),
        (
            "One-Time Y0 Implementation Cost",
            "one_time_implementation_cost_y0",
            assumptions.one_time_implementation_cost_y0,
            curr_fmt,
            "Additional Year 0 implementation outflow",
            "input",
        ),
        (
            "Software License Cost (Y0 Breakdown)",
            "software_license_cost",
            assumptions.software_license_cost,
            curr_fmt,
            "Informational Y0 CapEx component",
            "input",
        ),
        (
            "Infrastructure Cost (Y0 Breakdown)",
            "infrastructure_cost",
            assumptions.infrastructure_cost,
            curr_fmt,
            "Informational Y0 CapEx component",
            "input",
        ),
        (
            "Implementation Cost (Y0 Breakdown)",
            "implementation_cost",
            assumptions.implementation_cost,
            curr_fmt,
            "Informational Y0 CapEx component",
            "input",
        ),
        (
            "Training Cost (Y0 Breakdown)",
            "training_cost",
            assumptions.training_cost,
            curr_fmt,
            "Informational Y0 CapEx component",
            "input",
        ),
        (
            "Nominal Discount / Hurdle Rate",
            "discount_rate",
            assumptions.discount_rate,
            _PCT_FMT,
            "Required return / hurdle rate (decimal)",
            "input",
        ),
        (
            "Effective Discount Rate (Formula)",
            "effective_discount_rate",
            None,
            _PCT_FINE_FMT,
            "Adjusted via Fisher equation if price_basis == 'real'",
            "calculated",
        ),
        (
            "MIRR Finance Rate",
            "finance_rate",
            assumptions.finance_rate
            if assumptions.finance_rate is not None
            else assumptions.discount_rate,
            _PCT_FMT,
            "Rate applied to negative cash flows in MIRR",
            "input",
        ),
        (
            "MIRR Reinvestment Rate",
            "reinvestment_rate",
            assumptions.reinvestment_rate
            if assumptions.reinvestment_rate is not None
            else assumptions.discount_rate,
            _PCT_FMT,
            "Rate applied to positive inflows in MIRR",
            "input",
        ),
        (
            "Annual Gross Savings",
            "annual_gross_savings",
            assumptions.annual_gross_savings,
            curr_fmt,
            "Recurring annual cost savings",
            "input",
        ),
        (
            "Annual Operating Cost",
            "annual_operating_cost",
            assumptions.annual_operating_cost,
            curr_fmt,
            "Recurring annual maintenance & OpEx",
            "input",
        ),
        (
            "Residual / Salvage Value",
            "residual_value",
            assumptions.residual_value,
            curr_fmt,
            "End-of-horizon salvage proceeds",
            "input",
        ),
        (
            "Additional Annual Revenue (Mode B)",
            "additional_annual_revenue",
            assumptions.additional_annual_revenue,
            curr_fmt,
            "Incremental revenue (Mode B)",
            "input",
        ),
        (
            "Savings Realization Pct (Mode B)",
            "savings_realization_pct",
            assumptions.savings_realization_pct,
            _PCT_FMT,
            "Realizable cash savings fraction",
            "input",
        ),
        (
            "Implementation Delay (Months)",
            "implementation_delay_months",
            assumptions.implementation_delay_months,
            "0",
            "0..24 months ramp delay (Mode B)",
            "input",
        ),
        (
            "Revenue / Savings Growth Rate",
            "revenue_growth_rate",
            assumptions.revenue_growth_rate,
            _PCT_FMT,
            "Annual escalation rate (nominal mode)",
            "input",
        ),
        (
            "Cost Inflation Rate",
            "cost_inflation_rate",
            assumptions.cost_inflation_rate,
            _PCT_FMT,
            "Annual OpEx inflation (nominal mode)",
            "input",
        ),
        (
            "Price Basis",
            "price_basis",
            assumptions.price_basis,
            "text",
            "'nominal' or 'real'",
            "assumption",
        ),
        (
            "General Inflation Rate (Fisher)",
            "inflation_rate",
            assumptions.inflation_rate,
            _PCT_FMT,
            "Used for Fisher real discount rate",
            "input",
        ),
        (
            "Corporate Tax Rate (Mode B)",
            "tax_rate",
            assumptions.tax_rate,
            _PCT_FMT,
            "Tax applied to positive EBIT (Mode B)",
            "input",
        ),
        (
            "Depreciation Method",
            "depreciation_method",
            assumptions.depreciation_method,
            "text",
            "straight_line or wdv",
            "assumption",
        ),
        (
            "WDV Depreciation Rate",
            "wdv_rate",
            assumptions.wdv_rate,
            _PCT_FMT,
            "Applied when depreciation_method == 'wdv'",
            "input",
        ),
        (
            "Working Capital % of Savings",
            "working_capital_pct_of_savings",
            assumptions.working_capital_pct_of_savings,
            _PCT_FMT,
            "Mode B NWC intensity",
            "input",
        ),
        (
            "Initial Working Capital",
            "initial_working_capital",
            assumptions.initial_working_capital,
            curr_fmt,
            "Year 0 NWC outlay (Mode B)",
            "input",
        ),
        (
            "Replacement CapEx Year",
            "replacement_capex_year",
            assumptions.replacement_capex_year or 0,
            "0",
            "0 if none",
            "input",
        ),
        (
            "Replacement CapEx Amount",
            "replacement_capex_amount",
            assumptions.replacement_capex_amount,
            curr_fmt,
            "Mid-project CapEx (Mode B)",
            "input",
        ),
    ]

    key_row_map: dict[str, int] = {}
    for offset, (label, key, value, fmt, note, style_kind) in enumerate(assump_rows, start=4):
        key_row_map[key] = offset
        _apply_cell_style(ws_assump.cell(row=offset, column=1, value=label), kind="assumption")
        _apply_cell_style(ws_assump.cell(row=offset, column=2, value=key), kind="assumption")
        val_cell = ws_assump.cell(row=offset, column=3, value=value)
        align = "right" if fmt != "text" else "left"
        _apply_cell_style(
            val_cell, kind=style_kind, number_format=None if fmt == "text" else fmt, align=align
        )
        _apply_cell_style(
            ws_assump.cell(
                row=offset, column=4, value=fmt if fmt != curr_fmt else assumptions.currency
            ),
            kind="assumption",
        )
        _apply_cell_style(
            ws_assump.cell(row=offset, column=5, value=sanitize_excel_text(note)), kind="assumption"
        )

    # Populate calculated effective discount rate formula
    eff_row = key_row_map["effective_discount_rate"]
    disc_row = key_row_map["discount_rate"]
    basis_row = key_row_map["price_basis"]
    infl_row = key_row_map["inflation_rate"]
    eff_cell = ws_assump.cell(
        row=eff_row,
        column=3,
        value=f'=IF(C{basis_row}="real",((1+C{disc_row})/(1+C{infl_row}))-1,C{disc_row})',
    )
    _apply_cell_style(eff_cell, kind="calculated", number_format=_PCT_FINE_FMT, align="right")

    # ------------------------------------------------------------------
    # Sheet 3: Cash_Flow_Model (Fully formula-driven Year 0..N schedule + KPIs)
    # ------------------------------------------------------------------
    ws_cf = wb.create_sheet(title="Cash_Flow_Model")
    _style_banner(
        ws_cf, f"Cash Flow Schedule & Formula-Driven Capital Budgeting — {project.name}", max_col=17
    )

    cf_headers = [
        "Period",
        "Label",
        "Gross Benefit",
        "Operating Cost",
        "EBITDA",
        "Depreciation",
        "EBIT",
        "Tax",
        "NOPAT",
        "CapEx Outflow",
        "Delta NWC",
        "Terminal Value",
        "Net Cash Flow",
        "Discount Factor",
        "Present Value",
        "Cumulative CF",
        "Cumulative PV",
    ]
    header_row = 3
    for col_idx, h_text in enumerate(cf_headers, start=1):
        _apply_cell_style(
            ws_cf.cell(row=header_row, column=col_idx, value=h_text), kind="header", align="center"
        )

    start_cf_row = 4
    for idx, cf_row in enumerate(val.cash_flows):
        r = start_cf_row + idx
        _apply_cell_style(
            ws_cf.cell(row=r, column=1, value=cf_row.period),
            kind="assumption",
            number_format="0",
            align="center",
        )
        _apply_cell_style(
            ws_cf.cell(row=r, column=2, value=sanitize_excel_text(cf_row.label)), kind="assumption"
        )
        _apply_cell_style(
            ws_cf.cell(row=r, column=3, value=cf_row.gross_benefit),
            kind="input",
            number_format=curr_fmt,
            align="right",
        )
        _apply_cell_style(
            ws_cf.cell(row=r, column=4, value=cf_row.operating_cost),
            kind="input",
            number_format=curr_fmt,
            align="right",
        )
        _apply_cell_style(
            ws_cf.cell(row=r, column=5, value=f"=C{r}-D{r}"),
            kind="calculated",
            number_format=curr_fmt,
            align="right",
        )
        _apply_cell_style(
            ws_cf.cell(row=r, column=6, value=cf_row.depreciation),
            kind="input",
            number_format=curr_fmt,
            align="right",
        )
        _apply_cell_style(
            ws_cf.cell(row=r, column=7, value=f"=E{r}-F{r}"),
            kind="calculated",
            number_format=curr_fmt,
            align="right",
        )
        _apply_cell_style(
            ws_cf.cell(row=r, column=8, value=cf_row.tax),
            kind="input",
            number_format=curr_fmt,
            align="right",
        )
        _apply_cell_style(
            ws_cf.cell(row=r, column=9, value=f"=G{r}-H{r}"),
            kind="calculated",
            number_format=curr_fmt,
            align="right",
        )
        _apply_cell_style(
            ws_cf.cell(row=r, column=10, value=cf_row.capex_outflow),
            kind="input",
            number_format=curr_fmt,
            align="right",
        )
        _apply_cell_style(
            ws_cf.cell(row=r, column=11, value=cf_row.delta_working_capital),
            kind="input",
            number_format=curr_fmt,
            align="right",
        )
        _apply_cell_style(
            ws_cf.cell(row=r, column=12, value=cf_row.terminal_value),
            kind="input",
            number_format=curr_fmt,
            align="right",
        )

        expected_formula_cf = (
            cf_row.nopat
            + cf_row.depreciation
            - cf_row.capex_outflow
            - cf_row.delta_working_capital
            + cf_row.terminal_value
        )
        if abs(cf_row.net_cash_flow - expected_formula_cf) > 1e-4:
            # Explicit Mode A direct override preserved cleanly
            _apply_cell_style(
                ws_cf.cell(row=r, column=13, value=cf_row.net_cash_flow),
                kind="input",
                number_format=curr_fmt,
                align="right",
            )
        else:
            _apply_cell_style(
                ws_cf.cell(row=r, column=13, value=f"=I{r}+F{r}-J{r}-K{r}+L{r}"),
                kind="calculated",
                number_format=curr_fmt,
                align="right",
            )

        _apply_cell_style(
            ws_cf.cell(row=r, column=14, value=f"=1/((1+Assumptions_Inputs!$C${eff_row})^A{r})"),
            kind="calculated",
            number_format="0.000000",
            align="right",
        )
        _apply_cell_style(
            ws_cf.cell(row=r, column=15, value=f"=M{r}*N{r}"),
            kind="calculated",
            number_format=curr_fmt,
            align="right",
        )

        if idx == 0:
            cum_cf_formula = f"=M{r}"
            cum_pv_formula = f"=O{r}"
        else:
            cum_cf_formula = f"=P{r - 1}+M{r}"
            cum_pv_formula = f"=Q{r - 1}+O{r}"
        _apply_cell_style(
            ws_cf.cell(row=r, column=16, value=cum_cf_formula),
            kind="calculated",
            number_format=curr_fmt,
            align="right",
        )
        _apply_cell_style(
            ws_cf.cell(row=r, column=17, value=cum_pv_formula),
            kind="calculated",
            number_format=curr_fmt,
            align="right",
        )

    end_cf_row = start_cf_row + len(val.cash_flows) - 1
    y0_row = start_cf_row
    y1_row = start_cf_row + 1 if len(val.cash_flows) > 1 else start_cf_row

    fin_row = key_row_map["finance_rate"]
    reinv_row = key_row_map["reinvestment_rate"]
    hor_row = key_row_map["horizon_years"]

    kpi_start = end_cf_row + 2
    _style_section_bar(
        ws_cf,
        kpi_start,
        "Formula-Driven Capital Budgeting KPIs (Cross-Checked Against Python Engine)",
        max_col=17,
    )

    kpi_headers = [
        "Metric",
        "Excel Formula Output",
        "Python Engine Value",
        "Formula Note / Audit Cross-Check",
    ]
    for col_idx, title in enumerate(kpi_headers, start=1):
        _apply_cell_style(ws_cf.cell(row=kpi_start + 1, column=col_idx, value=title), kind="header")
    ws_cf.merge_cells(start_row=kpi_start + 1, start_column=4, end_row=kpi_start + 1, end_column=8)

    npv_formula = f"=NPV(Assumptions_Inputs!$C${eff_row},M{y1_row}:M{end_cf_row})+M{y0_row}"
    pv_inflows_formula = f"=NPV(Assumptions_Inputs!$C${eff_row},M{y1_row}:M{end_cf_row})"
    npv_sum_formula = f"=SUM(O{y0_row}:O{end_cf_row})"
    irr_formula = f'=IFERROR(IRR(M{y0_row}:M{end_cf_row}),"No single Excel IRR")'
    mirr_formula = (
        f"=IFERROR(MIRR(M{y0_row}:M{end_cf_row},"
        f'Assumptions_Inputs!$C${fin_row},Assumptions_Inputs!$C${reinv_row}),"N/A")'
    )
    pi_formula = (
        f"=IF(M{y0_row}<0,"
        f'NPV(Assumptions_Inputs!$C${eff_row},M{y1_row}:M{end_cf_row})/ABS(M{y0_row}),"N/A")'
    )
    payback_formula = (
        f'=IF(M{y0_row}>=0,0,IF(COUNTIF(P{y1_row}:P{end_cf_row},">=0")=0,"Unrecovered",'
        f'COUNTIF(P{y1_row}:P{end_cf_row},"<0")+ABS(INDEX(P{y0_row}:P{end_cf_row},1+COUNTIF(P{y1_row}:P{end_cf_row},"<0")))'
        f'/INDEX(M{y0_row}:M{end_cf_row},2+COUNTIF(P{y1_row}:P{end_cf_row},"<0"))))'
    )
    roi_formula = (
        f'=IF(M{y0_row}<0,(SUM(M{y1_row}:M{end_cf_row})-ABS(M{y0_row}))/ABS(M{y0_row}),"N/A")'
    )

    roi_row_num = kpi_start + 9
    ann_roi_formula = (
        f'=IF(ISNUMBER(B{roi_row_num}),B{roi_row_num}/Assumptions_Inputs!$C${hor_row},"N/A")'
    )

    kpi_rows: list[tuple[str, Any, Any, str, str, str]] = [
        (
            "Net Present Value (NPV)",
            npv_formula,
            val.npv,
            curr_fmt,
            "Excel =NPV(r, Y1..YN) + Y0 (adds Year 0 outside NPV())",
            "calculated",
        ),
        (
            "NPV Cross-Check (Sum of PVs)",
            npv_sum_formula,
            val.npv,
            curr_fmt,
            "Sum of discounted Present Value column O",
            "calculated",
        ),
        (
            "PV of Future Inflows (t=1..N)",
            pv_inflows_formula,
            val.pv_of_inflows,
            curr_fmt,
            "Discounted cash flows for Year 1..N",
            "calculated",
        ),
        (
            "Internal Rate of Return (IRR)",
            irr_formula,
            val.irr if val.irr is not None else f"Status: {val.irr_status}",
            _PCT_FINE_FMT,
            (
                f"Engine status={val.irr_status}; "
                f"roots={', '.join(f'{x * 100:.4f}%' for x in val.irr_roots) or 'none'}"
            ),
            "calculated",
        ),
        (
            "Modified IRR (MIRR)",
            mirr_formula,
            val.mirr if val.mirr is not None else "N/A",
            _PCT_FINE_FMT,
            "Uses explicit finance_rate & reinvestment_rate",
            "calculated",
        ),
        (
            "Profitability Index (PI)",
            pi_formula,
            val.profitability_index if val.profitability_index is not None else "N/A",
            "0.0000",
            "PV(inflows) / PV(outflows); differs from Y0 ratio if later CapEx exists",
            "calculated",
        ),
        (
            "Simple Payback (Years)",
            payback_formula,
            val.simple_payback_years if val.simple_payback_years is not None else "Unrecovered",
            _YEARS_FMT,
            "First cumulative recovery crossing with linear interpolation",
            "calculated",
        ),
        (
            "Total ROI (Undiscounted)",
            roi_formula,
            val.total_roi if val.total_roi is not None else "N/A",
            _PCT_FMT,
            "(Total Inflows - Outlay) / Outlay (not annualized)",
            "calculated",
        ),
        (
            "Annualized ROI",
            ann_roi_formula,
            val.annualized_roi if val.annualized_roi is not None else "N/A",
            _PCT_FMT,
            "Total ROI / Horizon Years (distinct from IRR)",
            "calculated",
        ),
    ]

    for idx, (label, formula_val, engine_val, fmt, note, style_kind) in enumerate(kpi_rows):
        r = kpi_start + 2 + idx
        _apply_cell_style(ws_cf.cell(row=r, column=1, value=label), kind="assumption")
        ws_cf.cell(row=r, column=1).font = _ASSUMPTION_BOLD
        _apply_cell_style(
            ws_cf.cell(row=r, column=2, value=formula_val),
            kind=style_kind,
            number_format=fmt,
            align="right",
        )
        eng_fmt = fmt if isinstance(engine_val, (int, float)) else None
        _apply_cell_style(
            ws_cf.cell(
                row=r,
                column=3,
                value=engine_val
                if isinstance(engine_val, (int, float))
                else sanitize_excel_text(str(engine_val)),
            ),
            kind="assumption",
            number_format=eng_fmt,
            align="right" if eng_fmt else "left",
        )
        ws_cf.merge_cells(start_row=r, start_column=4, end_row=r, end_column=8)
        _apply_cell_style(
            ws_cf.cell(row=r, column=4, value=sanitize_excel_text(note)), kind="assumption"
        )

    # Mandatory Excel IRR Multi-Root / Guess Limitation Note
    warn_row = kpi_start + 2 + len(kpi_rows) + 1
    ws_cf.merge_cells(start_row=warn_row, start_column=1, end_row=warn_row + 1, end_column=8)
    irr_note = ws_cf.cell(
        row=warn_row,
        column=1,
        value=(
            "EXCEL =IRR() INITIAL-GUESS LIMITATION NOTE: Excel's built-in =IRR(values, [guess]) "
            "defaults to guess=10% using single-point Newton-Raphson search. On non-conventional "
            "cash flows (>1 sign change, e.g. [-100, +230, -132] with real IRRs at 10% and 20%), "
            "Excel silently returns only whichever root is nearest to the initial guess (or "
            "#NUM! when no real root exists). Always verify irr_status and all roots via "
            "CapitalLens IRR Lab."
        ),
    )
    _apply_cell_style(irr_note, kind="warning")
    ws_cf.row_dimensions[warn_row].height = 24
    ws_cf.row_dimensions[warn_row + 1].height = 24

    # Link Executive_Summary KPI preview rows directly to Cash_Flow_Model KPI cells
    _style_section_bar(
        ws_exec, 16, "Executive Valuation Snapshot (Formula-Linked to Cash_Flow_Model)", max_col=6
    )
    exec_links = [
        ("Net Present Value (NPV)", f"=Cash_Flow_Model!B{kpi_start + 2}", curr_fmt),
        ("Internal Rate of Return (IRR)", f"=Cash_Flow_Model!B{kpi_start + 5}", _PCT_FINE_FMT),
        ("Modified IRR (MIRR)", f"=Cash_Flow_Model!B{kpi_start + 6}", _PCT_FINE_FMT),
        ("Profitability Index (PI)", f"=Cash_Flow_Model!B{kpi_start + 7}", "0.0000"),
        ("Simple Payback (Years)", f"=Cash_Flow_Model!B{kpi_start + 8}", _YEARS_FMT),
        (
            "Discounted Payback (Engine)",
            val.discounted_payback_years
            if val.discounted_payback_years is not None
            else "Unrecovered",
            _YEARS_FMT if val.discounted_payback_years is not None else None,
        ),
    ]
    for idx, (m_label, ref_val, m_fmt) in enumerate(exec_links, start=17):
        _apply_cell_style(ws_exec.cell(row=idx, column=1, value=m_label), kind="assumption")
        ws_exec.cell(row=idx, column=1).font = _ASSUMPTION_BOLD
        _apply_cell_style(
            ws_exec.cell(row=idx, column=2, value=ref_val),
            kind="calculated",
            number_format=m_fmt,
            align="right" if m_fmt else "left",
        )

    if bundle.decision is not None:
        d = bundle.decision
        _style_section_bar(ws_exec, 24, "Explainable Decision Verdict", max_col=6)
        _apply_cell_style(ws_exec.cell(row=25, column=1, value="Verdict"), kind="assumption")
        _apply_cell_style(
            ws_exec.cell(row=25, column=2, value=f"{d.verdict} ({d.status_label})"),
            kind="calculated",
        )
        _apply_cell_style(
            ws_exec.cell(row=25, column=3, value="Confidence Score"), kind="assumption"
        )
        _apply_cell_style(
            ws_exec.cell(row=25, column=4, value=d.confidence_score / 100.0),
            kind="calculated",
            number_format=_PCT_FMT,
            align="right",
        )
        ws_exec.merge_cells(start_row=26, start_column=1, end_row=26, end_column=6)
        _apply_cell_style(
            ws_exec.cell(row=26, column=1, value=sanitize_excel_text(d.headline)), kind="assumption"
        )
        ws_exec.merge_cells(start_row=27, start_column=1, end_row=28, end_column=6)
        _apply_cell_style(
            ws_exec.cell(row=27, column=1, value=sanitize_excel_text(d.executive_rationale)),
            kind="assumption",
        )

    # ------------------------------------------------------------------
    # Sheet 4: Scenarios_&_Sensitivity
    # ------------------------------------------------------------------
    ws_sens = wb.create_sheet(title="Scenarios_&_Sensitivity")
    _style_banner(
        ws_sens, f"Scenario, Break-Even, Sensitivity & Risk Summary — {project.name}", max_col=8
    )
    row_cursor = 3

    if bundle.scenarios is not None and bundle.scenarios.scenarios:
        _style_section_bar(
            ws_sens, row_cursor, "Scenario Analysis (with Live Expected NPV Formula)", max_col=8
        )
        row_cursor += 1
        sc_headers = [
            "Scenario",
            "Probability",
            "Gross Savings",
            "OpEx",
            "Discount Rate",
            "NPV",
            "IRR",
            "Payback (Yrs)",
        ]
        for c_i, h in enumerate(sc_headers, start=1):
            _apply_cell_style(ws_sens.cell(row=row_cursor, column=c_i, value=h), kind="header")
        sc_start = row_cursor + 1
        for sc in bundle.scenarios.scenarios:
            row_cursor += 1
            _apply_cell_style(
                ws_sens.cell(row=row_cursor, column=1, value=sanitize_excel_text(sc.name)),
                kind="assumption",
            )
            _apply_cell_style(
                ws_sens.cell(row=row_cursor, column=2, value=sc.probability),
                kind="input",
                number_format=_PCT_FMT,
                align="right",
            )
            _apply_cell_style(
                ws_sens.cell(
                    row=row_cursor,
                    column=3,
                    value=sc.annual_gross_savings
                    if sc.annual_gross_savings is not None
                    else assumptions.annual_gross_savings,
                ),
                kind="input",
                number_format=curr_fmt,
                align="right",
            )
            _apply_cell_style(
                ws_sens.cell(
                    row=row_cursor,
                    column=4,
                    value=sc.annual_operating_cost
                    if sc.annual_operating_cost is not None
                    else assumptions.annual_operating_cost,
                ),
                kind="input",
                number_format=curr_fmt,
                align="right",
            )
            _apply_cell_style(
                ws_sens.cell(
                    row=row_cursor,
                    column=5,
                    value=sc.discount_rate
                    if sc.discount_rate is not None
                    else assumptions.discount_rate,
                ),
                kind="input",
                number_format=_PCT_FMT,
                align="right",
            )
            _apply_cell_style(
                ws_sens.cell(row=row_cursor, column=6, value=sc.valuation.npv),
                kind="calculated",
                number_format=curr_fmt,
                align="right",
            )
            _apply_cell_style(
                ws_sens.cell(
                    row=row_cursor,
                    column=7,
                    value=sc.valuation.irr
                    if sc.valuation.irr is not None
                    else sc.valuation.irr_status,
                ),
                kind="calculated",
                number_format=_PCT_FINE_FMT if sc.valuation.irr is not None else None,
                align="right" if sc.valuation.irr is not None else "left",
            )
            _apply_cell_style(
                ws_sens.cell(
                    row=row_cursor,
                    column=8,
                    value=sc.valuation.simple_payback_years
                    if sc.valuation.simple_payback_years is not None
                    else "Unrecovered",
                ),
                kind="calculated",
                number_format=_YEARS_FMT if sc.valuation.simple_payback_years is not None else None,
                align="right" if sc.valuation.simple_payback_years is not None else "left",
            )
        sc_end = row_cursor
        row_cursor += 1
        _apply_cell_style(
            ws_sens.cell(row=row_cursor, column=1, value="Expected NPV (Probability-Weighted)"),
            kind="assumption",
        )
        _apply_cell_style(
            ws_sens.cell(row=row_cursor, column=2, value=f"=SUM(B{sc_start}:B{sc_end})"),
            kind="calculated",
            number_format=_PCT_FMT,
            align="right",
        )
        _apply_cell_style(
            ws_sens.cell(
                row=row_cursor,
                column=6,
                value=f"=SUMPRODUCT(B{sc_start}:B{sc_end},F{sc_start}:F{sc_end})",
            ),
            kind="calculated",
            number_format=curr_fmt,
            align="right",
        )
        row_cursor += 2

    if bundle.breakeven is not None and bundle.breakeven.items:
        _style_section_bar(
            ws_sens, row_cursor, "Root-Solved Break-Even Analysis (NPV = 0)", max_col=8
        )
        row_cursor += 1
        be_headers = [
            "Variable",
            "Base Value",
            "Break-Even Value",
            "Margin of Safety",
            "Achieved",
            "Interpretation",
        ]
        for c_i, h in enumerate(be_headers, start=1):
            _apply_cell_style(ws_sens.cell(row=row_cursor, column=c_i, value=h), kind="header")
        ws_sens.merge_cells(start_row=row_cursor, start_column=6, end_row=row_cursor, end_column=8)
        for item in bundle.breakeven.items:
            row_cursor += 1
            is_rate = item.variable_key in ("discount_rate", "savings_realization_pct")
            v_fmt = _PCT_FMT if is_rate else curr_fmt
            _apply_cell_style(
                ws_sens.cell(row=row_cursor, column=1, value=item.variable_label), kind="assumption"
            )
            _apply_cell_style(
                ws_sens.cell(row=row_cursor, column=2, value=item.base_value),
                kind="assumption",
                number_format=v_fmt,
                align="right",
            )
            _apply_cell_style(
                ws_sens.cell(
                    row=row_cursor,
                    column=3,
                    value=item.break_even_value if item.break_even_value is not None else "N/A",
                ),
                kind="calculated",
                number_format=v_fmt if item.break_even_value is not None else None,
                align="right" if item.break_even_value is not None else "left",
            )
            _apply_cell_style(
                ws_sens.cell(
                    row=row_cursor,
                    column=4,
                    value=item.margin_of_safety_pct
                    if item.margin_of_safety_pct is not None
                    else "N/A",
                ),
                kind="calculated",
                number_format=_PCT_FMT if item.margin_of_safety_pct is not None else None,
                align="right" if item.margin_of_safety_pct is not None else "left",
            )
            _apply_cell_style(
                ws_sens.cell(row=row_cursor, column=5, value="Yes" if item.achieved else "No"),
                kind="assumption",
                align="center",
            )
            ws_sens.merge_cells(
                start_row=row_cursor, start_column=6, end_row=row_cursor, end_column=8
            )
            _apply_cell_style(
                ws_sens.cell(
                    row=row_cursor, column=6, value=sanitize_excel_text(item.interpretation)
                ),
                kind="assumption",
            )
        row_cursor += 2

    if bundle.tornado is not None and bundle.tornado.items:
        _style_section_bar(ws_sens, row_cursor, "1-Way Tornado Sensitivity Ranking", max_col=8)
        row_cursor += 1
        t_headers = [
            "Driver",
            "Low Input",
            "Base Input",
            "High Input",
            "Low NPV",
            "Base NPV",
            "High NPV",
            "Abs Swing",
        ]
        for c_i, h in enumerate(t_headers, start=1):
            _apply_cell_style(ws_sens.cell(row=row_cursor, column=c_i, value=h), kind="header")
        for item in bundle.tornado.items:
            row_cursor += 1
            _apply_cell_style(
                ws_sens.cell(row=row_cursor, column=1, value=item.variable_label), kind="assumption"
            )
            _apply_cell_style(
                ws_sens.cell(row=row_cursor, column=2, value=item.low_input),
                kind="input",
                number_format=_NUM_FMT,
                align="right",
            )
            _apply_cell_style(
                ws_sens.cell(row=row_cursor, column=3, value=item.base_input),
                kind="assumption",
                number_format=_NUM_FMT,
                align="right",
            )
            _apply_cell_style(
                ws_sens.cell(row=row_cursor, column=4, value=item.high_input),
                kind="input",
                number_format=_NUM_FMT,
                align="right",
            )
            _apply_cell_style(
                ws_sens.cell(row=row_cursor, column=5, value=item.low_npv),
                kind="calculated",
                number_format=curr_fmt,
                align="right",
            )
            _apply_cell_style(
                ws_sens.cell(row=row_cursor, column=6, value=item.base_npv),
                kind="assumption",
                number_format=curr_fmt,
                align="right",
            )
            _apply_cell_style(
                ws_sens.cell(row=row_cursor, column=7, value=item.high_npv),
                kind="calculated",
                number_format=curr_fmt,
                align="right",
            )
            _apply_cell_style(
                ws_sens.cell(row=row_cursor, column=8, value=f"=ABS(G{row_cursor}-E{row_cursor})"),
                kind="calculated",
                number_format=curr_fmt,
                align="right",
            )
        row_cursor += 2

    if bundle.monte_carlo is not None:
        mc = bundle.monte_carlo
        _style_section_bar(
            ws_sens,
            row_cursor,
            f"Monte Carlo Simulation Summary (Seed={mc.seed}, N={mc.iterations})",
            max_col=8,
        )
        row_cursor += 1
        mc_pairs = [
            ("Mean NPV", mc.mean_npv, curr_fmt),
            ("Median NPV (P50)", mc.median_npv, curr_fmt),
            ("Std Dev NPV", mc.std_npv, curr_fmt),
            ("P(NPV > 0)", mc.prob_npv_positive, _PCT_FMT),
            ("P(IRR > Hurdle)", mc.prob_irr_above_hurdle, _PCT_FMT),
            ("VaR (5th Percentile)", mc.var_5_pct, curr_fmt),
            ("CVaR (Expected Shortfall 5%)", mc.cvar_5_pct, curr_fmt),
        ]
        for label, mval, mfmt in mc_pairs:
            row_cursor += 1
            _apply_cell_style(
                ws_sens.cell(row=row_cursor, column=1, value=label), kind="assumption"
            )
            _apply_cell_style(
                ws_sens.cell(row=row_cursor, column=2, value=mval),
                kind="calculated",
                number_format=mfmt,
                align="right",
            )

    # ------------------------------------------------------------------
    # Sheet 5: Decision_&_Methodology
    # ------------------------------------------------------------------
    ws_dec = wb.create_sheet(title="Decision_&_Methodology")
    _style_banner(ws_dec, "Explainable Decision Scorecard & Methodology Notes", max_col=6)
    d_row = 3
    if bundle.decision is not None:
        d = bundle.decision
        _style_section_bar(
            ws_dec, d_row, f"Decision Scorecard — {d.verdict} ({d.status_label})", max_col=6
        )
        d_row += 1
        for c_i, h in enumerate(
            ["Criterion", "Actual", "Threshold", "Weight", "Score", "Passed / Rationale"], start=1
        ):
            _apply_cell_style(ws_dec.cell(row=d_row, column=c_i, value=h), kind="header")
        for crit in d.criteria:
            d_row += 1
            _apply_cell_style(ws_dec.cell(row=d_row, column=1, value=crit.label), kind="assumption")
            _apply_cell_style(
                ws_dec.cell(row=d_row, column=2, value=sanitize_excel_text(crit.actual_display)),
                kind="assumption",
            )
            _apply_cell_style(
                ws_dec.cell(row=d_row, column=3, value=sanitize_excel_text(crit.threshold_display)),
                kind="assumption",
            )
            _apply_cell_style(
                ws_dec.cell(row=d_row, column=4, value=crit.weight),
                kind="assumption",
                number_format=_PCT_FMT,
                align="right",
            )
            _apply_cell_style(
                ws_dec.cell(row=d_row, column=5, value=crit.score),
                kind="calculated",
                number_format="0.0",
                align="right",
            )
            _apply_cell_style(
                ws_dec.cell(
                    row=d_row,
                    column=6,
                    value=sanitize_excel_text(
                        f"[{'PASS' if crit.passed else 'FAIL'}] {crit.rationale}"
                    ),
                ),
                kind="assumption",
            )
        d_row += 2

    _style_section_bar(ws_dec, d_row, "CapitalLens Financial Conventions & Warnings", max_col=6)
    notes = [
        "1. Rates & ratios are stored internally as decimals (0.12 = 12%) and formatted in UI.",
        "2. Excel =NPV(r, range) discounts from t=1; exclude Y0 and add Y0 outside =NPV().",
        "3. Excel =IRR(range, [guess]) finds only one local root near guess=10%.",
        "4. Mode B unlevered FCF excludes debt interest (financing is in WACC / hurdle rate).",
        "5. Academic Context: MAHE MBA Finance Sem 4, MBO649 Track 2B (Sweta Kumari).",
    ]
    for idx, note_text in enumerate(notes, start=d_row + 1):
        ws_dec.merge_cells(start_row=idx, start_column=1, end_row=idx, end_column=6)
        _apply_cell_style(ws_dec.cell(row=idx, column=1, value=note_text), kind="assumption")

    for sheet in wb.worksheets:
        _auto_fit_columns(sheet)

    buffer = BytesIO()
    wb.save(buffer)
    wb.close()
    return buffer.getvalue()


def generate_cashflow_xlsx_template_bytes(horizon_years: int = 5) -> bytes:
    """Generate a clean, styled XLSX template for cash flow schedule upload."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "CashFlows_Template"

    headers = [
        "period",
        "label",
        "gross_benefit",
        "operating_cost",
        "capex_outflow",
        "delta_working_capital",
        "one_off_adjustment",
        "direct_net_cash_flow",
        "notes",
    ]
    for col_idx, header in enumerate(headers, start=1):
        _apply_cell_style(
            ws.cell(row=1, column=col_idx, value=header), kind="header", align="center"
        )

    inr_fmt = excel_currency_format("INR")
    rows = [
        [0, "Year 0", 0.0, 0.0, 2500000.0, 0.0, 0.0, -2500000.0, "Initial outlay (Year 0)"],
    ]
    for year in range(1, horizon_years + 1):
        rows.append(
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
            ]
        )

    for r_idx, row_vals in enumerate(rows, start=2):
        for c_idx, val in enumerate(row_vals, start=1):
            cell = ws.cell(row=r_idx, column=c_idx, value=val)
            if c_idx == 1:
                _apply_cell_style(cell, kind="input", number_format="0", align="center")
            elif c_idx in (2, 9):
                _apply_cell_style(cell, kind="input", align="left")
            else:
                _apply_cell_style(cell, kind="input", number_format=inr_fmt, align="right")

    ws_guide = wb.create_sheet(title="Upload_Instructions")
    _style_banner(ws_guide, "CapitalLens Cash Flow Import Instructions", max_col=4)
    guide_lines = [
        "1. Keep column header names on Row 1 of 'CashFlows_Template' intact.",
        "2. 'period' must contain unique whole integers from 0 to the project's horizon_years.",
        "3. Numeric columns accept finite numbers only (never formulas like '=SUM(...)').",
        "4. In Mode A Direct, 'direct_net_cash_flow' overrides the year's net cash flow.",
        "5. Maximum upload size is 2 MB (.csv or .xlsx).",
    ]
    for idx, line in enumerate(guide_lines, start=3):
        ws_guide.merge_cells(start_row=idx, start_column=1, end_row=idx, end_column=4)
        _apply_cell_style(ws_guide.cell(row=idx, column=1, value=line), kind="assumption")

    _auto_fit_columns(ws)
    _auto_fit_columns(ws_guide)
    buffer = BytesIO()
    wb.save(buffer)
    wb.close()
    return buffer.getvalue()
