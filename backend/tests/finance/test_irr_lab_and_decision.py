"""Unit tests for the 7 mandatory IRR Lab cases and Explainable Decision Engine."""

from __future__ import annotations

import pytest

from app.finance.decision import DecisionPreferences, evaluate_decision
from app.finance.irr_lab import evaluate_custom_irr_lab, get_canonical_irr_lab_cases
from app.finance.scenarios import (
    ScenarioItemInput,
    analyze_scenarios,
    default_benchmark_scenarios,
)
from app.finance.sensitivity import calculate_breakeven
from app.finance.types import (
    DecisionStatusLabel,
    DecisionVerdict,
    DomainValidationError,
    IrrStatus,
    ProjectAssumptions,
    YearOverride,
)
from app.finance.valuation import evaluate_cash_flows, evaluate_project
from app.simulation.monte_carlo import (
    DistributionParams,
    DistributionSpec,
    MonteCarloRequest,
    run_monte_carlo,
)


def test_irr_lab_all_seven_mandatory_cases() -> None:
    cases = get_canonical_irr_lab_cases()
    assert len(cases) == 7
    by_id = {c.case_id: c for c in cases}

    expected_ids = {
        "multiple_roots",
        "no_real_irr",
        "scale_disparity",
        "timing_crossover",
        "reinvestment_assumption",
        "negative_irr",
        "npv_irr_ranking_conflict",
    }
    assert set(by_id.keys()) == expected_ids

    # 1. Multiple roots: [-100, +230, -132] -> 10% and 20%
    mr = by_id["multiple_roots"]
    assert mr.options[0].valuation.irr is None
    assert mr.options[0].valuation.irr_status == IrrStatus.MULTIPLE_ROOTS
    assert mr.options[0].valuation.irr_roots == pytest.approx([0.10, 0.20], abs=1e-8)

    # 2. No real IRR
    nr = by_id["no_real_irr"]
    assert all(opt.valuation.irr_status == IrrStatus.NO_REAL_ROOT for opt in nr.options)

    # 3. Scale disparity: 1L->1.4L (40% IRR) vs 10L->13L (30% IRR) @ 10%
    sc = by_id["scale_disparity"]
    assert sc.options[0].valuation.irr == pytest.approx(0.40, abs=1e-8)
    assert sc.options[1].valuation.irr == pytest.approx(0.30, abs=1e-8)
    assert sc.options[1].valuation.npv > sc.options[0].valuation.npv
    assert sc.incremental_valuation is not None
    assert sc.incremental_valuation.npv > 0.0

    # 4. Timing crossover with Fisher crossover rate ~ 16.4965%
    tc = by_id["timing_crossover"]
    assert tc.crossover_rate == pytest.approx(0.16496479, abs=1e-6)
    assert tc.options[1].valuation.npv > tc.options[0].valuation.npv
    assert (tc.options[0].valuation.irr or 0) > (tc.options[1].valuation.irr or 0)

    # 5. Reinvestment assumption: IRR > MIRR
    ri = by_id["reinvestment_assumption"]
    assert ri.options[0].valuation.irr is not None
    assert ri.options[0].valuation.mirr is not None
    assert ri.options[0].valuation.irr > ri.options[0].valuation.mirr

    # 6. Negative IRR
    ng = by_id["negative_irr"]
    assert ng.options[0].valuation.irr_status == IrrStatus.NEGATIVE_IRR
    assert (ng.options[0].valuation.irr or 0) < 0.0

    # 7. Mutually exclusive NPV vs IRR ranking conflict with B - A incremental
    rk = by_id["npv_irr_ranking_conflict"]
    assert rk.incremental_cash_flows is not None
    assert rk.incremental_valuation is not None
    assert rk.incremental_valuation.npv > 0.0
    assert (rk.incremental_valuation.irr or 0) > rk.discount_rate


def test_irr_lab_custom_evaluation() -> None:
    single = evaluate_custom_irr_lab([-100.0, 230.0, -132.0], discount_rate=0.15)
    assert single.options[0].valuation.irr_status == IrrStatus.MULTIPLE_ROOTS

    pair = evaluate_custom_irr_lab(
        [-1000.0, 700.0, 600.0],
        discount_rate=0.10,
        compare_cash_flows=[-2000.0, 800.0, 1800.0],
    )
    assert len(pair.options) == 2
    assert pair.incremental_valuation is not None
    assert pair.crossover_rate is not None

    with pytest.raises(DomainValidationError):
        evaluate_custom_irr_lab([])


