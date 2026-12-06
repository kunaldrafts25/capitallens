"""Capital budgeting valuation engine: NPV, IRR, MIRR, Payback, PI, ROI, NPV profile."""

from __future__ import annotations

import math
from collections.abc import Sequence

import numpy as np

from app.finance.cash_flows import build_cash_flow_schedule
from app.finance.irr import analyze_irr, calculate_npv
from app.finance.types import (
    CashFlowPeriodRow,
    DomainValidationError,
    IrrStatus,
    NpvProfilePoint,
    ProjectAssumptions,
    ValuationResult,
    ensure_finite,
    ensure_rate_gt_minus_one,
    sanitize_finite_or_none,
)


def calculate_mirr(
    cash_flows: Sequence[float],
    finance_rate: float,
    reinvestment_rate: float,
) -> float | None:
    """Compute Modified IRR using explicit finance_rate and reinvestment_rate."""
    if len(cash_flows) < 2:
        return None
    f_rate = ensure_rate_gt_minus_one(finance_rate, "finance_rate")
    r_rate = ensure_rate_gt_minus_one(reinvestment_rate, "reinvestment_rate")
    n = len(cash_flows) - 1

    pv_neg = sum(cf / ((1.0 + f_rate) ** t) for t, cf in enumerate(cash_flows) if cf < 0.0)
    fv_pos = sum(cf * ((1.0 + r_rate) ** (n - t)) for t, cf in enumerate(cash_flows) if cf > 0.0)
    if pv_neg >= -1e-12 or fv_pos <= 1e-12:
        return None

    ratio = fv_pos / (-pv_neg)
    mirr = (ratio ** (1.0 / n)) - 1.0
    return sanitize_finite_or_none(mirr)


def calculate_payback(
    period_flows: Sequence[float],
    *,
    label: str = "Simple",
) -> tuple[float | None, str | None]:
    """Compute fractional payback period; returns (years | None, reversal_warning | None)."""
    if not period_flows or period_flows[0] >= 0.0:
        return None, None

    cum = float(period_flows[0])
    payback: float | None = None
    first_recovery_idx: int | None = None

    for t in range(1, len(period_flows)):
        prev_cum = cum
        flow = float(period_flows[t])
        cum = prev_cum + flow
        if payback is None and cum >= -1e-12:
            if abs(prev_cum) <= 1e-12:
                payback = float(t - 1)
            elif flow > 1e-12:
                fraction = min(1.0, max(0.0, (-prev_cum) / flow))
                payback = (t - 1) + fraction
            else:
                payback = float(t)
            first_recovery_idx = t

    warning: str | None = None
    if first_recovery_idx is not None:
        reversed_years = [
            t
            for t in range(first_recovery_idx + 1, len(period_flows))
            if sum(float(period_flows[k]) for k in range(t + 1)) < -1e-9
        ]
        if reversed_years:
            warning = (
                f"{label} Payback initially recovered by Year {first_recovery_idx}, but later "
                f"negative cash flows reverse cumulative recovery in Year(s) "
                f"{', '.join(map(str, reversed_years))}."
            )
    return sanitize_finite_or_none(payback), warning


def calculate_profitability_index(
    cash_flows: Sequence[float],
    discount_rate: float,
) -> float | None:
    """Compute Profitability Index = PV(CF_1..N) / |CF_0| when CF_0 < 0, else None."""
    if not cash_flows or cash_flows[0] >= -1e-12:
        return None
    r = ensure_rate_gt_minus_one(discount_rate, "discount_rate")
    pv_subsequent = sum(float(cf) / ((1.0 + r) ** t) for t, cf in enumerate(cash_flows) if t >= 1)
    pi = pv_subsequent / abs(float(cash_flows[0]))
    return sanitize_finite_or_none(pi)


