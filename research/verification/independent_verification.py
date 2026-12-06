"""Independent Mathematical Verification & Cross-Reconciliation for CapitalLens.

This module provides a completely independent reference implementation of all
capital budgeting, annuity break-even, CAPM/WACC, scenario, Fisher crossover,
and IRR polynomial/SciPy root-finding mathematics WITHOUT importing ``app.finance``
or ``app.simulation`` in any reference calculation function.

Usage:
    python research/verification/independent_verification.py --self-check
    python research/verification/independent_verification.py --reconcile
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
import numpy_financial as npf
from scipy.optimize import brentq

ROOT_DIR = Path(__file__).resolve().parents[2]
RESEARCH_DIR = ROOT_DIR / "research"
DATASETS_DIR = RESEARCH_DIR / "datasets"
ASSUMPTIONS_PATH = RESEARCH_DIR / "assumptions" / "case_study_assumptions.json"
REPORT_PATH = RESEARCH_DIR / "verification" / "reconciliation_report.json"


@dataclass(frozen=True)
class IndependentValuation:
    """Reference valuation metrics computed strictly via independent formulas."""

    cash_flows: list[float]
    discount_rate: float
    npv_direct: float
    npv_npf: float
    irr: float | None
    irr_npf: float | None
    irr_status: str
    irr_roots: list[float]
    sign_changes_count: int
    mirr: float | None
    mirr_npf: float | None
    pv_of_inflows: float
    pv_of_outflows: float
    profitability_index: float | None
    simple_payback_years: float | None
    discounted_payback_years: float | None
    total_roi: float | None
    annualized_roi: float | None


def count_sign_changes(cash_flows: list[float], tol: float = 1e-12) -> int:
    """Count sign reversals across non-zero entries in chronological cash flows."""
    signs = [1 if cf > tol else -1 for cf in cash_flows if abs(cf) > tol]
    if len(signs) < 2:
        return 0
    return sum(1 for a, b in zip(signs, signs[1:], strict=False) if a != b)


def independent_npv(cash_flows: list[float], rate: float) -> tuple[float, float]:
    """Compute NPV independently via direct discounting and numpy_financial.npv."""
    if rate <= -1.0:
        raise ValueError(f"Discount rate must be > -1.0, got {rate}")
    direct = sum(cf / ((1.0 + rate) ** t) for t, cf in enumerate(cash_flows))
    via_npf = float(npf.npv(rate, cash_flows))
    if not math.isclose(direct, via_npf, rel_tol=1e-9, abs_tol=1e-7):
        raise AssertionError(
            f"Direct NPV ({direct}) diverged from npf.npv ({via_npf}) at rate={rate}"
        )
    return float(direct), via_npf


def closed_form_annuity_npv(
    initial_outlay: float,
    annual_net_cf: float,
    rate: float,
    horizon_years: int,
    residual_value: float = 0.0,
) -> float:
    """Compute Mode A uniform annuity NPV using pure closed-form financial math."""
    if rate <= -1.0:
        raise ValueError("rate must exceed -1.0")
    if horizon_years < 1:
        raise ValueError("horizon_years must be >= 1")
    if abs(rate) < 1e-12:
        pv_annuity = annual_net_cf * horizon_years
    else:
        annuity_factor = (1.0 - (1.0 + rate) ** (-horizon_years)) / rate
        pv_annuity = annual_net_cf * annuity_factor
    pv_residual = residual_value / ((1.0 + rate) ** horizon_years)
    return float(-initial_outlay + pv_annuity + pv_residual)


def closed_form_breakeven_gross_savings(
    initial_outlay: float,
    annual_operating_cost: float,
    discount_rate: float,
    horizon_years: int,
    residual_value: float = 0.0,
) -> tuple[float, float]:
    """Return (breakeven_net_cf, breakeven_gross_savings) via exact annuity inversion."""
    if abs(discount_rate) < 1e-12:
        annuity_factor = float(horizon_years)
    else:
        annuity_factor = (1.0 - (1.0 + discount_rate) ** (-horizon_years)) / discount_rate
    pv_residual = residual_value / ((1.0 + discount_rate) ** horizon_years)
    breakeven_net_cf = (initial_outlay - pv_residual) / annuity_factor
    breakeven_gross_savings = breakeven_net_cf + annual_operating_cost
    return float(breakeven_net_cf), float(breakeven_gross_savings)


def _npv_raw(cash_flows: list[float], r: float) -> float:
    return float(sum(cf / ((1.0 + r) ** t) for t, cf in enumerate(cash_flows)))


def independent_irr_roots(
    cash_flows: list[float],
    lower: float = -0.999999,
    upper: float = 100.0,
) -> tuple[list[float], str, float | None]:
    """Find all real IRR roots in (-1, +inf) via np.roots + dense brentq refinement."""
    if all(abs(cf) < 1e-12 for cf in cash_flows):
        return [], "all_zero", None

    sign_changes = count_sign_changes(cash_flows)
    if sign_changes == 0:
        return [], "no_real_root", None

    scale = max(1.0, max(abs(cf) for cf in cash_flows))
    tol_npv = 1e-6 * scale

    candidates: list[float] = []

    # 1. Polynomial roots: sum(CF_t * x^(N-t)) = 0 where x = 1 + r > 0
    # Strip trailing zeros because trailing zeros correspond to trivial x=0 (r=-1) roots.
    trimmed = list(cash_flows)
    while len(trimmed) > 1 and abs(trimmed[-1]) < 1e-12:
        trimmed.pop()
    if len(trimmed) >= 2 and any(abs(c) > 1e-12 for c in trimmed):
        poly_roots = np.roots(np.array(trimmed, dtype=float))
        for z in poly_roots:
            if abs(z.imag) < 1e-7 and z.real > 1e-7:
                r_cand = float(z.real - 1.0)
                if lower <= r_cand <= upper:
                    # Refine via local brentq if bracketable
                    eps = max(1e-5, abs(r_cand) * 1e-4)
                    a = max(lower, r_cand - eps)
                    b = min(upper, r_cand + eps)
                    fa = _npv_raw(cash_flows, a)
                    fb = _npv_raw(cash_flows, b)
                    if fa * fb <= 0:
                        try:
                            r_cand = float(
                                brentq(
                                    lambda x: _npv_raw(cash_flows, x),
                                    a,
                                    b,
                                    xtol=1e-12,
                                    rtol=1e-12,
                                )
                            )
                        except ValueError:
                            pass
                    if abs(_npv_raw(cash_flows, r_cand)) <= tol_npv:
                        candidates.append(r_cand)

    # 2. Dense grid bracket scan across (-0.999999, 100.0) to catch any missed roots
    grid_parts = [
        np.linspace(-0.9999, -0.90, 200),
        np.linspace(-0.90, 0.50, 1400),
        np.linspace(0.50, 5.0, 900),
        np.geomspace(5.0, upper, 300),
    ]
    grid = np.unique(np.concatenate(grid_parts))
    vals = np.array([_npv_raw(cash_flows, float(r)) for r in grid], dtype=float)
    for idx in range(len(grid) - 1):
        v1, v2 = float(vals[idx]), float(vals[idx + 1])
        r1, r2 = float(grid[idx]), float(grid[idx + 1])
        if abs(v1) <= 1e-10:
            candidates.append(r1)
        elif v1 * v2 < 0:
            try:
                root = float(
                    brentq(
                        lambda x: _npv_raw(cash_flows, x),
                        r1,
                        r2,
                        xtol=1e-12,
                        rtol=1e-12,
                    )
                )
                if abs(_npv_raw(cash_flows, root)) <= tol_npv:
                    candidates.append(root)
            except ValueError:
                pass

    # Deduplicate roots within 1e-7 and snap exact zero roots cleanly
    candidates.sort()
    roots: list[float] = []
    for cand in candidates:
        if abs(cand) < 1e-10 and abs(_npv_raw(cash_flows, 0.0)) <= 1e-10 * scale:
            cand = 0.0
        if not roots or abs(cand - roots[-1]) > 1e-7:
            roots.append(cand)

    # Compare with numpy_financial.irr for single-root cases
    npf_irr_val: float | None = None
    try:
        raw_npf = float(npf.irr(cash_flows))
        if math.isfinite(raw_npf) and raw_npf > -1.0:
            if abs(_npv_raw(cash_flows, raw_npf)) <= tol_npv:
                npf_irr_val = raw_npf
    except Exception:
        npf_irr_val = None

    if not roots:
        return [], "no_real_root", npf_irr_val
    if len(roots) > 1:
        return roots, "multiple_roots", npf_irr_val
    if roots[0] < 0.0:
        return roots, "negative_irr", npf_irr_val
    return roots, "single_root", npf_irr_val


def independent_mirr(
    cash_flows: list[float],
    finance_rate: float,
    reinvestment_rate: float,
) -> tuple[float | None, float | None]:
    """Compute MIRR independently via textbook formula and numpy_financial.mirr."""
    n = len(cash_flows) - 1
    if n < 1:
        return None, None
    has_pos = any(cf > 1e-12 for cf in cash_flows)
    has_neg = any(cf < -1e-12 for cf in cash_flows)
    if not (has_pos and has_neg):
        return None, None

    pv_neg = sum(cf / ((1.0 + finance_rate) ** t) for t, cf in enumerate(cash_flows) if cf < 0.0)
    fv_pos = sum(
        cf * ((1.0 + reinvestment_rate) ** (n - t)) for t, cf in enumerate(cash_flows) if cf > 0.0
    )
    if pv_neg >= 0.0 or fv_pos <= 0.0:
        return None, None

    direct_mirr = float((fv_pos / (-pv_neg)) ** (1.0 / n) - 1.0)
    via_npf = float(npf.mirr(cash_flows, finance_rate, reinvestment_rate))
    if not math.isclose(direct_mirr, via_npf, rel_tol=1e-9, abs_tol=1e-9):
        raise AssertionError(f"MIRR mismatch: direct={direct_mirr}, npf={via_npf}")
    return direct_mirr, via_npf


def independent_payback(
    cash_flows: list[float],
    discount_rate: float | None = None,
) -> float | None:
    """Compute fractional simple or discounted payback period (first recovery crossing)."""
    if not cash_flows or cash_flows[0] >= 0.0:
        return None
    cumulative = 0.0
    for t, cf in enumerate(cash_flows):
        effective = cf if discount_rate is None else cf / ((1.0 + discount_rate) ** t)
        prev = cumulative
        cumulative += effective
        if t > 0 and cumulative >= -1e-12:
            if abs(effective) < 1e-12:
                return float(t)
            fraction = (-prev) / effective
            fraction = max(0.0, min(1.0, fraction))
            return float((t - 1) + fraction)
    return None


def evaluate_independent_cash_flows(
    cash_flows: list[float],
    discount_rate: float,
    finance_rate: float | None = None,
    reinvestment_rate: float | None = None,
) -> IndependentValuation:
    """Evaluate a complete cash flow stream using pure independent methods."""
    fin_r = discount_rate if finance_rate is None else finance_rate
    reinv_r = discount_rate if reinvestment_rate is None else reinvestment_rate

    npv_direct, npv_npf = independent_npv(cash_flows, discount_rate)
    roots, irr_status, npf_irr_val = independent_irr_roots(cash_flows)
    irr_val = roots[0] if irr_status in {"single_root", "negative_irr"} else None
    mirr_val, mirr_npf = independent_mirr(cash_flows, fin_r, reinv_r)

    pvs = [cf / ((1.0 + discount_rate) ** t) for t, cf in enumerate(cash_flows)]
    # Domain contract §1.2 PI = sum_{t=1..N} PV(CF_t) / |CF_0|
    pv_t1_n = sum(pvs[1:])
    pv_pos_all = sum(p for cf, p in zip(cash_flows, pvs, strict=True) if cf > 0.0)
    pv_outflows = sum(-p for cf, p in zip(cash_flows, pvs, strict=True) if cf < 0.0)

    outlay = abs(cash_flows[0]) if cash_flows and cash_flows[0] < 0.0 else 0.0
    pi = float(pv_t1_n / outlay) if outlay > 1e-12 else None

    horizon = len(cash_flows) - 1
    if outlay > 1e-12 and horizon >= 1:
        total_net_inflows = sum(cash_flows[1:])
        total_roi = float((total_net_inflows - outlay) / outlay)
        annualized_roi = float(total_roi / horizon)
    else:
        total_roi = None
        annualized_roi = None

    return IndependentValuation(
        cash_flows=[float(x) for x in cash_flows],
        discount_rate=float(discount_rate),
        npv_direct=npv_direct,
        npv_npf=npv_npf,
        irr=irr_val,
        irr_npf=npf_irr_val,
        irr_status=irr_status,
        irr_roots=roots,
        sign_changes_count=count_sign_changes(cash_flows),
        mirr=mirr_val,
        mirr_npf=mirr_npf,
        pv_of_inflows=float(pv_pos_all),
        pv_of_outflows=float(pv_outflows),
        profitability_index=pi,
        simple_payback_years=independent_payback(cash_flows, discount_rate=None),
        discounted_payback_years=independent_payback(cash_flows, discount_rate=discount_rate),
        total_roi=total_roi,
        annualized_roi=annualized_roi,
    )


def independent_wacc(
    risk_free_rate: float,
    beta: float,
    equity_risk_premium: float,
    size_or_specific_premium: float,
    pre_tax_cost_of_debt: float,
    tax_rate: float,
    equity_weight: float,
    debt_weight: float,
    project_risk_adjustment: float = 0.0,
) -> dict[str, float]:
    """Compute CAPM cost of equity, after-tax debt cost, WACC, and hurdle rate."""
    if not math.isclose(equity_weight + debt_weight, 1.0, abs_tol=1e-6):
        raise ValueError("Equity and debt weights must sum to 1.0")
    ke = risk_free_rate + beta * equity_risk_premium + size_or_specific_premium
    kd_after_tax = pre_tax_cost_of_debt * (1.0 - tax_rate)
    wacc = equity_weight * ke + debt_weight * kd_after_tax
    return {
        "cost_of_equity": float(ke),
        "after_tax_cost_of_debt": float(kd_after_tax),
        "wacc": float(wacc),
        "recommended_hurdle_rate": float(wacc + project_risk_adjustment),
    }


def independent_fisher_crossover(cf_a: list[float], cf_b: list[float]) -> list[float]:
    """Solve Fisher intersection rate(s) where NPV_A(r) == NPV_B(r)."""
    max_len = max(len(cf_a), len(cf_b))
    padded_a = list(cf_a) + [0.0] * (max_len - len(cf_a))
    padded_b = list(cf_b) + [0.0] * (max_len - len(cf_b))
    diff = [b - a for a, b in zip(padded_a, padded_b, strict=False)]
    roots, _, _ = independent_irr_roots(diff)
    return roots


def independent_mode_b_cash_flows(assumptions: dict[str, Any]) -> dict[str, Any]:
    """Compute Year 0..N unlevered Mode B FCF schedule strictly from first principles."""
    horizon = int(assumptions["horizon_years"])
    initial_outlay = float(assumptions["initial_outlay"])
    one_time_y0 = float(assumptions.get("one_time_implementation_cost_y0", 0.0))
    gross_savings_base = float(assumptions["annual_gross_savings"])
    realization = float(assumptions.get("savings_realization_pct", 1.0))
    add_rev_base = float(assumptions.get("additional_annual_revenue", 0.0))
    delay_months = int(assumptions.get("implementation_delay_months", 0))
    opex_base = float(assumptions["annual_operating_cost"])
    rev_growth = float(assumptions.get("revenue_growth_rate", 0.0))
    cost_infl = float(assumptions.get("cost_inflation_rate", 0.0))
    tax_rate = float(assumptions.get("tax_rate", 0.25))
    allow_neg_shield = bool(assumptions.get("allow_negative_tax_shield", False))
    dep_method = str(assumptions.get("depreciation_method", "straight_line"))
    dep_base = float(assumptions.get("depreciable_base") or initial_outlay)
    useful_life = int(assumptions.get("useful_life_years") or horizon)
    wdv_rate = float(assumptions.get("wdv_rate", 0.40))
    repl_year = assumptions.get("replacement_capex_year")
    repl_amt = float(assumptions.get("replacement_capex_amount", 0.0))
    init_wc = float(assumptions.get("initial_working_capital", 0.0))
    wc_pct = float(assumptions.get("working_capital_pct_of_savings", 0.0))
    recover_wc = bool(assumptions.get("recover_working_capital_at_end", True))
    residual_val = float(assumptions.get("residual_value", 0.0))
    discount_rate = float(assumptions["discount_rate"])
    price_basis = str(assumptions.get("price_basis", "nominal"))
    inflation_rate = float(assumptions.get("inflation_rate", 0.0))

    effective_rate = (
        ((1.0 + discount_rate) / (1.0 + inflation_rate)) - 1.0
        if price_basis == "real"
        else discount_rate
    )

    rows: list[dict[str, float | int | str]] = []
    net_cfs: list[float] = []
    cum_cf = 0.0
    cum_pv = 0.0
    prev_wc = init_wc
    book_value = dep_base
    repl_book_value = 0.0
    repl_sl_annual = 0.0

    # Year 0
    y0_capex = initial_outlay + one_time_y0
    y0_ncf = -(y0_capex + init_wc)
    cum_cf += y0_ncf
    cum_pv += y0_ncf
    net_cfs.append(y0_ncf)
    rows.append(
        {
            "period": 0,
            "label": "Year 0",
            "gross_benefit": 0.0,
            "operating_cost": 0.0,
            "ebitda": 0.0,
            "depreciation": 0.0,
            "ebit": 0.0,
            "tax": 0.0,
            "nopat": 0.0,
            "capex_outflow": y0_capex,
            "delta_working_capital": init_wc,
            "terminal_value": 0.0,
            "net_cash_flow": y0_ncf,
            "discount_factor": 1.0,
            "present_value": y0_ncf,
            "cumulative_cash_flow": cum_cf,
            "cumulative_present_value": cum_pv,
        }
    )

    for t in range(1, horizon + 1):
        active_frac = max(0.0, min(12.0, 12.0 * t - delay_months)) / 12.0
        growth_factor = 1.0 if price_basis == "real" else (1.0 + rev_growth) ** (t - 1)
        cost_factor = 1.0 if price_basis == "real" else (1.0 + cost_infl) ** (t - 1)

        gross_benefit = (
            (gross_savings_base * realization + add_rev_base) * growth_factor * active_frac
        )
        opex = opex_base * cost_factor
        ebitda = gross_benefit - opex

        if repl_year is not None and int(repl_year) == t and repl_amt > 0.0:
            repl_book_value += repl_amt
            if dep_method == "straight_line":
                repl_sl_annual = repl_amt / max(1, horizon - t + 1)

        if t <= useful_life and book_value > 0.0:
            if dep_method == "straight_line":
                base_dep = min(book_value, dep_base / useful_life)
            else:
                base_dep = book_value * wdv_rate
            book_value = max(0.0, book_value - base_dep)
        else:
            base_dep = 0.0

        if repl_book_value > 0.0:
            if dep_method == "straight_line":
                repl_dep = min(repl_sl_annual, repl_book_value)
            else:
                repl_dep = repl_book_value * wdv_rate
            repl_book_value = max(0.0, repl_book_value - repl_dep)
        else:
            repl_dep = 0.0

        dep = base_dep + repl_dep

        ebit = ebitda - dep
        tax = ebit * tax_rate if allow_neg_shield else max(0.0, ebit * tax_rate)
        nopat = ebit - tax

        capex_t = repl_amt if (repl_year is not None and int(repl_year) == t) else 0.0
        target_wc = init_wc + wc_pct * gross_benefit
        if t == horizon and recover_wc:
            delta_wc = -prev_wc
            prev_wc = 0.0
        else:
            delta_wc = target_wc - prev_wc
            prev_wc = target_wc

        terminal_t = 0.0
        if t == horizon:
            ending_bv = book_value + repl_book_value
            gain = residual_val - ending_bv
            salvage_tax = gain * tax_rate
            terminal_t = residual_val - salvage_tax

        ocf = nopat + dep
        ncf = ocf - capex_t - delta_wc + terminal_t
        df = 1.0 / ((1.0 + effective_rate) ** t)
        pv = ncf * df
        cum_cf += ncf
        cum_pv += pv
        net_cfs.append(ncf)
        rows.append(
            {
                "period": t,
                "label": f"Year {t}",
                "gross_benefit": gross_benefit,
                "operating_cost": opex,
                "ebitda": ebitda,
                "depreciation": dep,
                "ebit": ebit,
                "tax": tax,
                "nopat": nopat,
                "capex_outflow": capex_t,
                "delta_working_capital": delta_wc,
                "terminal_value": terminal_t,
                "net_cash_flow": ncf,
                "discount_factor": df,
                "present_value": pv,
                "cumulative_cash_flow": cum_cf,
                "cumulative_present_value": cum_pv,
            }
        )

    valuation = evaluate_independent_cash_flows(
        net_cfs,
        discount_rate=effective_rate,
        finance_rate=float(assumptions.get("finance_rate") or effective_rate),
        reinvestment_rate=float(assumptions.get("reinvestment_rate") or effective_rate),
    )
    return {
        "rows": rows,
        "valuation": asdict(valuation),
        "effective_discount_rate": effective_rate,
        "ending_book_value": book_value + repl_book_value,
    }


def independent_monte_carlo_mode_a(
    base_assumptions: dict[str, Any],
    distributions: list[dict[str, Any]],
    iterations: int = 10000,
    seed: int = 42,
) -> dict[str, Any]:
    """Run an independent PCG64(seed) Monte Carlo check for Mode A Direct."""
    rng = np.random.Generator(np.random.PCG64(seed))
    horizon = int(base_assumptions["horizon_years"])
    residual = float(base_assumptions.get("residual_value", 0.0))

    draws: dict[str, np.ndarray] = {}
    for spec in distributions:
        key = spec["variable_key"]
        dist = spec["distribution"]
        params = spec["params"]
        if dist == "uniform":
            draws[key] = rng.uniform(float(params["min"]), float(params["max"]), size=iterations)
        elif dist == "triangular":
            draws[key] = rng.triangular(
                float(params["min"]),
                float(params["mode"]),
                float(params["max"]),
                size=iterations,
            )
        elif dist == "normal":
            arr = rng.normal(float(params["mean"]), float(params["std"]), size=iterations)
            if key == "discount_rate":
                arr = np.clip(arr, -0.95, 2.0)
            draws[key] = arr
        elif dist == "lognormal":
            mean_v = float(params["mean"])
            std_v = float(params["std"])
            sigma2 = math.log(1.0 + (std_v / mean_v) ** 2)
            mu = math.log(mean_v) - 0.5 * sigma2
            draws[key] = rng.lognormal(mu, math.sqrt(sigma2), size=iterations)

    sav = draws.get(
        "annual_gross_savings",
        np.full(iterations, float(base_assumptions["annual_gross_savings"])),
    )
    opex = draws.get(
        "annual_operating_cost",
        np.full(iterations, float(base_assumptions["annual_operating_cost"])),
    )
    outlay = draws.get(
        "initial_outlay",
        np.full(iterations, float(base_assumptions["initial_outlay"])),
    )
    rates = draws.get(
        "discount_rate",
        np.full(iterations, float(base_assumptions["discount_rate"])),
    )

    net_cf = sav - opex
    # Closed-form vectorized NPV
    annuity = np.where(
        np.abs(rates) < 1e-12,
        float(horizon),
        (1.0 - (1.0 + rates) ** (-horizon)) / rates,
    )
    npvs = -outlay + net_cf * annuity + residual / ((1.0 + rates) ** horizon)
    sorted_npvs = np.sort(npvs)
    tail_count = max(1, int(math.floor(0.05 * iterations)))
    var_5 = float(np.percentile(npvs, 5))
    cvar_5 = float(np.mean(sorted_npvs[:tail_count]))

    return {
        "iterations": iterations,
        "seed": seed,
        "mean_npv": float(np.mean(npvs)),
        "median_npv": float(np.median(npvs)),
        "std_npv": float(np.std(npvs, ddof=1)),
        "min_npv": float(np.min(npvs)),
        "max_npv": float(np.max(npvs)),
        "prob_npv_positive": float(np.mean(npvs > 0.0)),
        "var_5_pct": var_5,
        "cvar_5_pct": cvar_5,
        "percentiles": {
            "p5": float(np.percentile(npvs, 5)),
            "p10": float(np.percentile(npvs, 10)),
            "p25": float(np.percentile(npvs, 25)),
            "p50": float(np.percentile(npvs, 50)),
            "p75": float(np.percentile(npvs, 75)),
            "p90": float(np.percentile(npvs, 90)),
            "p95": float(np.percentile(npvs, 95)),
        },
    }


def run_self_check() -> dict[str, Any]:
    """Verify all canonical benchmarks, scenarios, WACC, Mode B, and 7 IRR cases."""
    with ASSUMPTIONS_PATH.open("r", encoding="utf-8") as f:
        assumptions_doc = json.load(f)

    base = assumptions_doc["benchmark_mode_a_direct"]["assumptions"]
    outlay = float(base["initial_outlay"])
    horizon = int(base["horizon_years"])
    savings = float(base["annual_gross_savings"])
    opex = float(base["annual_operating_cost"])
    rate = float(base["discount_rate"])
    residual = float(base["residual_value"])

    net_cf = savings - opex
    base_cfs = [-outlay] + [net_cf] * horizon
    base_val = evaluate_independent_cash_flows(base_cfs, rate)
    closed_npv = closed_form_annuity_npv(outlay, net_cf, rate, horizon, residual)
    be_net, be_gross = closed_form_breakeven_gross_savings(outlay, opex, rate, horizon, residual)
    be_check_npv = closed_form_annuity_npv(outlay, be_net, rate, horizon, residual)

    # Assert canonical benchmark anchors
    assert math.isclose(base_val.npv_direct, 203582.151759, abs_tol=1e-4)
    assert math.isclose(closed_npv, base_val.npv_direct, abs_tol=1e-7)
    assert base_val.irr is not None and math.isclose(base_val.irr, 0.15238237, abs_tol=1e-7)
    assert base_val.irr_status == "single_root"
    assert base_val.simple_payback_years is not None and math.isclose(
        base_val.simple_payback_years, 3.33333333, abs_tol=1e-7
    )
    assert base_val.profitability_index is not None and math.isclose(
        base_val.profitability_index, 1.08143286, abs_tol=1e-7
    )
    assert math.isclose(be_gross, 843524.329853, abs_tol=1e-4)
    assert math.isclose(be_check_npv, 0.0, abs_tol=1e-7)

    # Scenarios
    scenarios_out: list[dict[str, Any]] = []
    with (DATASETS_DIR / "scenario_assumptions.csv").open("r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            s_sav = float(row["annual_gross_savings"])
            s_opex = float(row["annual_operating_cost"])
            s_out = float(row["initial_outlay"])
            s_rate = float(row["discount_rate"])
            s_hor = int(row["horizon_years"])
            s_prob = float(row["probability"])
            s_cfs = [-s_out] + [s_sav - s_opex] * s_hor
            s_val = evaluate_independent_cash_flows(s_cfs, s_rate)
            scenarios_out.append(
                {
                    "name": row["scenario_name"],
                    "probability": s_prob,
                    "npv": s_val.npv_direct,
                    "irr": s_val.irr,
                }
            )

    expected_npv = sum(s["probability"] * s["npv"] for s in scenarios_out)
    std_npv = math.sqrt(
        sum(s["probability"] * (s["npv"] - expected_npv) ** 2 for s in scenarios_out)
    )
    assert math.isclose(scenarios_out[0]["npv"], -697611.898827, abs_tol=1e-4)
    assert math.isclose(scenarios_out[1]["npv"], 203582.151759, abs_tol=1e-4)
    assert math.isclose(scenarios_out[2]["npv"], 1104776.202345, abs_tol=1e-4)

    # WACC
    w_in = assumptions_doc["wacc_reference"]
    wacc_res = independent_wacc(
        risk_free_rate=w_in["risk_free_rate"],
        beta=w_in["beta"],
        equity_risk_premium=w_in["equity_risk_premium"],
        size_or_specific_premium=w_in["size_or_specific_premium"],
        pre_tax_cost_of_debt=w_in["pre_tax_cost_of_debt"],
        tax_rate=w_in["tax_rate"],
        equity_weight=w_in["equity_weight"],
        debt_weight=w_in["debt_weight"],
        project_risk_adjustment=w_in["project_risk_adjustment"],
    )

    # Mode B
    mode_b_res = independent_mode_b_cash_flows(
        assumptions_doc["detailed_mode_b_fcf"]["assumptions"]
    )

    # IRR Lab 7 cases
    irr_cases: dict[str, list[dict[str, Any]]] = {}
    with (DATASETS_DIR / "irr_limitation_cases.csv").open("r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            cfs = [float(row[f"cf_{i}"]) for i in range(6) if row[f"cf_{i}"] != ""]
            val = evaluate_independent_cash_flows(cfs, float(row["discount_rate"]))
            assert val.irr_status == row["expected_irr_status"], (
                f"{row['case_id']} ({row['option_label']}): "
                f"expected {row['expected_irr_status']}, got {val.irr_status}"
            )
            irr_cases.setdefault(row["case_id"], []).append(
                {"label": row["option_label"], "valuation": asdict(val)}
            )

    crossover_timing = independent_fisher_crossover(
        irr_cases["timing_crossover"][0]["valuation"]["cash_flows"],
        irr_cases["timing_crossover"][1]["valuation"]["cash_flows"],
    )
    crossover_conflict = independent_fisher_crossover(
        irr_cases["npv_irr_ranking_conflict"][0]["valuation"]["cash_flows"],
        irr_cases["npv_irr_ranking_conflict"][1]["valuation"]["cash_flows"],
    )

    return {
        "status": "PASS",
        "timestamp_utc": datetime.now(UTC).isoformat(),
        "benchmark_mode_a": {
            "valuation": asdict(base_val),
            "closed_form_npv": closed_npv,
            "breakeven_net_cf": be_net,
            "breakeven_gross_savings": be_gross,
            "breakeven_residual_npv": be_check_npv,
        },
        "scenarios": {
            "items": scenarios_out,
            "expected_npv": expected_npv,
            "std_npv": std_npv,
        },
        "wacc_reference": wacc_res,
        "detailed_mode_b": mode_b_res,
        "irr_lab_summary": {
            "cases": irr_cases,
            "timing_crossover_rates": crossover_timing,
            "ranking_conflict_crossover_rates": crossover_conflict,
        },
    }


def reconcile_with_backend() -> dict[str, Any]:
    """Cross-reconcile independent reference calculations against app.finance & app.simulation."""
    backend_dir = ROOT_DIR / "backend"
    if str(backend_dir) not in sys.path:
        sys.path.insert(0, str(backend_dir))

    try:
        from app.finance import (  # type: ignore[import-not-found]
            CashFlowMode,
            ProjectAssumptions,
            ScenarioItemInput,
            WaccInput,
            analyze_scenarios,
            calculate_breakeven,
            calculate_wacc,
            evaluate_project,
            get_canonical_irr_lab_cases,
        )
        from app.simulation import (  # type: ignore[import-not-found]
            DistributionParams,
            DistributionSpec,
            MonteCarloRequest,
            run_monte_carlo,
        )
    except Exception as exc:
        return {
            "status": "BLOCKED_WAITING_FOR_FINANCE_ENGINE",
            "error": str(exc),
            "timestamp_utc": datetime.now(UTC).isoformat(),
        }

    with ASSUMPTIONS_PATH.open("r", encoding="utf-8") as f:
        assumptions_doc = json.load(f)

    self_res = run_self_check()
    checks: list[dict[str, Any]] = []

    def assert_close(
        section: str, metric: str, eng_val: float | None, ref_val: float | None, tol: float
    ) -> None:
        if eng_val is None or ref_val is None:
            passed = (eng_val is None) and (ref_val is None)
            diff = 0.0 if passed else None
        else:
            diff = abs(float(eng_val) - float(ref_val))
            passed = diff <= tol
        checks.append(
            {
                "section": section,
                "metric": metric,
                "engine_value": eng_val,
                "independent_value": ref_val,
                "abs_diff": diff,
                "tolerance": tol,
                "pass": passed,
            }
        )

    def assert_eq(section: str, metric: str, eng_val: Any, ref_val: Any) -> None:
        checks.append(
            {
                "section": section,
                "metric": metric,
                "engine_value": eng_val,
                "independent_value": ref_val,
                "abs_diff": 0.0 if eng_val == ref_val else None,
                "tolerance": 0.0,
                "pass": eng_val == ref_val,
            }
        )

    # 1. Mode A Direct Canonical Benchmark
    b_raw = assumptions_doc["benchmark_mode_a_direct"]["assumptions"]
    b_assump = ProjectAssumptions(
        mode=CashFlowMode.MODE_A_DIRECT,
        currency="INR",
        horizon_years=int(b_raw["horizon_years"]),
        initial_outlay=float(b_raw["initial_outlay"]),
        discount_rate=float(b_raw["discount_rate"]),
        reinvestment_rate=float(b_raw["reinvestment_rate"]),
        finance_rate=float(b_raw["finance_rate"]),
        annual_gross_savings=float(b_raw["annual_gross_savings"]),
        annual_operating_cost=float(b_raw["annual_operating_cost"]),
        residual_value=float(b_raw["residual_value"]),
    )
    b_eng = evaluate_project(b_assump)
    b_ref = self_res["benchmark_mode_a"]["valuation"]
    assert_close("ModeA_Benchmark", "npv", b_eng.npv, b_ref["npv_direct"], 1e-6)
    assert_close("ModeA_Benchmark", "npv_vs_npf", b_eng.npv, b_ref["npv_npf"], 1e-6)
    assert_close(
        "ModeA_Benchmark",
        "npv_vs_closed_form",
        b_eng.npv,
        self_res["benchmark_mode_a"]["closed_form_npv"],
        1e-6,
    )
    assert_close("ModeA_Benchmark", "irr", b_eng.irr, b_ref["irr"], 1e-8)
    assert_close("ModeA_Benchmark", "irr_vs_npf", b_eng.irr, b_ref["irr_npf"], 1e-8)
    assert_eq("ModeA_Benchmark", "irr_status", b_eng.irr_status.value, b_ref["irr_status"])
    assert_close("ModeA_Benchmark", "mirr", b_eng.mirr, b_ref["mirr"], 1e-8)
    assert_close(
        "ModeA_Benchmark",
        "profitability_index",
        b_eng.profitability_index,
        b_ref["profitability_index"],
        1e-8,
    )
    assert_close(
        "ModeA_Benchmark",
        "simple_payback_years",
        b_eng.simple_payback_years,
        b_ref["simple_payback_years"],
        1e-8,
    )
    assert_close(
        "ModeA_Benchmark",
        "discounted_payback_years",
        b_eng.discounted_payback_years,
        b_ref["discounted_payback_years"],
        1e-8,
    )
    assert_close("ModeA_Benchmark", "total_roi", b_eng.total_roi, b_ref["total_roi"], 1e-9)
    assert_close(
        "ModeA_Benchmark", "annualized_roi", b_eng.annualized_roi, b_ref["annualized_roi"], 1e-9
    )

    # 2. Break-Even reconciliation
    be_eng = {item.variable_key: item for item in calculate_breakeven(b_assump)}
    assert_close(
        "BreakEven",
        "annual_gross_savings",
        be_eng["annual_gross_savings"].break_even_value,
        self_res["benchmark_mode_a"]["breakeven_gross_savings"],
        1e-5,
    )
    assert_close(
        "BreakEven",
        "discount_rate_equals_irr",
        be_eng["discount_rate"].break_even_value,
        b_ref["irr"],
        1e-7,
    )

    # 3. Mode B Detailed FCF reconciliation
    mb_raw = assumptions_doc["detailed_mode_b_fcf"]["assumptions"]
    mb_assump = ProjectAssumptions(
        mode=CashFlowMode.MODE_B_DETAILED_FCF,
        currency="INR",
        horizon_years=int(mb_raw["horizon_years"]),
        initial_outlay=float(mb_raw["initial_outlay"]),
        one_time_implementation_cost_y0=float(mb_raw["one_time_implementation_cost_y0"]),
        software_license_cost=float(mb_raw["software_license_cost"]),
        infrastructure_cost=float(mb_raw["infrastructure_cost"]),
        implementation_cost=float(mb_raw["implementation_cost"]),
        training_cost=float(mb_raw["training_cost"]),
        discount_rate=float(mb_raw["discount_rate"]),
        reinvestment_rate=float(mb_raw["reinvestment_rate"]),
        finance_rate=float(mb_raw["finance_rate"]),
        annual_gross_savings=float(mb_raw["annual_gross_savings"]),
        savings_realization_pct=float(mb_raw["savings_realization_pct"]),
        additional_annual_revenue=float(mb_raw["additional_annual_revenue"]),
        implementation_delay_months=int(mb_raw["implementation_delay_months"]),
        annual_operating_cost=float(mb_raw["annual_operating_cost"]),
        revenue_growth_rate=float(mb_raw["revenue_growth_rate"]),
        cost_inflation_rate=float(mb_raw["cost_inflation_rate"]),
        price_basis=str(mb_raw["price_basis"]),
        inflation_rate=float(mb_raw["inflation_rate"]),
        tax_rate=float(mb_raw["tax_rate"]),
        allow_negative_tax_shield=bool(mb_raw["allow_negative_tax_shield"]),
        depreciation_method=str(mb_raw["depreciation_method"]),
        depreciable_base=float(mb_raw["depreciable_base"]),
        useful_life_years=int(mb_raw["useful_life_years"]),
        wdv_rate=float(mb_raw["wdv_rate"]),
        replacement_capex_year=int(mb_raw["replacement_capex_year"]),
        replacement_capex_amount=float(mb_raw["replacement_capex_amount"]),
        initial_working_capital=float(mb_raw["initial_working_capital"]),
        working_capital_pct_of_savings=float(mb_raw["working_capital_pct_of_savings"]),
        recover_working_capital_at_end=bool(mb_raw["recover_working_capital_at_end"]),
        residual_value=float(mb_raw["residual_value"]),
    )
    mb_eng = evaluate_project(mb_assump)
    mb_ref = self_res["detailed_mode_b"]["valuation"]
    for t_idx, (row_e, row_r) in enumerate(
        zip(mb_eng.cash_flows, self_res["detailed_mode_b"]["rows"], strict=True)
    ):
        assert_close(
            "ModeB_Schedule",
            f"Y{t_idx}_net_cash_flow",
            row_e.net_cash_flow,
            row_r["net_cash_flow"],
            1e-6,
        )
        assert_close(
            "ModeB_Schedule",
            f"Y{t_idx}_present_value",
            row_e.present_value,
            row_r["present_value"],
            1e-6,
        )
    assert_close("ModeB_Valuation", "npv", mb_eng.npv, mb_ref["npv_direct"], 1e-5)
    assert_close("ModeB_Valuation", "irr", mb_eng.irr, mb_ref["irr"], 1e-8)
    assert_close("ModeB_Valuation", "mirr", mb_eng.mirr, mb_ref["mirr"], 1e-8)
    assert_close(
        "ModeB_Valuation",
        "profitability_index",
        mb_eng.profitability_index,
        mb_ref["profitability_index"],
        1e-8,
    )
    assert_close(
        "ModeB_Valuation",
        "simple_payback_years",
        mb_eng.simple_payback_years,
        mb_ref["simple_payback_years"],
        1e-8,
    )
    assert_close(
        "ModeB_Valuation",
        "discounted_payback_years",
        mb_eng.discounted_payback_years,
        mb_ref["discounted_payback_years"],
        1e-8,
    )

    # 4. Scenarios reconciliation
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
                )
            )
    scen_eng = analyze_scenarios(b_assump, scen_inputs, project_id="benchmark")
    for s_e, s_r in zip(scen_eng.scenarios, self_res["scenarios"]["items"], strict=True):
        assert_close("Scenarios", f"{s_e.name}_npv", s_e.valuation.npv, s_r["npv"], 1e-5)
        assert_close("Scenarios", f"{s_e.name}_irr", s_e.valuation.irr, s_r["irr"], 1e-8)
    assert_close(
        "Scenarios",
        "expected_npv",
        scen_eng.expected_npv,
        self_res["scenarios"]["expected_npv"],
        1e-5,
    )
    assert_close(
        "Scenarios", "npv_std_dev", scen_eng.npv_std_dev, self_res["scenarios"]["std_npv"], 1e-5
    )

    # 5. WACC reconciliation
    w_raw = assumptions_doc["wacc_reference"]
    w_eng = calculate_wacc(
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
    w_ref = self_res["wacc_reference"]
    assert_close("WACC", "cost_of_equity", w_eng.cost_of_equity, w_ref["cost_of_equity"], 1e-9)
    assert_close(
        "WACC",
        "after_tax_cost_of_debt",
        w_eng.after_tax_cost_of_debt,
        w_ref["after_tax_cost_of_debt"],
        1e-9,
    )
    assert_close("WACC", "wacc", w_eng.wacc, w_ref["wacc"], 1e-9)
    assert_close(
        "WACC",
        "recommended_hurdle_rate",
        w_eng.recommended_hurdle_rate,
        w_ref["recommended_hurdle_rate"],
        1e-9,
    )

    # 6. All 7 IRR Lab Cases reconciliation
    irr_cases_eng = get_canonical_irr_lab_cases()
    for c_eng in irr_cases_eng:
        ref_opts = self_res["irr_lab_summary"]["cases"][c_eng.case_id]
        for o_eng, o_ref in zip(c_eng.options, ref_opts, strict=True):
            v_e = o_eng.valuation
            v_r = o_ref["valuation"]
            assert_eq(
                "IRR_Lab",
                f"{c_eng.case_id}_{o_eng.label}_irr_status",
                v_e.irr_status.value,
                v_r["irr_status"],
            )
            assert_close(
                "IRR_Lab", f"{c_eng.case_id}_{o_eng.label}_npv", v_e.npv, v_r["npv_direct"], 1e-5
            )
            assert_close("IRR_Lab", f"{c_eng.case_id}_{o_eng.label}_irr", v_e.irr, v_r["irr"], 1e-7)
            assert_eq(
                "IRR_Lab",
                f"{c_eng.case_id}_{o_eng.label}_roots_len",
                len(v_e.irr_roots),
                len(v_r["irr_roots"]),
            )
            for idx_r, (re_val, rr_val) in enumerate(
                zip(v_e.irr_roots, v_r["irr_roots"], strict=True)
            ):
                assert_close(
                    "IRR_Lab", f"{c_eng.case_id}_{o_eng.label}_root_{idx_r}", re_val, rr_val, 1e-7
                )
            assert_close(
                "IRR_Lab", f"{c_eng.case_id}_{o_eng.label}_mirr", v_e.mirr, v_r["mirr"], 1e-7
            )
        if c_eng.case_id == "timing_crossover":
            assert_close(
                "IRR_Lab",
                "timing_crossover_rate",
                c_eng.crossover_rate,
                self_res["irr_lab_summary"]["timing_crossover_rates"][0],
                1e-7,
            )
        if c_eng.case_id == "npv_irr_ranking_conflict":
            assert_close(
                "IRR_Lab",
                "ranking_conflict_crossover_rate",
                c_eng.crossover_rate,
                self_res["irr_lab_summary"]["ranking_conflict_crossover_rates"][0],
                1e-7,
            )

    # 7. Monte Carlo bit-reproducibility & distribution moment parity check (seed=42)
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
    mc_run_1 = run_monte_carlo(b_assump, mc_req, project_id="reconcile-1")
    mc_run_2 = run_monte_carlo(b_assump, mc_req, project_id="reconcile-2")
    assert_eq("MonteCarlo", "bit_reproducible_mean", mc_run_1.mean_npv, mc_run_2.mean_npv)
    assert_eq(
        "MonteCarlo", "bit_reproducible_p50", mc_run_1.percentiles.p50, mc_run_2.percentiles.p50
    )
    assert_eq("MonteCarlo", "bit_reproducible_var5", mc_run_1.var_5_pct, mc_run_2.var_5_pct)

    mc_indep = independent_monte_carlo_mode_a(
        b_raw,
        mc_design["distributions"],
        iterations=int(mc_design["iterations"]),
        seed=int(mc_design["seed"]),
    )
    # Two independent RNG paths (direct vs inverse-CDF) converge within Monte Carlo SE
    se_tol = 4.0 * mc_indep["std_npv"] / math.sqrt(mc_req.iterations)
    assert_close(
        "MonteCarlo", "mean_npv_convergence", mc_run_1.mean_npv, mc_indep["mean_npv"], se_tol
    )
    assert_close("MonteCarlo", "std_npv_convergence", mc_run_1.std_npv, mc_indep["std_npv"], se_tol)
    assert_close(
        "MonteCarlo",
        "prob_npv_positive_convergence",
        mc_run_1.prob_npv_positive,
        mc_indep["prob_npv_positive"],
        0.02,
    )

    passed_count = sum(1 for c in checks if c["pass"])
    all_passed = passed_count == len(checks)
    return {
        "status": "PASS" if all_passed else "FAIL",
        "timestamp_utc": datetime.now(UTC).isoformat(),
        "total_checks": len(checks),
        "passed_checks": passed_count,
        "failed_checks": [c for c in checks if not c["pass"]],
        "checks": checks,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="CapitalLens Independent Math Verification")
    parser.add_argument(
        "--self-check", action="store_true", help="Run independent reference checks"
    )
    parser.add_argument(
        "--reconcile",
        action="store_true",
        help="Cross-reconcile independent reference calculations with app.finance/app.simulation",
    )
    args = parser.parse_args()

    if args.reconcile:
        report = reconcile_with_backend()
        REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
        REPORT_PATH.write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(f"Wrote reconciliation report to {REPORT_PATH} (status={report['status']})")
        return 0 if report["status"] == "PASS" else 1

    # Default or --self-check
    res = run_self_check()
    print(json.dumps(res["benchmark_mode_a"], indent=2))
    print("Scenarios:", json.dumps(res["scenarios"], indent=2))
    print("WACC:", json.dumps(res["wacc_reference"], indent=2))
    print("Mode B Valuation:", json.dumps(res["detailed_mode_b"]["valuation"], indent=2))
    print("Timing Crossover:", res["irr_lab_summary"]["timing_crossover_rates"])
    print("Conflict Crossover:", res["irr_lab_summary"]["ranking_conflict_crossover_rates"])
    print("SELF-CHECK STATUS:", res["status"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