def test_decision_engine_all_five_verdicts_and_preferences() -> None:
    base = ProjectAssumptions()
    base_val = evaluate_project(base)
    be = calculate_breakeven(base)
    scens = analyze_scenarios(base, default_benchmark_scenarios(base))

    # 1. APPROVE on canonical benchmark without failing downside threshold
    rec_approve = evaluate_decision(base, base_val, scenarios=scens, breakeven=be)
    assert rec_approve.verdict == DecisionVerdict.APPROVE
    assert rec_approve.status_label == DecisionStatusLabel.FINANCIALLY_VIABLE
    assert rec_approve.confidence_score > 70.0
    assert "hypothetical" in rec_approve.disclaimer.lower()

    # 2. CONDITIONAL_APPROVE when Monte Carlo negative NPV probability exceeds preference limit
    mc = run_monte_carlo(
        base,
        MonteCarloRequest(
            iterations=1000,
            seed=42,
            distributions=[
                DistributionSpec(
                    "annual_gross_savings",
                    "normal",
                    DistributionParams(mean=900000.0, std=250000.0, min=100000.0),
                )
            ],
        ),
    )
    rec_cond = evaluate_decision(
        base,
        base_val,
        monte_carlo=mc,
        preferences=DecisionPreferences(max_negative_npv_prob=0.15),
    )
    assert rec_cond.verdict == DecisionVerdict.CONDITIONAL_APPROVE
    assert rec_cond.status_label == DecisionStatusLabel.CONDITIONALLY_VIABLE

    # 2b. CONDITIONAL_APPROVE on multiple IRR roots & payback contradiction
    multi_assump = ProjectAssumptions(
        initial_outlay=10000000.0,
        horizon_years=2,
        discount_rate=0.15,
        annual_overrides=(
            YearOverride(period=0, direct_net_cash_flow=-10000000.0),
            YearOverride(period=1, direct_net_cash_flow=23000000.0),
            YearOverride(period=2, direct_net_cash_flow=-13200000.0),
        ),
    )
    multi_val = evaluate_project(multi_assump)
    rec_multi = evaluate_decision(multi_assump, multi_val)
    assert rec_multi.verdict == DecisionVerdict.CONDITIONAL_APPROVE
    assert any("IRR roots" in c for c in rec_multi.contradictory_indicators)

    # 2c. CONDITIONAL_APPROVE with no real root and Mode B explanation
    no_root_pos = ProjectAssumptions(
        mode="mode_b_detailed_fcf",
        initial_outlay=0.0,
        horizon_years=2,
        discount_rate=0.10,
        annual_gross_savings=100000.0,
        annual_operating_cost=0.0,
        annual_overrides=(
            YearOverride(period=0, direct_net_cash_flow=100000.0),
            YearOverride(period=1, direct_net_cash_flow=-300000.0),
            YearOverride(period=2, direct_net_cash_flow=250000.0),
        ),
    )
    nr_val = evaluate_project(no_root_pos)
    rec_nr = evaluate_decision(no_root_pos, nr_val)
    assert rec_nr.verdict == DecisionVerdict.CONDITIONAL_APPROVE
    assert any("absence of any real IRR root" in c for c in rec_nr.contradictory_indicators)

    # 2d. Tight payback / PI / negative expected NPV scenario contradictions
    tight_assump = ProjectAssumptions(
        initial_outlay=2500000.0,
        horizon_years=5,
        annual_gross_savings=855000.0,
        annual_operating_cost=150000.0,
        discount_rate=0.12,
    )
    tight_val = evaluate_project(tight_assump)
    tight_be = calculate_breakeven(tight_assump)
    neg_scens = analyze_scenarios(
        tight_assump,
        [
            ScenarioItemInput(name="Pessimistic", probability=0.80, annual_gross_savings=600000.0),
            ScenarioItemInput(name="Base", probability=0.20, annual_gross_savings=855000.0),
        ],
    )
    rec_tight = evaluate_decision(
        tight_assump,
        tight_val,
        scenarios=neg_scens,
        breakeven=tight_be,
        preferences=DecisionPreferences(max_payback_years=3.0, min_pi=1.05),
    )
    assert rec_tight.verdict == DecisionVerdict.CONDITIONAL_APPROVE
    assert any("Expected NPV" in c for c in rec_tight.contradictory_indicators)
    assert any("liquidity ceiling" in c for c in rec_tight.contradictory_indicators)

    # 2e. Borrowing-stream sign reversal contradiction
    borrow_val = evaluate_cash_flows([100000.0, -120000.0], discount_rate=0.05)
    rec_borrow = evaluate_decision(ProjectAssumptions(initial_outlay=0.0), borrow_val)
    assert rec_borrow.verdict == DecisionVerdict.REJECT
    assert any("conflicts with NPV" in c for c in rec_borrow.contradictory_indicators)

    # 2f. Invalid decision preference
    with pytest.raises(DomainValidationError):
        evaluate_decision(
            base, base_val, preferences=DecisionPreferences(max_negative_npv_prob=1.5)
        )

    # 3. FINANCIAL_BREAKEVEN when NPV within tolerance
    be_assump = ProjectAssumptions(annual_gross_savings=843524.33)
    be_val = evaluate_project(be_assump)
    rec_be = evaluate_decision(
        be_assump, be_val, preferences=DecisionPreferences(npv_breakeven_tolerance=10000.0)
    )
    assert rec_be.verdict == DecisionVerdict.FINANCIAL_BREAKEVEN
    assert rec_be.status_label == DecisionStatusLabel.FINANCIAL_BREAKEVEN

    # 4. REJECT when NPV < -tolerance
    rej_assump = ProjectAssumptions(annual_gross_savings=650000.0)
    rej_val = evaluate_project(rej_assump)
    rec_rej = evaluate_decision(rej_assump, rej_val)
    assert rec_rej.verdict == DecisionVerdict.REJECT
    assert rec_rej.status_label == DecisionStatusLabel.FINANCIALLY_UNVIABLE

    # 5. DEFER_FOR_REVIEW when all cash flows are zero
    zero_assump = ProjectAssumptions(
        initial_outlay=0.0, annual_gross_savings=0.0, annual_operating_cost=0.0
    )
    zero_val = evaluate_cash_flows([0.0, 0.0, 0.0], 0.12)
    rec_defer = evaluate_decision(zero_assump, zero_val)
    assert rec_defer.verdict == DecisionVerdict.DEFER_FOR_REVIEW
    assert rec_defer.status_label == DecisionStatusLabel.INSUFFICIENT_INFORMATION
