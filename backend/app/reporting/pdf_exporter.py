"""ReportLab executive PDF decision brief exporter with embedded Matplotlib charts."""

from __future__ import annotations

import pathlib
from functools import lru_cache
from io import BytesIO
from typing import Any

import matplotlib
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    Image,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from app.reporting.bundle import ProjectReportBundle
from app.reporting.formatting import format_currency, format_pct, format_years

_NAVY = colors.HexColor("#0B132B")
_SLATE = colors.HexColor("#1E293B")
_TEAL = colors.HexColor("#0F766E")
_EMERALD = colors.HexColor("#059669")
_AMBER_BG = colors.HexColor("#FFFBEB")
_AMBER_BORDER = colors.HexColor("#F59E0B")
_AMBER_TEXT = colors.HexColor("#92400E")
_LIGHT_BG = colors.HexColor("#F8FAFC")
_BORDER = colors.HexColor("#CBD5E1")
_CRIMSON = colors.HexColor("#B91C1C")


@lru_cache(maxsize=1)
def _register_unicode_fonts() -> tuple[str, str]:
    """Register DejaVuSans TTF fonts shipped with Matplotlib so ₹ (U+20B9) renders cleanly."""
    ttf_dir = pathlib.Path(matplotlib.get_data_path()) / "fonts" / "ttf"
    regular_path = ttf_dir / "DejaVuSans.ttf"
    bold_path = ttf_dir / "DejaVuSans-Bold.ttf"
    oblique_path = ttf_dir / "DejaVuSans-Oblique.ttf"
    bold_oblique_path = ttf_dir / "DejaVuSans-BoldOblique.ttf"

    if regular_path.exists() and bold_path.exists():
        pdfmetrics.registerFont(TTFont("CapitalLensSans", str(regular_path)))
        pdfmetrics.registerFont(TTFont("CapitalLensSans-Bold", str(bold_path)))
        italic_name = "CapitalLensSans"
        if oblique_path.exists():
            pdfmetrics.registerFont(TTFont("CapitalLensSans-Oblique", str(oblique_path)))
            italic_name = "CapitalLensSans-Oblique"
        bold_italic_name = "CapitalLensSans-Bold"
        if bold_oblique_path.exists():
            pdfmetrics.registerFont(TTFont("CapitalLensSans-BoldOblique", str(bold_oblique_path)))
            bold_italic_name = "CapitalLensSans-BoldOblique"
        pdfmetrics.registerFontFamily(
            "CapitalLensSans",
            normal="CapitalLensSans",
            bold="CapitalLensSans-Bold",
            italic=italic_name,
            boldItalic=bold_italic_name,
        )
        return "CapitalLensSans", "CapitalLensSans-Bold"
    return "Helvetica", "Helvetica-Bold"


