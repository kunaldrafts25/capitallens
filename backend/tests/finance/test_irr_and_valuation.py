"""Unit tests for NPV, exhaustive IRR root detection, MIRR, Payback, PI, ROI, and Valuation."""

from __future__ import annotations

import math

import numpy_financial as npf
import pytest

from app.finance.irr import analyze_irr, calculate_npv, count_sign_changes
from app.finance.types import DomainValidationError, IrrStatus, ProjectAssumptions, YearOverride
from app.finance.valuation import (
    calculate_mirr,
    calculate_payback,
    calculate_profitability_index,
    evaluate_cash_flows,
    evaluate_project,
)


def test_canonical_benchmark_valuation_matches_numpy_financial() -> None:
    assumptions = ProjectAssumptions()
    result = evaluate_project(assumptions)
    cfs = [r.net_cash_flow for r in result.cash_flows]

    assert result.npv == pytest.approx(float(npf.npv(0.12, cfs)), abs=1e-6)
    assert result.npv == pytest.approx(203582.151759, abs=1e-6)
    assert result.irr_status == IrrStatus.SINGLE_ROOT
    assert result.irr == pytest.approx(float(npf.irr(cfs)), abs=1e-9)
    assert result.irr == pytest.approx(0.15238237, abs=1e-7)
    assert result.mirr == pytest.approx(float(npf.mirr(cfs, 0.12, 0.12)), abs=1e-9)
    assert result.simple_payback_years == pytest.approx(3.33333333, abs=1e-7)
    assert result.profitability_index == pytest.approx(1.08143286, abs=1e-7)
    assert result.pv_of_inflows == pytest.approx(2703582.151759, abs=1e-6)
    assert result.pv_of_outflows == pytest.approx(2500000.0, abs=1e-6)
    assert result.total_roi == pytest.approx(0.50, abs=1e-9)
    assert result.annualized_roi == pytest.approx(0.10, abs=1e-9)
    # Discounted payback analytical check: Year 4 cum PV = -221,987.99; Year 5 PV = 425,570.14
    assert result.discounted_payback_years is not None
    assert 4.50 < result.discounted_payback_years < 4.55
    # Exact IRR root must appear in NPV profile with NPV ~ 0
    root_pts = [p for p in result.npv_profile if abs(p.rate - (result.irr or 0.0)) < 1e-6]
    assert root_pts and abs(root_pts[0].npv) < 1e-4


def test_irr_all_zero_stream() -> None:
    res = analyze_irr([0.0, 0.0, 0.0, 0.0])
    assert res.irr_status == IrrStatus.ALL_ZERO
    assert res.irr is None
    assert res.irr_roots == []
    assert res.sign_changes_count == 0
    assert res.irr_warning is not None


@pytest.mark.parametrize(
    "cfs",
    [
        [100.0, 200.0, 300.0],
        [-100.0, -200.0, -300.0],
        [100.0, -300.0, 250.0],
        [-100.0, 150.0, -100.0],
    ],
)
def test_irr_no_real_root_cases(cfs: list[float]) -> None:
    res = analyze_irr(cfs)
    assert res.irr_status == IrrStatus.NO_REAL_ROOT
    assert res.irr is None
    assert res.irr_roots == []
    assert res.irr_warning is not None


def test_irr_multiple_roots_two_and_three_and_closely_spaced() -> None:
    # Classic two roots: 10% and 20%
    res2 = analyze_irr([-100.0, 230.0, -132.0])
    assert res2.irr_status == IrrStatus.MULTIPLE_ROOTS
    assert res2.irr is None
    assert res2.sign_changes_count == 2
    assert len(res2.irr_roots) == 2
    assert res2.irr_roots == pytest.approx([0.10, 0.20], abs=1e-8)

    # Three roots: 10%, 20%, 30% -> -(1+r)^3 + 3.6(1+r)^2 - 4.31(1+r) + 1.716 = 0
    res3 = analyze_irr([-1000.0, 3600.0, -4310.0, 1716.0])
    assert res3.irr_status == IrrStatus.MULTIPLE_ROOTS
    assert res3.irr is None
    assert len(res3.irr_roots) == 3
    assert res3.irr_roots == pytest.approx([0.10, 0.20, 0.30], abs=1e-7)

    # Closely spaced roots: 10.0% and 10.5% -> -(1+r)^2 + 2.205(1+r) - 1.2155 = 0
    res_close = analyze_irr([-1000.0, 2205.0, -1215.5])
    assert res_close.irr_status == IrrStatus.MULTIPLE_ROOTS
    assert len(res_close.irr_roots) == 2
    assert res_close.irr_roots == pytest.approx([0.10, 0.105], abs=1e-6)


