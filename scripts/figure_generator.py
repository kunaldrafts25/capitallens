"""Publication-quality academic figures for CapitalLens (PNG 300 DPI + SVG)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import FuncFormatter


def format_inr_lakhs(val: float, _pos: Any = None) -> str:
    """Format INR values cleanly in Lakhs (e.g. ₹2.04L, -₹6.98L) for chart axes."""
    lakhs = val / 100_000.0
    if abs(lakhs) >= 100:
        return f"₹{lakhs:,.0f}L" if lakhs >= 0 else f"-₹{abs(lakhs):,.0f}L"
    return f"₹{lakhs:.1f}L" if lakhs >= 0 else f"-₹{abs(lakhs):.1f}L"


def format_inr_compact(val: float) -> str:
    """Compact Indian-style INR label for bar annotations."""
    sign = "-" if val < 0 else ""
    v = abs(val)
    if v >= 100_000:
        return f"{sign}₹{v / 100_000:.2f}L"
    return f"{sign}₹{v:,.0f}"


def _apply_academic_style() -> None:
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 9.5,
            "axes.titlesize": 11,
            "axes.titleweight": "bold",
            "axes.labelsize": 9.5,
            "axes.edgecolor": "#CBD5E1",
            "axes.linewidth": 0.9,
            "grid.color": "#E2E8F0",
            "grid.linestyle": "--",
            "grid.linewidth": 0.7,
            "figure.facecolor": "#FFFFFF",
            "axes.facecolor": "#FFFFFF",
        }
    )


def _save_both(fig: plt.Figure, out_dir: Path, stem: str) -> list[str]:
    out_dir.mkdir(parents=True, exist_ok=True)
    png_path = out_dir / f"{stem}.png"
    svg_path = out_dir / f"{stem}.svg"
    fig.savefig(png_path, dpi=300, bbox_inches="tight", facecolor="#FFFFFF")
    fig.savefig(svg_path, format="svg", bbox_inches="tight", facecolor="#FFFFFF")
    plt.close(fig)
    return [str(png_path), str(svg_path)]


def generate_cash_flow_figure(
    base_rows: list[dict[str, Any]],
    mode_b_rows: list[dict[str, Any]],
    base_summary: dict[str, Any],
    out_dir: Path,
) -> list[str]:
    """Fig 1: Annual & Cumulative Cash Flow + Discounted PV Profile."""
    _apply_academic_style()
    periods = np.array([int(r["period"]) for r in base_rows])
    labels = [f"Y{p}" for p in periods]
    ncf_a = np.array([float(r["net_cash_flow"]) for r in base_rows])
    pv_a = np.array([float(r["present_value"]) for r in base_rows])
    cum_cf_a = np.array([float(r["cumulative_cash_flow"]) for r in base_rows])
    cum_pv_a = np.array([float(r["cumulative_present_value"]) for r in base_rows])
    ncf_b = np.array([float(r["net_cash_flow"]) for r in mode_b_rows])

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.5, 5.2))
    width = 0.27

    ax1.bar(periods - width, ncf_a, width=width, color="#0F172A", label="Mode A Net CF")
    ax1.bar(periods, pv_a, width=width, color="#0F766E", label="Mode A Discounted PV (12%)")
    ax1.bar(
        periods + width,
        ncf_b,
        width=width,
        color="#3B82F6",
        alpha=0.88,
        label="Mode B Detailed FCF",
    )
    ax1.axhline(0, color="#64748B", linewidth=1.0)
    ax1.set_xticks(periods)
    ax1.set_xticklabels(labels)
    ax1.yaxis.set_major_formatter(FuncFormatter(format_inr_lakhs))
    ax1.set_title("Annual Cash Flows & Present Value (Mode A vs Mode B)")
    ax1.set_xlabel("Evaluation Period")
    ax1.set_ylabel("Cash Flow / Present Value (INR)")
    ax1.grid(axis="y", alpha=0.8)
    ax1.legend(frameon=True, fontsize=8.5, loc="lower right")

    ax2.plot(
        periods,
        cum_cf_a,
        marker="o",
        linewidth=2.2,
        color="#0F172A",
        label="Cumulative Undiscounted CF",
    )
    ax2.plot(
        periods,
        cum_pv_a,
        marker="s",
        linewidth=2.2,
        color="#0F766E",
        label="Cumulative Discounted PV (12%)",
    )
    ax2.axhline(
        0, color="#DC2626", linestyle="--", linewidth=1.1, label="Break-Even Threshold (₹0)"
    )

    spb = base_summary.get("simple_payback_years")
    dpb = base_summary.get("discounted_payback_years")
    if spb is not None:
        ax2.scatter([spb], [0.0], color="#0F172A", zorder=5, s=60)
        ax2.annotate(
            f"Simple Payback\n{spb:.2f} yrs",
            xy=(spb, 0.0),
            xytext=(spb - 0.9, 550_000),
            arrowprops={"arrowstyle": "->", "color": "#0F172A", "lw": 1.0},
            fontsize=8.5,
            fontweight="bold",
            color="#0F172A",
        )
    if dpb is not None:
        ax2.scatter([dpb], [0.0], color="#0F766E", zorder=5, s=60)
        ax2.annotate(
            f"Discounted Payback\n{dpb:.2f} yrs",
            xy=(dpb, 0.0),
            xytext=(dpb - 1.0, -750_000),
            arrowprops={"arrowstyle": "->", "color": "#0F766E", "lw": 1.0},
            fontsize=8.5,
            fontweight="bold",
            color="#0F766E",
        )

    ax2.set_xticks(periods)
    ax2.set_xticklabels(labels)
    ax2.yaxis.set_major_formatter(FuncFormatter(format_inr_lakhs))
    ax2.set_title("Cumulative Cash Flow & Payback Trajectory (Mode A)")
    ax2.set_xlabel("Evaluation Period")
    ax2.set_ylabel("Cumulative Cash Flow / PV (INR)")
    ax2.grid(True, alpha=0.8)
    ax2.legend(frameon=True, fontsize=8.5, loc="upper left")

    fig.suptitle(
        "CapitalLens — Cash Flow & Discounted Payback Profile "
        "(Hypothetical Financial Services Case)",
        fontsize=12.5,
        fontweight="bold",
        y=1.02,
    )
    fig.tight_layout()
    return _save_both(fig, out_dir, "fig1_cash_flow_and_pv_profile")


def generate_scenario_figure(scenario_res: dict[str, Any], out_dir: Path) -> list[str]:
    """Fig 2: Scenario NPV & IRR Comparison."""
    _apply_academic_style()
    items = scenario_res["scenarios"]
    names = [f"{s['name']}\n(p={s['probability']:.0%})" for s in items]
    npvs = [float(s["valuation"]["npv"]) for s in items]
    irrs = [
        (float(s["valuation"]["irr"]) * 100.0) if s["valuation"]["irr"] is not None else 0.0
        for s in items
    ]
    hurdle = float(items[0]["valuation"]["discount_rate"]) * 100.0
    expected_npv = float(scenario_res["expected_npv"])
    std_npv = float(scenario_res["npv_std_dev"])

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.8, 4.9))
    colors_npv = ["#DC2626" if v < 0 else "#0F766E" for v in npvs]
    bars1 = ax1.bar(names, npvs, color=colors_npv, width=0.52)
    ax1.axhline(0, color="#475569", linewidth=1.0)
    ax1.axhline(
        expected_npv,
        color="#1D4ED8",
        linestyle="--",
        linewidth=1.5,
        label=f"E[NPV] = {format_inr_compact(expected_npv)} (σ = {format_inr_compact(std_npv)})",
    )
    for bar, v in zip(bars1, npvs, strict=False):
        y_pos = v + (60_000 if v >= 0 else -110_000)
        ax1.text(
            bar.get_x() + bar.get_width() / 2.0,
            y_pos,
            format_inr_compact(v),
            ha="center",
            va="bottom" if v >= 0 else "top",
            fontsize=9,
            fontweight="bold",
        )
    ax1.set_ylim(min(npvs) - 280_000, max(npvs) + 250_000)
    ax1.yaxis.set_major_formatter(FuncFormatter(format_inr_lakhs))
    ax1.set_title("Scenario NPV Distribution & Expected Value")
    ax1.set_ylabel("Net Present Value (INR)")
    ax1.grid(axis="y", alpha=0.8)
    ax1.legend(frameon=True, fontsize=8.5, loc="upper left")

    colors_irr = ["#94A3B8" if r < hurdle else "#0F766E" for r in irrs]
    bars2 = ax2.bar(names, irrs, color=colors_irr, width=0.52)
    ax2.axhline(
        hurdle,
        color="#B45309",
        linestyle="--",
        linewidth=1.6,
        label=f"Hurdle Rate ({hurdle:.2f}%)",
    )
    for bar, r in zip(bars2, irrs, strict=False):
        ax2.text(
            bar.get_x() + bar.get_width() / 2.0,
            r + 0.8,
            f"{r:.2f}%",
            ha="center",
            va="bottom",
            fontsize=9,
            fontweight="bold",
        )
    ax2.set_ylim(0, max(irrs) + 5.0)
    ax2.set_title("Scenario IRR vs Corporate Hurdle Rate")
    ax2.set_ylabel("Internal Rate of Return (%)")
    ax2.grid(axis="y", alpha=0.8)
    ax2.legend(frameon=True, fontsize=8.5, loc="upper left")

    fig.suptitle(
        "CapitalLens — Scenario Analysis (Hypothetical Pricing Operations Automation)",
        fontsize=12.5,
        fontweight="bold",
        y=1.02,
    )
    fig.tight_layout()
    return _save_both(fig, out_dir, "fig2_scenario_npv_irr_comparison")


def generate_sensitivity_figure(
    tornado_items: list[dict[str, Any]],
    two_way: dict[str, Any],
    out_dir: Path,
) -> list[str]:
    """Fig 3: Tornado 1-Way Sensitivity & 2-Way NPV Heatmap."""
    _apply_academic_style()
    items = sorted(tornado_items, key=lambda x: float(x["swing_abs"]))
    labels = [x["variable_label"] for x in items]
    base_npv = float(items[0]["base_npv"]) if items else 0.0
    lows = [float(x["low_npv"]) for x in items]
    highs = [float(x["high_npv"]) for x in items]

    fig, (ax1, ax2) = plt.subplots(
        1, 2, figsize=(14.4, 5.4), gridspec_kw={"width_ratios": [1.0, 1.25]}
    )

    y_pos = np.arange(len(items))
    for i, (lo, hi) in enumerate(zip(lows, highs, strict=False)):
        left_val = min(lo, hi)
        right_val = max(lo, hi)
        if left_val < base_npv:
            ax1.barh(
                y_pos[i],
                base_npv - left_val,
                left=left_val,
                height=0.52,
                color="#DC2626",
                alpha=0.85,
                label="Downside (-20%)" if i == len(items) - 1 else "",
            )
        if right_val > base_npv:
            ax1.barh(
                y_pos[i],
                right_val - base_npv,
                left=base_npv,
                height=0.52,
                color="#0F766E",
                alpha=0.88,
                label="Upside (+20%)" if i == len(items) - 1 else "",
            )
        swing = abs(hi - lo)
        ax1.text(
            right_val + 45_000,
            y_pos[i],
            f"Swing: {format_inr_compact(swing)}",
            va="center",
            fontsize=8.2,
            color="#0F172A",
        )

    ax1.axvline(
        base_npv,
        color="#0F172A",
        linewidth=1.4,
        linestyle="-",
        label=f"Base NPV ({format_inr_compact(base_npv)})",
    )
    ax1.axvline(0.0, color="#64748B", linewidth=1.0, linestyle="--", label="NPV = ₹0")
    ax1.set_yticks(y_pos)
    ax1.set_yticklabels(labels)
    ax1.set_xlim(min(lows) - 200_000, max(highs) + 550_000)
    ax1.xaxis.set_major_formatter(FuncFormatter(format_inr_lakhs))
    ax1.set_title("One-Way Tornado Sensitivity (±20%)")
    ax1.set_xlabel("NPV Impact (INR)")
    ax1.grid(axis="x", alpha=0.8)
    ax1.legend(frameon=True, fontsize=8, loc="lower right")

    mat = np.array(two_way["npv_matrix"], dtype=float)
    x_vals = [float(x) * 100.0 for x in two_way["x_values"]]
    y_vals = [float(y) / 100_000.0 for y in two_way["y_values"]]
    vmax = float(np.max(np.abs(mat)))
    im = ax2.imshow(mat, cmap="RdYlGn", vmin=-vmax, vmax=vmax, aspect="auto", origin="lower")
    ax2.set_xticks(np.arange(len(x_vals)))
    ax2.set_xticklabels([f"{x:.0f}%" for x in x_vals])
    ax2.set_yticks(np.arange(len(y_vals)))
    ax2.set_yticklabels([f"₹{y:.1f}L" for y in y_vals])
    ax2.set_xlabel("Discount / Hurdle Rate (%)")
    ax2.set_ylabel("Annual Gross Savings (₹ Lakhs)")
    ax2.set_title("Two-Way NPV Heatmap (Gross Savings vs Discount Rate)")

    for r_i in range(mat.shape[0]):
        for c_j in range(mat.shape[1]):
            val_l = mat[r_i, c_j] / 100_000.0
            txt_color = "#FFFFFF" if abs(mat[r_i, c_j]) > 0.62 * vmax else "#0F172A"
            ax2.text(
                c_j,
                r_i,
                f"{val_l:+.1f}L",
                ha="center",
                va="center",
                fontsize=7.2,
                fontweight="bold" if abs(val_l) < 0.5 else "normal",
                color=txt_color,
            )

    cbar = fig.colorbar(im, ax=ax2, fraction=0.045, pad=0.03)
    cbar.ax.yaxis.set_major_formatter(FuncFormatter(format_inr_lakhs))
    cbar.set_label("NPV (INR)")

    fig.suptitle(
        "CapitalLens — Sensitivity & Break-Even Surface (Hypothetical Case Study)",
        fontsize=12.5,
        fontweight="bold",
        y=1.02,
    )
    fig.tight_layout()
    return _save_both(fig, out_dir, "fig3_sensitivity_tornado_and_heatmap")


def generate_monte_carlo_figure(mc_res: dict[str, Any], out_dir: Path) -> list[str]:
    """Fig 4: Monte Carlo NPV Histogram & Cumulative S-Curve."""
    _apply_academic_style()
    hist = mc_res["histogram"]
    cdf = mc_res["cdf_curve"]
    pct = mc_res["percentiles"]

    bin_starts = np.array([float(b["bin_start"]) for b in hist])
    bin_ends = np.array([float(b["bin_end"]) for b in hist])
    counts = np.array([int(b["count"]) for b in hist])
    widths = bin_ends - bin_starts
    mids = 0.5 * (bin_starts + bin_ends)
    colors = ["#DC2626" if m <= 0 else "#0F766E" for m in mids]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.6, 5.1))
    ax1.bar(
        bin_starts,
        counts,
        width=widths * 0.94,
        align="edge",
        color=colors,
        edgecolor="#FFFFFF",
        linewidth=0.5,
    )
    ax1.axvline(0.0, color="#0F172A", linestyle="--", linewidth=1.4, label="Break-Even (NPV = ₹0)")
    ax1.axvline(
        float(mc_res["mean_npv"]),
        color="#1D4ED8",
        linestyle="-",
        linewidth=1.5,
        label=f"Mean = {format_inr_compact(mc_res['mean_npv'])}",
    )
    ax1.axvline(
        float(mc_res["var_5_pct"]),
        color="#B45309",
        linestyle=":",
        linewidth=1.7,
        label=f"VaR (5%) = {format_inr_compact(mc_res['var_5_pct'])}",
    )

    stats_text = (
        f"Runs: {mc_res['iterations']:,} (seed={mc_res['seed']})\n"
        f"P(NPV > 0): {mc_res['prob_npv_positive']:.1%}\n"
        f"P(IRR > Hurdle): {mc_res['prob_irr_above_hurdle']:.1%}\n"
        f"Median (P50): {format_inr_compact(pct['p50'])}\n"
        f"CVaR (5%): {format_inr_compact(mc_res['cvar_5_pct'])}"
    )
    ax1.text(
        0.03,
        0.95,
        stats_text,
        transform=ax1.transAxes,
        va="top",
        fontsize=8.3,
        bbox={"boxstyle": "round,pad=0.45", "facecolor": "#F8FAFC", "edgecolor": "#CBD5E1"},
    )
    ax1.xaxis.set_major_formatter(FuncFormatter(format_inr_lakhs))
    ax1.set_title("Monte Carlo Simulated NPV Distribution")
    ax1.set_xlabel("Simulated Net Present Value (INR)")
    ax1.set_ylabel("Simulation Count")
    ax1.grid(axis="y", alpha=0.8)
    ax1.legend(frameon=True, fontsize=8, loc="upper right")

    cdf_x = np.array([float(pt["value"]) for pt in cdf])
    cdf_y = np.array([float(pt["cumulative_prob"]) for pt in cdf])
    ax2.plot(cdf_x, cdf_y, color="#0F172A", linewidth=2.2, label="Empirical CDF")
    ax2.axvline(
        0.0,
        color="#DC2626",
        linestyle="--",
        linewidth=1.3,
        label=f"P(NPV <= 0) = {1.0 - mc_res['prob_npv_positive']:.1%}",
    )
    for lbl, val, prob in [
        ("P5", pct["p5"], 0.05),
        ("P50", pct["p50"], 0.50),
        ("P95", pct["p95"], 0.95),
    ]:
        ax2.scatter([val], [prob], color="#0F766E", zorder=5, s=45)
        ax2.annotate(
            f"{lbl}: {format_inr_compact(val)}",
            xy=(val, prob),
            xytext=(6, -4),
            textcoords="offset points",
            fontsize=8.2,
        )
    ax2.xaxis.set_major_formatter(FuncFormatter(format_inr_lakhs))
    ax2.set_ylim(0, 1.03)
    ax2.set_title("Cumulative Probability S-Curve (Conditional on Input Distributions)")
    ax2.set_xlabel("Net Present Value (INR)")
    ax2.set_ylabel("Cumulative Probability")
    ax2.grid(True, alpha=0.8)
    ax2.legend(frameon=True, fontsize=8.3, loc="lower right")

    fig.suptitle(
        "CapitalLens — Monte Carlo Risk Simulation (Hypothetical Case Study, Seed = 42)",
        fontsize=12.5,
        fontweight="bold",
        y=1.02,
    )
    fig.tight_layout()
    return _save_both(fig, out_dir, "fig4_monte_carlo_npv_risk")


def generate_irr_limitations_figure(irr_cases: list[dict[str, Any]], out_dir: Path) -> list[str]:
    """Fig 5: Academic IRR Limitations — Multiple IRRs, Timing Crossover, Scale & No-Real-IRR."""
    _apply_academic_style()
    by_id = {c["case_id"]: c for c in irr_cases}
    rates = np.linspace(0.0, 0.35, 180)

    def npv_curve(cfs: list[float], r_arr: np.ndarray) -> np.ndarray:
        return np.array([sum(cf / ((1.0 + r) ** t) for t, cf in enumerate(cfs)) for r in r_arr])

    fig, axes = plt.subplots(2, 2, figsize=(13.6, 9.2))
    ax_mr, ax_tc, ax_sd, ax_nr = axes.flat

    # Panel A: Multiple IRRs [-100, +230, -132]
    mr = by_id["multiple_roots"]
    mr_cfs = [float(x) for x in mr["options"][0]["cash_flows"]]
    mr_rates = np.linspace(0.02, 0.28, 200)
    ax_mr.plot(mr_rates * 100.0, npv_curve(mr_cfs, mr_rates), color="#0F172A", linewidth=2.2)
    ax_mr.axhline(0.0, color="#64748B", linestyle="--", linewidth=1.0)
    for r_root in mr["options"][0]["valuation"]["irr_roots"]:
        ax_mr.scatter([r_root * 100.0], [0.0], color="#DC2626", s=65, zorder=5)
        ax_mr.annotate(
            f"Root: {r_root:.0%}",
            xy=(r_root * 100.0, 0.0),
            xytext=(r_root * 100.0 - 2.0, 0.14),
            fontsize=8.5,
            fontweight="bold",
            color="#DC2626",
        )
    ax_mr.set_title("Case 1: Multiple IRRs [-100, +230, -132]")
    ax_mr.set_xlabel("Discount Rate (%)")
    ax_mr.set_ylabel("NPV")
    ax_mr.grid(True, alpha=0.8)

    # Panel B: Timing & Fisher Crossover
    tc = by_id["timing_crossover"]
    cf_a = [float(x) for x in tc["options"][0]["cash_flows"]]
    cf_b = [float(x) for x in tc["options"][1]["cash_flows"]]
    ax_tc.plot(
        rates * 100.0,
        npv_curve(cf_a, rates),
        color="#1D4ED8",
        linewidth=2.1,
        label=tc["options"][0]["label"],
    )
    ax_tc.plot(
        rates * 100.0,
        npv_curve(cf_b, rates),
        color="#0F766E",
        linewidth=2.1,
        label=tc["options"][1]["label"],
    )
    ax_tc.axhline(0.0, color="#64748B", linestyle="--", linewidth=1.0)
    cross = tc.get("crossover_rate")
    if cross is not None:
        cross_npv = float(sum(cf / ((1.0 + cross) ** t) for t, cf in enumerate(cf_a)))
        ax_tc.scatter([cross * 100.0], [cross_npv], color="#B45309", s=70, zorder=6)
        ax_tc.annotate(
            f"Fisher Crossover\n{cross:.2%}",
            xy=(cross * 100.0, cross_npv),
            xytext=(cross * 100.0 + 2.5, cross_npv + 120_000),
            arrowprops={"arrowstyle": "->", "color": "#B45309"},
            fontsize=8.5,
            fontweight="bold",
            color="#B45309",
        )
    ax_tc.yaxis.set_major_formatter(FuncFormatter(format_inr_lakhs))
    ax_tc.set_title("Case 4: Cash Flow Timing & Fisher Crossover")
    ax_tc.set_xlabel("Discount Rate (%)")
    ax_tc.set_ylabel("NPV (INR)")
    ax_tc.grid(True, alpha=0.8)
    ax_tc.legend(frameon=True, fontsize=8, loc="upper right")

    # Panel C: Scale Disparity & Ranking Conflict (NPV vs IRR)
    sd = by_id["scale_disparity"]
    opt_labels = ["Option A\n(₹1L Outlay)", "Option B\n(₹10L Outlay)", "Incremental\n(B - A)"]
    inc_cfs = [
        float(b - a)
        for a, b in zip(
            sd["options"][0]["cash_flows"], sd["options"][1]["cash_flows"], strict=False
        )
    ]
    sd_npvs = [
        float(sd["options"][0]["valuation"]["npv"]),
        float(sd["options"][1]["valuation"]["npv"]),
        float(sum(cf / ((1.0 + sd["discount_rate"]) ** t) for t, cf in enumerate(inc_cfs))),
    ]
    sd_irrs = [
        float(sd["options"][0]["valuation"]["irr"]) * 100.0,
        float(sd["options"][1]["valuation"]["irr"]) * 100.0,
        (inc_cfs[1] / abs(inc_cfs[0]) - 1.0) * 100.0,
    ]
    x_idx = np.arange(3)
    b1 = ax_sd.bar(x_idx - 0.18, sd_npvs, width=0.35, color="#0F766E", label="NPV @ 10% (INR)")
    ax_sd.yaxis.set_major_formatter(FuncFormatter(format_inr_lakhs))
    ax_sd_r = ax_sd.twinx()
    b2 = ax_sd_r.bar(
        x_idx + 0.18, sd_irrs, width=0.35, color="#1D4ED8", alpha=0.82, label="IRR (%)"
    )
    h_line = ax_sd_r.axhline(
        10.0, color="#B45309", linestyle="--", linewidth=1.2, label="10% Hurdle"
    )
    ax_sd.set_xticks(x_idx)
    ax_sd.set_xticklabels(opt_labels)
    ax_sd.set_title("Case 3: Scale Disparity & Incremental (B - A) Resolution")
    ax_sd.set_ylabel("NPV (INR)", color="#0F766E")
    ax_sd_r.set_ylabel("IRR (%)", color="#1D4ED8")
    ax_sd_r.set_ylim(0, max(sd_irrs) * 1.25)
    ax_sd.grid(axis="y", alpha=0.7)
    ax_sd.legend(
        handles=[b1, b2, h_line],
        labels=["NPV @ 10% (INR)", "IRR (%)", "10% Hurdle"],
        frameon=True,
        fontsize=7.8,
        loc="upper right",
    )

    # Panel D: No Real IRR vs Negative IRR NPV Profiles
    nr = by_id["no_real_irr"]
    neg = by_id["negative_irr"]
    nr_cfs = [float(x) for x in nr["options"][0]["cash_flows"]]
    neg_cfs = [float(x) for x in neg["options"][0]["cash_flows"]]
    r_wide = np.linspace(-0.20, 0.35, 200)
    ax_nr.plot(
        r_wide * 100.0,
        npv_curve(nr_cfs, r_wide),
        color="#0F766E",
        linewidth=2.2,
        label="No Real IRR (NPV > 0 everywhere)",
    )
    ax_nr.plot(
        r_wide * 100.0,
        npv_curve(neg_cfs, r_wide),
        color="#DC2626",
        linewidth=2.2,
        label="Negative IRR (Underperforming)",
    )
    ax_nr.axhline(0.0, color="#0F172A", linestyle="--", linewidth=1.0)
    neg_irr = neg["options"][0]["valuation"]["irr"]
    if neg_irr is not None:
        ax_nr.scatter([neg_irr * 100.0], [0.0], color="#DC2626", s=60, zorder=5)
        ax_nr.annotate(
            f"Neg IRR: {neg_irr:.2%}",
            xy=(neg_irr * 100.0, 0.0),
            xytext=(neg_irr * 100.0 + 4.5, 95_000),
            arrowprops={"arrowstyle": "->", "color": "#DC2626", "lw": 1.0},
            fontsize=8.5,
            fontweight="bold",
            color="#DC2626",
        )
    ax_nr.yaxis.set_major_formatter(FuncFormatter(format_inr_lakhs))
    ax_nr.set_title("Cases 2 & 6: No Real IRR vs Negative IRR Profiles")
    ax_nr.set_xlabel("Discount Rate (%)")
    ax_nr.set_ylabel("NPV (INR)")
    ax_nr.grid(True, alpha=0.8)
    ax_nr.legend(frameon=True, fontsize=8, loc="upper right")

    fig.suptitle(
        "CapitalLens — IRR Limitations Laboratory (NPV Profiles & Crossover Analysis)",
        fontsize=13,
        fontweight="bold",
        y=1.01,
    )
    fig.tight_layout()
    return _save_both(fig, out_dir, "fig5_irr_limitations_profiles")