def _xml_escape(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _render_cashflow_and_npv_chart(bundle: ProjectReportBundle) -> BytesIO:
    """Render a crisp 2-panel Matplotlib chart (Annual/Cumulative CF + NPV Profile)."""
    val = bundle.valuation
    fig = Figure(figsize=(8.6, 3.2), dpi=200)
    FigureCanvasAgg(fig)

    ax1 = fig.add_subplot(1, 2, 1)
    periods = [row.period for row in val.cash_flows]
    net_cfs = [row.net_cash_flow / 100000.0 for row in val.cash_flows]
    cum_pvs = [row.cumulative_present_value / 100000.0 for row in val.cash_flows]
    bar_colors = ["#B91C1C" if cf < 0 else "#0F766E" for cf in net_cfs]
    ax1.bar(periods, net_cfs, color=bar_colors, alpha=0.82, width=0.55, label="Net CF (Lakhs)")
    ax1.plot(periods, cum_pvs, color="#0B132B", marker="o", linewidth=1.8, label="Cumulative PV")
    ax1.axhline(0.0, color="#64748B", linewidth=0.9, linestyle="--")
    ax1.set_title(
        "Cash Flow & Cumulative PV (Lakhs)", fontsize=9.5, fontweight="bold", color="#0B132B"
    )
    ax1.set_xlabel("Period (Year)", fontsize=8)
    ax1.set_ylabel("Amount (Lakhs)", fontsize=8)
    ax1.tick_params(labelsize=7.5)
    ax1.grid(axis="y", linestyle=":", alpha=0.45)
    ax1.legend(fontsize=7, loc="best", frameon=False)

    ax2 = fig.add_subplot(1, 2, 2)
    if val.npv_profile:
        rates_pct = [pt.rate * 100.0 for pt in val.npv_profile]
        npvs_lakh = [pt.npv / 100000.0 for pt in val.npv_profile]
        ax2.plot(rates_pct, npvs_lakh, color="#0F766E", linewidth=2.0, label="NPV Profile")
        ax2.axhline(0.0, color="#64748B", linewidth=0.9, linestyle="--")
        ax2.axvline(
            val.discount_rate * 100.0,
            color="#1D4ED8",
            linewidth=1.1,
            linestyle="-.",
            label=f"Hurdle ({val.discount_rate * 100:.1f}%)",
        )
        for idx, root in enumerate(val.irr_roots):
            ax2.scatter(
                [root * 100.0],
                [0.0],
                color="#B91C1C",
                zorder=5,
                s=28,
                label=f"IRR {root * 100:.2f}%" if idx == 0 else None,
            )
    ax2.set_title(
        "NPV Sensitivity to Discount Rate", fontsize=9.5, fontweight="bold", color="#0B132B"
    )
    ax2.set_xlabel("Discount Rate (%)", fontsize=8)
    ax2.set_ylabel("NPV (Lakhs)", fontsize=8)
    ax2.tick_params(labelsize=7.5)
    ax2.grid(True, linestyle=":", alpha=0.45)
    ax2.legend(fontsize=7, loc="best", frameon=False)

    fig.tight_layout(pad=1.2)
    buf = BytesIO()
    fig.savefig(buf, format="png", dpi=200)
    buf.seek(0)
    return buf


def _render_scenario_or_tornado_chart(bundle: ProjectReportBundle) -> BytesIO | None:
    """Render Scenario NPV bars and/or Tornado swing chart when available."""
    has_scenarios = bool(bundle.scenarios and bundle.scenarios.scenarios)
    has_tornado = bool(bundle.tornado and bundle.tornado.items)
    if not has_scenarios and not has_tornado:
        return None

    ncols = 2 if (has_scenarios and has_tornado) else 1
    fig = Figure(figsize=(8.6, 3.0), dpi=200)
    FigureCanvasAgg(fig)
    panel = 1

    if has_scenarios and bundle.scenarios is not None:
        ax = fig.add_subplot(1, ncols, panel)
        panel += 1
        names = [s.name for s in bundle.scenarios.scenarios]
        npvs = [s.valuation.npv / 100000.0 for s in bundle.scenarios.scenarios]
        bar_cols = ["#B91C1C" if v < 0 else "#0F766E" for v in npvs]
        ax.bar(names, npvs, color=bar_cols, width=0.5, alpha=0.85)
        ax.axhline(0.0, color="#64748B", linewidth=0.9, linestyle="--")
        ax.set_title(
            "Scenario NPV Comparison (Lakhs)", fontsize=9.5, fontweight="bold", color="#0B132B"
        )
        ax.set_ylabel("NPV (Lakhs)", fontsize=8)
        ax.tick_params(labelsize=7.5)
        ax.grid(axis="y", linestyle=":", alpha=0.45)

    if has_tornado and bundle.tornado is not None:
        ax = fig.add_subplot(1, ncols, panel)
        items = list(reversed(bundle.tornado.items[:6]))
        labels = [item.variable_label for item in items]
        base_lakh = items[0].base_npv / 100000.0 if items else 0.0
        lows = [item.low_npv / 100000.0 - base_lakh for item in items]
        highs = [item.high_npv / 100000.0 - base_lakh for item in items]
        y_pos = list(range(len(items)))
        ax.barh(y_pos, lows, color="#DC2626", alpha=0.8, label="Downside")
        ax.barh(y_pos, highs, color="#059669", alpha=0.8, label="Upside")
        ax.axvline(0.0, color="#0B132B", linewidth=0.9)
        ax.set_yticks(y_pos)
        ax.set_yticklabels(labels, fontsize=7.5)
        ax.set_title(
            "Tornado Sensitivity vs Base NPV (Lakhs)",
            fontsize=9.5,
            fontweight="bold",
            color="#0B132B",
        )
        ax.set_xlabel("NPV Delta (Lakhs)", fontsize=8)
        ax.tick_params(labelsize=7.5)
        ax.grid(axis="x", linestyle=":", alpha=0.45)
        ax.legend(fontsize=7, loc="best", frameon=False)

    fig.tight_layout(pad=1.2)
    buf = BytesIO()
    fig.savefig(buf, format="png", dpi=200)
    buf.seek(0)
    return buf


def export_project_pdf_bytes(bundle: ProjectReportBundle) -> bytes:
    """Render a multi-page executive PDF decision brief using ReportLab."""
    font_regular, font_bold = _register_unicode_fonts()
    styles = getSampleStyleSheet()
    style_title = ParagraphStyle(
        "CLTitle",
        parent=styles["Heading1"],
        fontName=font_bold,
        fontSize=16,
        leading=20,
        textColor=colors.white,
    )
    style_sub = ParagraphStyle(
        "CLSubtitle",
        parent=styles["Normal"],
        fontName=font_regular,
        fontSize=9,
        leading=12,
        textColor=colors.HexColor("#CBD5E1"),
    )
    style_h2 = ParagraphStyle(
        "CLH2",
        parent=styles["Heading2"],
        fontName=font_bold,
        fontSize=11,
        leading=14,
        textColor=_NAVY,
        spaceBefore=8,
        spaceAfter=4,
    )
    style_body = ParagraphStyle(
        "CLBody",
        parent=styles["Normal"],
        fontName=font_regular,
        fontSize=8.6,
        leading=12,
        textColor=_SLATE,
    )
    style_small = ParagraphStyle(
        "CLSmall",
        parent=styles["Normal"],
        fontName=font_regular,
        fontSize=7.6,
        leading=10.5,
        textColor=colors.HexColor("#475569"),
    )
    style_warn = ParagraphStyle(
        "CLWarn",
        parent=styles["Normal"],
        fontName=font_bold,
        fontSize=8.2,
        leading=11,
        textColor=_AMBER_TEXT,
    )

    project = bundle.project
    assumptions = project.assumptions
    val = bundle.valuation
    currency = assumptions.currency

    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=14 * mm,
        rightMargin=14 * mm,
        topMargin=14 * mm,
        bottomMargin=16 * mm,
        title=f"CapitalLens Decision Brief - {project.name}",
        author="CapitalLens Decision Support",
    )

    def _draw_footer(canvas: Any, _doc: Any) -> None:
        canvas.saveState()
        canvas.setFont(font_regular, 7.5)
        canvas.setFillColor(colors.HexColor("#64748B"))
        footer_left = (
            f"CapitalLens v{bundle.app_version} | "
            f"Generated {bundle.exported_at.strftime('%Y-%m-%d %H:%M UTC')}"
            + (" | HYPOTHETICAL CASE STUDY" if project.is_hypothetical else "")
        )
        canvas.drawString(14 * mm, 9 * mm, footer_left)
        canvas.drawRightString(A4[0] - 14 * mm, 9 * mm, f"Page {canvas.getPageNumber()}")
        canvas.restoreState()

    story: list[Any] = []

    # Header Banner
    banner_data = [
        [Paragraph(_xml_escape("CapitalLens — Executive Investment Decision Brief"), style_title)],
        [
            Paragraph(
                _xml_escape(
                    f"{project.name} ({project.code or 'Custom'}) | "
                    f"{project.category} | {project.organization_label}"
                ),
                style_sub,
            )
        ],
    ]
    banner_table = Table(banner_data, colWidths=[182 * mm])
    banner_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), _NAVY),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                ("TOPPADDING", (0, 0), (0, 0), 8),
                ("BOTTOMPADDING", (0, 1), (0, 1), 8),
            ]
        )
    )
    story.append(banner_table)
    story.append(Spacer(1, 5))

    if project.is_hypothetical:
        notice_tbl = Table(
            [
                [
                    Paragraph(
                        "HYPOTHETICAL CASE STUDY NOTICE: Figures evaluate a hypothetical "
                        "financial services organization for MAHE MBO649 academic research; "
                        "no confidential corporate data is used.",
                        style_warn,
                    )
                ]
            ],
            colWidths=[182 * mm],
        )
        notice_tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), _AMBER_BG),
                    ("BOX", (0, 0), (-1, -1), 0.75, _AMBER_BORDER),
                    ("LEFTPADDING", (0, 0), (-1, -1), 8),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        story.append(notice_tbl)
        story.append(Spacer(1, 6))

    # Decision Verdict Summary Box
    if bundle.decision is not None:
        dec = bundle.decision
        verdict_color = (
            _EMERALD if dec.verdict == "APPROVE" else _CRIMSON if dec.verdict == "REJECT" else _TEAL
        )
        dec_tbl = Table(
            [
                [
                    Paragraph(
                        f"<b>Verdict:</b> {_xml_escape(dec.verdict)} "
                        f"({_xml_escape(dec.status_label)})",
                        style_body,
                    ),
                    Paragraph(f"<b>Confidence:</b> {dec.confidence_score:.1f} / 100", style_body),
                ],
                [Paragraph(_xml_escape(dec.headline), style_body), ""],
                [Paragraph(_xml_escape(dec.executive_rationale), style_small), ""],
            ],
            colWidths=[132 * mm, 50 * mm],
        )
        dec_tbl.setStyle(
            TableStyle(
                [
                    ("SPAN", (0, 1), (1, 1)),
                    ("SPAN", (0, 2), (1, 2)),
                    ("BACKGROUND", (0, 0), (-1, -1), _LIGHT_BG),
                    ("LINEABOVE", (0, 0), (-1, 0), 2.2, verdict_color),
                    ("BOX", (0, 0), (-1, -1), 0.5, _BORDER),
                    ("LEFTPADDING", (0, 0), (-1, -1), 8),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        story.append(dec_tbl)
        story.append(Spacer(1, 6))

    # Executive KPI Table
    story.append(Paragraph("Key Capital Budgeting Metrics", style_h2))
    irr_text = (
        f"{format_pct(val.irr, 4)} ({val.irr_status})"
        if val.irr is not None
        else f"N/A ({val.irr_status})"
    )
    kpi_rows = [
        [
            "Initial Outlay (Y0)",
            format_currency(assumptions.initial_outlay, currency),
            "Horizon / Mode",
            f"{assumptions.horizon_years} yrs ({assumptions.mode})",
        ],
        [
            "Discount / Hurdle Rate",
            format_pct(val.discount_rate, 2),
            "Price Basis",
            f"{assumptions.price_basis.title()} "
            f"(Inflation {format_pct(assumptions.inflation_rate, 2)})",
        ],
        [
            "Net Present Value (NPV)",
            format_currency(val.npv, currency),
            "Profitability Index (PI)",
            f"{val.profitability_index:.4f}" if val.profitability_index is not None else "N/A",
        ],
        ["Internal Rate of Return (IRR)", irr_text, "Modified IRR (MIRR)", format_pct(val.mirr, 4)],
        [
            "Simple Payback",
            format_years(val.simple_payback_years),
            "Discounted Payback",
            format_years(val.discounted_payback_years),
        ],
        [
            "Total ROI (Undiscounted)",
            format_pct(val.total_roi, 2),
            "Annualized ROI",
            format_pct(val.annualized_roi, 2),
        ],
    ]
    kpi_tbl = Table(kpi_rows, colWidths=[44 * mm, 47 * mm, 44 * mm, 47 * mm])
    kpi_tbl.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, -1), font_regular),
                ("FONTNAME", (0, 0), (0, -1), font_bold),
                ("FONTNAME", (2, 0), (2, -1), font_bold),
                ("FONTSIZE", (0, 0), (-1, -1), 8.2),
                ("BACKGROUND", (0, 0), (0, -1), _LIGHT_BG),
                ("BACKGROUND", (2, 0), (2, -1), _LIGHT_BG),
                ("GRID", (0, 0), (-1, -1), 0.4, _BORDER),
                ("ALIGN", (1, 0), (1, -1), "RIGHT"),
                ("ALIGN", (3, 0), (3, -1), "RIGHT"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(kpi_tbl)
    story.append(Spacer(1, 6))

    # Chart 1: Cash flow & NPV profile
    cf_chart_buf = _render_cashflow_and_npv_chart(bundle)
    story.append(Image(cf_chart_buf, width=182 * mm, height=67 * mm))

    # Page 2: Cash Flow Schedule + Scenarios / Sensitivity
    story.append(PageBreak())
    story.append(Paragraph("Annual Cash Flow Schedule (Year 0 to Horizon)", style_h2))
    cf_table_data: list[list[str]] = [
        ["Period", "Gross Benefit", "OpEx", "Dep.", "Tax", "CapEx / NWC", "Net CF", "PV", "Cum. PV"]
    ]
    for row in val.cash_flows:
        capex_nwc = row.capex_outflow + row.delta_working_capital - row.terminal_value
        cf_table_data.append(
            [
                row.label,
                format_currency(row.gross_benefit, currency, 0),
                format_currency(row.operating_cost, currency, 0),
                format_currency(row.depreciation, currency, 0),
                format_currency(row.tax, currency, 0),
                format_currency(capex_nwc, currency, 0),
                format_currency(row.net_cash_flow, currency, 0),
                format_currency(row.present_value, currency, 0),
                format_currency(row.cumulative_present_value, currency, 0),
            ]
        )
    cf_tbl = Table(
        cf_table_data,
        colWidths=[16 * mm, 22 * mm, 20 * mm, 18 * mm, 18 * mm, 22 * mm, 22 * mm, 22 * mm, 22 * mm],
    )
    cf_tbl.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, 0), font_bold),
                ("FONTNAME", (0, 1), (-1, -1), font_regular),
                ("FONTSIZE", (0, 0), (-1, -1), 7.2),
                ("BACKGROUND", (0, 0), (-1, 0), _NAVY),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, _LIGHT_BG]),
                ("GRID", (0, 0), (-1, -1), 0.35, _BORDER),
                ("ALIGN", (1, 1), (-1, -1), "RIGHT"),
                ("TOPPADDING", (0, 0), (-1, -1), 3.5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
            ]
        )
    )
    story.append(cf_tbl)
    story.append(Spacer(1, 6))

    if bundle.scenarios is not None and bundle.scenarios.scenarios:
        story.append(
            Paragraph(
                f"Scenario Summary (Expected NPV: "
                f"{format_currency(bundle.scenarios.expected_npv, currency)} | "
                f"Std Dev: {format_currency(bundle.scenarios.npv_std_dev, currency)})",
                style_h2,
            )
        )
        sc_rows: list[list[str]] = [["Scenario", "Prob.", "NPV", "IRR", "PI", "Payback"]]
        for sc in bundle.scenarios.scenarios:
            sc_rows.append(
                [
                    sc.name,
                    format_pct(sc.probability, 1),
                    format_currency(sc.valuation.npv, currency),
                    format_pct(sc.valuation.irr, 2)
                    if sc.valuation.irr is not None
                    else sc.valuation.irr_status,
                    f"{sc.valuation.profitability_index:.3f}"
                    if sc.valuation.profitability_index is not None
                    else "N/A",
                    format_years(sc.valuation.simple_payback_years),
                ]
            )
        sc_tbl = Table(sc_rows, colWidths=[38 * mm, 22 * mm, 38 * mm, 32 * mm, 22 * mm, 30 * mm])
        sc_tbl.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (-1, 0), font_bold),
                    ("FONTNAME", (0, 1), (-1, -1), font_regular),
                    ("FONTSIZE", (0, 0), (-1, -1), 7.8),
                    ("BACKGROUND", (0, 0), (-1, 0), _TEAL),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, _LIGHT_BG]),
                    ("GRID", (0, 0), (-1, -1), 0.35, _BORDER),
                    ("ALIGN", (1, 1), (-1, -1), "RIGHT"),
                    ("TOPPADDING", (0, 0), (-1, -1), 3.5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
                ]
            )
        )
        story.append(sc_tbl)
        story.append(Spacer(1, 6))

    chart2_buf = _render_scenario_or_tornado_chart(bundle)
    if chart2_buf is not None:
        story.append(Image(chart2_buf, width=182 * mm, height=63 * mm))

    # Page 3: Break-Even, Monte Carlo, Decision Scorecard & Methodology
    story.append(PageBreak())
    if bundle.breakeven is not None and bundle.breakeven.items:
        story.append(Paragraph("Root-Solved Break-Even Analysis (NPV = 0)", style_h2))
        be_rows: list[list[str]] = [["Driver", "Base", "Break-Even", "Margin of Safety", "Status"]]
        for be in bundle.breakeven.items:
            is_rate = be.variable_key in ("discount_rate", "savings_realization_pct")
            be_rows.append(
                [
                    be.variable_label,
                    format_pct(be.base_value, 2)
                    if is_rate
                    else format_currency(be.base_value, currency),
                    (
                        format_pct(be.break_even_value, 2)
                        if is_rate
                        else format_currency(be.break_even_value, currency)
                    )
                    if be.break_even_value is not None
                    else "N/A",
                    format_pct(be.margin_of_safety_pct, 2),
                    "Solved" if be.achieved else "Unbounded",
                ]
            )
        be_tbl = Table(be_rows, colWidths=[52 * mm, 36 * mm, 36 * mm, 34 * mm, 24 * mm])
        be_tbl.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (-1, 0), font_bold),
                    ("FONTNAME", (0, 1), (-1, -1), font_regular),
                    ("FONTSIZE", (0, 0), (-1, -1), 7.8),
                    ("BACKGROUND", (0, 0), (-1, 0), _NAVY),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, _LIGHT_BG]),
                    ("GRID", (0, 0), (-1, -1), 0.35, _BORDER),
                    ("ALIGN", (1, 1), (3, -1), "RIGHT"),
                    ("TOPPADDING", (0, 0), (-1, -1), 3.5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
                ]
            )
        )
        story.append(be_tbl)
        story.append(Spacer(1, 5))

    if bundle.monte_carlo is not None:
        mc = bundle.monte_carlo
        story.append(
            Paragraph(
                f"Monte Carlo Risk Simulation (Seed {mc.seed}, "
                f"{mc.iterations:,} runs, {mc.correlation_mode})",
                style_h2,
            )
        )
        mc_tbl = Table(
            [
                [
                    "Mean NPV",
                    format_currency(mc.mean_npv, currency),
                    "P(NPV > 0)",
                    format_pct(mc.prob_npv_positive, 2),
                ],
                [
                    "Median NPV (P50)",
                    format_currency(mc.median_npv, currency),
                    "P(IRR > Hurdle)",
                    format_pct(mc.prob_irr_above_hurdle, 2),
                ],
                [
                    "VaR (5%)",
                    format_currency(mc.var_5_pct, currency),
                    "CVaR (5%)",
                    format_currency(mc.cvar_5_pct, currency),
                ],
            ],
            colWidths=[42 * mm, 49 * mm, 42 * mm, 49 * mm],
        )
        mc_tbl.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (-1, -1), font_regular),
                    ("FONTNAME", (0, 0), (0, -1), font_bold),
                    ("FONTNAME", (2, 0), (2, -1), font_bold),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("BACKGROUND", (0, 0), (0, -1), _LIGHT_BG),
                    ("BACKGROUND", (2, 0), (2, -1), _LIGHT_BG),
                    ("GRID", (0, 0), (-1, -1), 0.35, _BORDER),
                    ("ALIGN", (1, 0), (1, -1), "RIGHT"),
                    ("ALIGN", (3, 0), (3, -1), "RIGHT"),
                    ("TOPPADDING", (0, 0), (-1, -1), 3.5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
                ]
            )
        )
        story.append(mc_tbl)
        story.append(Paragraph(_xml_escape(mc.disclaimer), style_small))
        story.append(Spacer(1, 5))

    if bundle.decision is not None:
        dec = bundle.decision
        story.append(Paragraph("Explainable Decision Criteria Scorecard", style_h2))
        crit_rows: list[list[str]] = [
            ["Criterion", "Actual", "Threshold", "Weight", "Score", "Status"]
        ]
        for crit in dec.criteria:
            crit_rows.append(
                [
                    crit.label,
                    crit.actual_display,
                    crit.threshold_display,
                    format_pct(crit.weight, 0),
                    f"{crit.score:.1f}",
                    "PASS" if crit.passed else "FAIL",
                ]
            )
        crit_tbl = Table(
            crit_rows, colWidths=[52 * mm, 38 * mm, 38 * mm, 18 * mm, 18 * mm, 18 * mm]
        )
        crit_tbl.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (-1, 0), font_bold),
                    ("FONTNAME", (0, 1), (-1, -1), font_regular),
                    ("FONTSIZE", (0, 0), (-1, -1), 7.8),
                    ("BACKGROUND", (0, 0), (-1, 0), _TEAL),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, _LIGHT_BG]),
                    ("GRID", (0, 0), (-1, -1), 0.35, _BORDER),
                    ("ALIGN", (3, 1), (4, -1), "RIGHT"),
                    ("ALIGN", (5, 1), (5, -1), "CENTER"),
                    ("TOPPADDING", (0, 0), (-1, -1), 3.5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
                ]
            )
        )
        story.append(crit_tbl)
        story.append(Spacer(1, 5))

        if dec.key_risks:
            story.append(
                Paragraph(
                    "<b>Key Risks &amp; Contradictions:</b> "
                    + _xml_escape("; ".join(dec.key_risks + dec.contradictory_indicators)),
                    style_small,
                )
            )
        if dec.recommended_actions:
            story.append(
                Paragraph(
                    "<b>Recommended Management Actions:</b> "
                    + _xml_escape("; ".join(dec.recommended_actions)),
                    style_small,
                )
            )
        story.append(Spacer(1, 4))

    # Methodology & Warnings Box
    warnings_list = list(val.warnings)
    if val.irr_warning:
        warnings_list.append(val.irr_warning)
    if bundle.wacc and bundle.wacc.warnings:
        warnings_list.extend(bundle.wacc.warnings)
    if not warnings_list:
        warnings_list.append(
            "No structural cash-flow or multi-root IRR anomalies detected for this evaluation."
        )

    story.append(Paragraph("Methodology, Governance & Warnings", style_h2))
    meth_text = (
        f"CapitalLens v{bundle.app_version} evaluates capital budgets using discounted cash flow "
        f"(NPV = Sum CF_t / (1+r)^t), multi-root-safe polynomial/bracketed IRR detection, "
        f"explicit-rate MIRR, and root-solved break-even analysis. Academic reference: MAHE MBA "
        f"Finance (Sem 4, MBO649 Capstone Project, Track 2B, Student: Sweta Kumari). "
        f"Warnings: {'; '.join(warnings_list)}"
    )
    story.append(Paragraph(_xml_escape(meth_text), style_small))

    doc.build(story, onFirstPage=_draw_footer, onLaterPages=_draw_footer)
    return buffer.getvalue()