def test_irr_tangential_double_root_and_extreme_roots() -> None:
    # Double root at r = 0.0 -> -100 + 200/(1+r) - 100/(1+r)^2 = 0
    res_tan = analyze_irr([-100.0, 200.0, -100.0])
    assert res_tan.irr_status == IrrStatus.SINGLE_ROOT
    assert res_tan.irr == pytest.approx(0.0, abs=1e-6)

    # Extreme high root (> 100): [-1, 500] -> r = 499.0
    res_high = analyze_irr([-1.0, 500.0])
    assert res_high.irr_status == IrrStatus.SINGLE_ROOT
    assert res_high.irr == pytest.approx(499.0, abs=1e-6)

    # Extreme negative root: [-1000, 50] -> r = -0.95
    res_neg = analyze_irr([-1000.0, 50.0])
    assert res_neg.irr_status == IrrStatus.NEGATIVE_IRR
    assert res_neg.irr == pytest.approx(-0.95, abs=1e-6)

    # Leading & trailing zero cash flows: [0, -100, 120, 0] -> r = 0.20
    res_pad = analyze_irr([0.0, -100.0, 120.0, 0.0])
    assert res_pad.irr_status == IrrStatus.SINGLE_ROOT
    assert res_pad.irr == pytest.approx(0.20, abs=1e-8)


def test_irr_borrowing_stream_warning() -> None:
    res = analyze_irr([1000.0, -1200.0])
    assert res.irr_status == IrrStatus.SINGLE_ROOT
    assert res.irr == pytest.approx(0.20, abs=1e-8)
    assert res.irr_warning is not None
    assert "Borrowing-type" in res.irr_warning


def test_mirr_separate_rates_and_edge_cases() -> None:
    cfs = [-1000.0, 600.0, 600.0]
    mirr = calculate_mirr(cfs, finance_rate=0.08, reinvestment_rate=0.14)
    assert mirr == pytest.approx(float(npf.mirr(cfs, 0.08, 0.14)), abs=1e-9)
    assert calculate_mirr([100.0, 200.0], 0.10, 0.10) is None
    assert calculate_mirr([-100.0, -200.0], 0.10, 0.10) is None
    assert calculate_mirr([-100.0], 0.10, 0.10) is None


def test_payback_unrecovered_non_negative_y0_and_later_reversal_warning() -> None:
    pb_unrec, w_unrec = calculate_payback([-1000.0, 300.0, 300.0])
    assert pb_unrec is None
    assert w_unrec is None

    pb_y0_pos, _ = calculate_payback([100.0, 200.0])
    assert pb_y0_pos is None

    pb_rev, w_rev = calculate_payback([-100.0, 150.0, -100.0])
    assert pb_rev == pytest.approx(100.0 / 150.0, abs=1e-8)
    assert w_rev is not None
    assert "reverse cumulative recovery" in w_rev


def test_pi_zero_outlay_and_later_capex_warning() -> None:
    assert calculate_profitability_index([0.0, 100.0, 100.0], 0.10) is None
    assert calculate_profitability_index([100.0, 200.0], 0.10) is None

    val = evaluate_project(
        ProjectAssumptions(
            initial_outlay=1000.0,
            horizon_years=3,
            annual_gross_savings=600.0,
            annual_operating_cost=100.0,
            annual_overrides=(YearOverride(period=2, capex_outflow=600.0),),
        )
    )
    assert val.profitability_index is not None
    assert any("Profitability Index" in w for w in val.warnings)


def test_npv_and_evaluation_validation_and_json_safety() -> None:
    with pytest.raises(DomainValidationError):
        calculate_npv([], 0.12)
    with pytest.raises(DomainValidationError):
        calculate_npv([-100.0, 150.0], -1.0)
    with pytest.raises(DomainValidationError):
        calculate_npv([-100.0, math.inf], 0.10)

    # All-zero valuation produces strictly JSON-safe None fields (zero NaN/Inf)
    zero_val = evaluate_cash_flows([0.0, 0.0, 0.0], 0.12)
    assert zero_val.npv == 0.0
    assert zero_val.irr is None
    assert zero_val.mirr is None
    assert zero_val.profitability_index is None
    assert zero_val.simple_payback_years is None
    assert zero_val.discounted_payback_years is None
    assert zero_val.total_roi is None
    assert zero_val.annualized_roi is None
    assert all(math.isfinite(pt.npv) for pt in zero_val.npv_profile)
    assert count_sign_changes([0.0, 1.0, 0.0, -2.0, 0.0, 3.0]) == 2


def test_irr_extreme_negative_root_and_payback_exact_boundary() -> None:
    # Extreme negative root below -0.999999 -> tests extreme_grid expansion
    res_ext_neg = analyze_irr([-1e7, 5.0])
    assert res_ext_neg.irr_status == IrrStatus.NEGATIVE_IRR
    assert res_ext_neg.irr is not None
    assert res_ext_neg.irr < -0.999999

    # Exact integer payback boundary
    pb_exact, w = calculate_payback([-100.0, 50.0, 50.0])
    assert pb_exact == pytest.approx(2.0)
    assert w is None

    # Profile with high discount rate > 0.35
    val_high_r = evaluate_cash_flows([-1000.0, 600.0, 800.0], discount_rate=0.45)
    assert any(abs(pt.rate - 0.45) < 1e-7 for pt in val_high_r.npv_profile)
