"""Hypothesis property-based tests for core capital budgeting invariants."""

from __future__ import annotations

import math

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from app.finance.irr import analyze_irr, calculate_npv
from app.finance.types import CashFlowMode, IrrStatus, ProjectAssumptions
from app.finance.valuation import (
    calculate_mirr,
    calculate_profitability_index,
    evaluate_cash_flows,
    evaluate_project,
)


@given(
    outlay=st.floats(min_value=10_000.0, max_value=1e8, allow_nan=False, allow_infinity=False),
    inflow=st.floats(min_value=1_000.0, max_value=5e7, allow_nan=False, allow_infinity=False),
    horizon=st.integers(min_value=1, max_value=15),
    rate=st.floats(min_value=0.0, max_value=0.40, allow_nan=False, allow_infinity=False),
    scale=st.floats(min_value=0.01, max_value=100.0, allow_nan=False, allow_infinity=False),
)
@settings(max_examples=75)
def test_scaling_invariance_property(
    outlay: float,
    inflow: float,
    horizon: int,
    rate: float,
    scale: float,
) -> None:
    cfs = [-outlay] + [inflow] * horizon
    scaled_cfs = [cf * scale for cf in cfs]

    res1 = evaluate_cash_flows(cfs, rate)
    res2 = evaluate_cash_flows(scaled_cfs, rate)

    assert res2.npv == pytest.approx(res1.npv * scale, rel=1e-7, abs=1e-6)
    assert res1.irr_status == res2.irr_status
    if res1.irr is not None and res2.irr is not None:
        assert res2.irr == pytest.approx(res1.irr, rel=1e-6, abs=1e-6)
    if res1.mirr is not None and res2.mirr is not None:
        assert res2.mirr == pytest.approx(res1.mirr, rel=1e-7, abs=1e-7)
    if res1.profitability_index is not None and res2.profitability_index is not None:
        assert res2.profitability_index == pytest.approx(res1.profitability_index, rel=1e-7)
    if res1.simple_payback_years is not None and res2.simple_payback_years is not None:
        assert res2.simple_payback_years == pytest.approx(res1.simple_payback_years, rel=1e-7)


@given(
    outlay=st.floats(min_value=10_000.0, max_value=1e7, allow_nan=False, allow_infinity=False),
    inflows=st.lists(
        st.floats(min_value=1_000.0, max_value=5e6, allow_nan=False, allow_infinity=False),
        min_size=2,
        max_size=10,
    ),
    r_low=st.floats(min_value=0.0, max_value=0.30, allow_nan=False, allow_infinity=False),
    delta_r=st.floats(min_value=1e-4, max_value=0.30, allow_nan=False, allow_infinity=False),
)
@settings(max_examples=75)
def test_conventional_npv_strict_monotonicity_and_pi_equivalence(
    outlay: float,
    inflows: list[float],
    r_low: float,
    delta_r: float,
) -> None:
    cfs = [-outlay] + inflows
    r_high = r_low + delta_r

    npv_low = calculate_npv(cfs, r_low)
    npv_high = calculate_npv(cfs, r_high)
    assert npv_low > npv_high

    pi = calculate_profitability_index(cfs, r_low)
    assert pi is not None
    if npv_low > 1e-6:
        assert pi > 1.0
    elif npv_low < -1e-6:
        assert pi < 1.0


@given(
    cfs=st.lists(
        st.floats(min_value=-1e5, max_value=1e5, allow_nan=False, allow_infinity=False),
        min_size=2,
        max_size=8,
    )
)
@settings(max_examples=100)
def test_every_reported_irr_root_satisfies_npv_zero_and_json_finiteness(cfs: list[float]) -> None:
    res = analyze_irr(cfs)
    if res.irr_status == IrrStatus.MULTIPLE_ROOTS:
        assert res.irr is None
        assert len(res.irr_roots) >= 2
    elif res.irr_status in (IrrStatus.SINGLE_ROOT, IrrStatus.NEGATIVE_IRR):
        assert res.irr is not None
        assert res.irr_roots == [res.irr]
    else:
        assert res.irr is None
        assert res.irr_roots == []

    cf_scale = max(sum(abs(c) for c in cfs), 1.0)
    for root in res.irr_roots:
        assert math.isfinite(root)
        assert root > -1.0
        # For extreme negative roots near -1, scale by term magnitude
        npv_val = calculate_npv(cfs, root)
        term_scale = max(sum(abs(c) / ((1.0 + root) ** t) for t, c in enumerate(cfs)), cf_scale)
        assert abs(npv_val) <= 1e-5 * term_scale


@given(
    outlay=st.floats(min_value=1e4, max_value=1e7, allow_nan=False, allow_infinity=False),
    savings=st.floats(min_value=1e3, max_value=5e6, allow_nan=False, allow_infinity=False),
    opex=st.floats(min_value=0.0, max_value=2e6, allow_nan=False, allow_infinity=False),
    rate=st.floats(min_value=0.01, max_value=0.35, allow_nan=False, allow_infinity=False),
    horizon=st.integers(min_value=1, max_value=12),
)
@settings(max_examples=50)
def test_mode_a_and_neutral_mode_b_equivalence(
    outlay: float,
    savings: float,
    opex: float,
    rate: float,
    horizon: int,
) -> None:
    a = ProjectAssumptions(
        mode=CashFlowMode.MODE_A_DIRECT,
        initial_outlay=outlay,
        annual_gross_savings=savings,
        annual_operating_cost=opex,
        discount_rate=rate,
        horizon_years=horizon,
    )
    b = ProjectAssumptions(
        mode=CashFlowMode.MODE_B_DETAILED_FCF,
        initial_outlay=outlay,
        annual_gross_savings=savings,
        annual_operating_cost=opex,
        discount_rate=rate,
        horizon_years=horizon,
        tax_rate=0.0,
        working_capital_pct_of_savings=0.0,
        revenue_growth_rate=0.0,
        cost_inflation_rate=0.0,
        implementation_delay_months=0,
        savings_realization_pct=1.0,
    )
    val_a = evaluate_project(a)
    val_b = evaluate_project(b)
    assert val_a.npv == pytest.approx(val_b.npv, rel=1e-9, abs=1e-6)
    mirr_a = calculate_mirr([r.net_cash_flow for r in val_a.cash_flows], rate, rate)
    assert val_a.mirr == mirr_a