def build_npv_profile(
    cash_flows: Sequence[float],
    discount_rate: float,
    irr_roots: Sequence[float] = (),
    rates: Sequence[float] | None = None,
) -> list[NpvProfilePoint]:
    """Build clean finite NPV profile curve including discount_rate and valid IRR roots."""
    if rates is not None:
        raw_rates = [ensure_rate_gt_minus_one(r, "profile_rate") for r in rates]
    else:
        max_rate = 0.35
        bounded_roots = [r for r in irr_roots if -0.80 <= r <= 2.0]
        if bounded_roots:
            max_rate = max(max_rate, min(2.0, max(bounded_roots) + 0.08))
        if discount_rate > max_rate - 0.05:
            max_rate = min(2.0, discount_rate + 0.10)
        raw_rates = np.round(np.linspace(0.0, max_rate, 36), 6).tolist()

    combined_rates: list[float] = list(raw_rates)
    combined_rates.append(float(discount_rate))
    for root in irr_roots:
        if -0.95 < root <= 5.0:
            combined_rates.append(float(root))

    # Deduplicate near-identical rates while preserving exact roots and discount_rate
    combined_rates.sort()
    deduped: list[float] = []
    for r in combined_rates:
        if r <= -1.0 or not math.isfinite(r):
            continue
        if not deduped or abs(r - deduped[-1]) > 1e-7:
            deduped.append(r)

    profile: list[NpvProfilePoint] = []
    for r in deduped:
        try:
            npv_val = calculate_npv(cash_flows, r)
            if math.isfinite(npv_val):
                profile.append(NpvProfilePoint(rate=float(r), npv=float(npv_val)))
        except DomainValidationError:
            continue
    return profile


def _rows_from_raw_cash_flows(
    cash_flows: Sequence[float],
    discount_rate: float,
) -> list[CashFlowPeriodRow]:
    rows: list[CashFlowPeriodRow] = []
    cum_cf = 0.0
    cum_pv = 0.0
    for period, cf in enumerate(cash_flows):
        cf_val = ensure_finite(cf, f"cash_flows[{period}]")
        df = 1.0 / ((1.0 + discount_rate) ** period)
        pv = cf_val * df
        cum_cf += cf_val
        cum_pv += pv
        inflow = cf_val if cf_val > 0.0 else 0.0
        outflow = -cf_val if (period == 0 and cf_val < 0.0) else 0.0
        rows.append(
            CashFlowPeriodRow(
                period=period,
                label=f"Year {period}",
                gross_benefit=inflow if period > 0 else 0.0,
                operating_cost=0.0,
                ebitda=inflow if period > 0 else 0.0,
                depreciation=0.0,
                ebit=inflow if period > 0 else 0.0,
                tax=0.0,
                nopat=inflow if period > 0 else 0.0,
                capex_outflow=outflow,
                delta_working_capital=0.0,
                terminal_value=0.0,
                net_cash_flow=cf_val,
                discount_factor=df,
                present_value=pv,
                cumulative_cash_flow=cum_cf,
                cumulative_present_value=cum_pv,
            )
        )
    return rows


def evaluate_cash_flows(
    cash_flows: Sequence[float],
    discount_rate: float,
    finance_rate: float | None = None,
    reinvestment_rate: float | None = None,
    *,
    schedule_rows: list[CashFlowPeriodRow] | None = None,
    has_later_capex: bool | None = None,
    profile_rates: Sequence[float] | None = None,
    initial_warnings: Sequence[str] = (),
) -> ValuationResult:
    """Evaluate NPV, IRR, MIRR, Paybacks, PI, ROI, and NPV profile from cash flows."""
    r = ensure_rate_gt_minus_one(discount_rate, "discount_rate")
    fin_r = ensure_rate_gt_minus_one(
        finance_rate if finance_rate is not None else r, "finance_rate"
    )
    reinv_r = ensure_rate_gt_minus_one(
        reinvestment_rate if reinvestment_rate is not None else r, "reinvestment_rate"
    )

    cfs = [ensure_finite(cf, f"cash_flows[{i}]") for i, cf in enumerate(cash_flows)]
    if not cfs:
        raise DomainValidationError("cash_flows cannot be empty.", field_name="cash_flows")

    rows = schedule_rows if schedule_rows is not None else _rows_from_raw_cash_flows(cfs, r)
    warnings = list(initial_warnings)

    npv = calculate_npv(cfs, r)
    irr_analysis = analyze_irr(cfs)
    mirr = calculate_mirr(cfs, fin_r, reinv_r)
    pi = calculate_profitability_index(cfs, r)

    pvs = [row.present_value for row in rows]
    simple_payback, simple_pb_warn = calculate_payback(cfs, label="Simple")
    discounted_payback, disc_pb_warn = calculate_payback(pvs, label="Discounted")
    if simple_pb_warn:
        warnings.append(simple_pb_warn)
    if disc_pb_warn:
        warnings.append(disc_pb_warn)

    later_negative_cf = any(cf < -1e-9 for cf in cfs[1:])
    if has_later_capex or later_negative_cf:
        if pi is not None:
            warnings.append(
                "Cash flows include negative outflows / CapEx beyond Year 0; standard Year-0 "
                "Profitability Index (PV(t>=1)/|CF0|) does not separate later capital outlays."
            )

    pv_of_inflows = sum(pv for cf, pv in zip(cfs, pvs, strict=True) if cf > 0.0)
    pv_of_outflows = sum(-pv for cf, pv in zip(cfs, pvs, strict=True) if cf < 0.0)

    horizon = len(cfs) - 1
    if cfs[0] < -1e-12 and horizon >= 1:
        total_inflows_undisc = sum(cfs[1:])
        outlay = abs(cfs[0])
        total_roi = sanitize_finite_or_none((total_inflows_undisc - outlay) / outlay)
        annualized_roi = (
            sanitize_finite_or_none(total_roi / horizon) if total_roi is not None else None
        )
    else:
        total_roi = None
        annualized_roi = None

    npv_profile = build_npv_profile(
        cfs,
        r,
        irr_roots=irr_analysis.irr_roots,
        rates=profile_rates,
    )

    if irr_analysis.irr_warning:
        warnings.append(irr_analysis.irr_warning)

    return ValuationResult(
        discount_rate=float(r),
        npv=float(npv),
        irr=sanitize_finite_or_none(irr_analysis.irr),
        irr_status=irr_analysis.irr_status,
        mirr=mirr,
        profitability_index=pi,
        simple_payback_years=simple_payback,
        discounted_payback_years=discounted_payback,
        total_roi=total_roi,
        annualized_roi=annualized_roi,
        pv_of_inflows=float(pv_of_inflows),
        pv_of_outflows=float(pv_of_outflows),
        irr_roots=[float(root) for root in irr_analysis.irr_roots],
        sign_changes_count=irr_analysis.sign_changes_count,
        irr_warning=irr_analysis.irr_warning,
        mirr_finance_rate=float(fin_r),
        mirr_reinvestment_rate=float(reinv_r),
        npv_profile=npv_profile,
        cash_flows=rows,
        warnings=warnings,
    )


def evaluate_project(
    assumptions: ProjectAssumptions,
    *,
    profile_rates: Sequence[float] | None = None,
) -> ValuationResult:
    """Build Year 0..N cash flows for ProjectAssumptions and compute full valuation metrics."""
    schedule = build_cash_flow_schedule(assumptions)
    cfs = [row.net_cash_flow for row in schedule.rows]
    has_later_capex = any(row.period > 0 and row.capex_outflow > 0.0 for row in schedule.rows)

    fin_rate = (
        assumptions.finance_rate
        if assumptions.finance_rate is not None
        else schedule.effective_discount_rate
    )
    reinv_rate = (
        assumptions.reinvestment_rate
        if assumptions.reinvestment_rate is not None
        else schedule.effective_discount_rate
    )

    return evaluate_cash_flows(
        cfs,
        schedule.effective_discount_rate,
        finance_rate=fin_rate,
        reinvestment_rate=reinv_rate,
        schedule_rows=schedule.rows,
        has_later_capex=has_later_capex,
        profile_rates=profile_rates,
        initial_warnings=schedule.warnings,
    )


def verify_valuation_invariants(result: ValuationResult) -> None:
    """Assert basic accounting/JSON-safety invariants (used in tests and verification)."""
    if result.irr_status == IrrStatus.MULTIPLE_ROOTS and result.irr is not None:
        raise AssertionError("Multiple IRR roots must expose irr=None.")
    if not math.isfinite(result.npv):
        raise AssertionError("NPV must be finite.")
