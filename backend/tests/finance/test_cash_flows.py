"""Unit tests for cash flow schedule modeling (Mode A Direct and Mode B Detailed FCF)."""

from __future__ import annotations

import math

import pytest

from app.finance.cash_flows import build_cash_flow_schedule
from app.finance.types import (
    CashFlowMode,
    DepreciationMethod,
    DomainValidationError,
    PriceBasis,
    ProjectAssumptions,
    YearOverride,
    format_inr,
)


def test_canonical_benchmark_mode_a_schedule() -> None:
    assumptions = ProjectAssumptions()
    schedule = build_cash_flow_schedule(assumptions)

    assert schedule.mode == CashFlowMode.MODE_A_DIRECT
    assert len(schedule.rows) == 6
    assert schedule.effective_discount_rate == pytest.approx(0.12)
    assert schedule.rows[0].net_cash_flow == pytest.approx(-2500000.0)
    assert schedule.rows[0].present_value == pytest.approx(-2500000.0)
    for t in range(1, 6):
        row = schedule.rows[t]
        assert row.gross_benefit == pytest.approx(900000.0)
        assert row.operating_cost == pytest.approx(150000.0)
        assert row.depreciation == pytest.approx(0.0)
        assert row.tax == pytest.approx(0.0)
        assert row.net_cash_flow == pytest.approx(750000.0)
    assert schedule.rows[-1].cumulative_cash_flow == pytest.approx(1250000.0)
    assert schedule.rows[-1].cumulative_present_value == pytest.approx(203582.151759, abs=1e-6)


def test_mode_a_ignores_mode_b_fields_and_supports_overrides() -> None:
    assumptions = ProjectAssumptions(
        mode="mode_a_direct",
        initial_outlay=1000.0,
        one_time_implementation_cost_y0=200.0,
        horizon_years=3,
        annual_gross_savings=500.0,
        annual_operating_cost=100.0,
        residual_value=50.0,
        # Mode B values should be completely ignored in Mode A
        tax_rate=0.40,
        savings_realization_pct=0.50,
        implementation_delay_months=12,
        working_capital_pct_of_savings=0.20,
        annual_overrides=(
            YearOverride(period=2, capex_outflow=300.0, one_off_adjustment=25.0),
            YearOverride(period=3, direct_net_cash_flow=-150.0),
        ),
    )
    schedule = build_cash_flow_schedule(assumptions)
    assert [r.net_cash_flow for r in schedule.rows] == pytest.approx(
        [-1200.0, 400.0, 125.0, -150.0]
    )
    assert any("CapEx outflows beyond Year 0" in w for w in schedule.warnings)


def test_y0_breakdown_awareness_never_double_counts() -> None:
    matched = ProjectAssumptions(
        initial_outlay=2500000.0,
        software_license_cost=1000000.0,
        infrastructure_cost=500000.0,
        implementation_cost=750000.0,
        training_cost=250000.0,
    )
    sched_matched = build_cash_flow_schedule(matched)
    assert sched_matched.rows[0].net_cash_flow == pytest.approx(-2500000.0)
    assert not sched_matched.warnings

    mismatched = ProjectAssumptions(
        initial_outlay=2500000.0,
        software_license_cost=1000000.0,
        infrastructure_cost=500000.0,
    )
    sched_mismatched = build_cash_flow_schedule(mismatched)
    assert sched_mismatched.rows[0].net_cash_flow == pytest.approx(-2500000.0)
    assert any("without double-counting" in w for w in sched_mismatched.warnings)


def test_mode_b_reduces_to_mode_a_when_neutral() -> None:
    mode_a = ProjectAssumptions(mode=CashFlowMode.MODE_A_DIRECT)
    mode_b = ProjectAssumptions(
        mode=CashFlowMode.MODE_B_DETAILED_FCF,
        tax_rate=0.0,
        working_capital_pct_of_savings=0.0,
        revenue_growth_rate=0.0,
        cost_inflation_rate=0.0,
        implementation_delay_months=0,
        savings_realization_pct=1.0,
    )
    sched_a = build_cash_flow_schedule(mode_a)
    sched_b = build_cash_flow_schedule(mode_b)
    assert [r.net_cash_flow for r in sched_a.rows] == pytest.approx(
        [r.net_cash_flow for r in sched_b.rows]
    )


def test_mode_b_detailed_fcf_straight_line_tax_wc_and_salvage() -> None:
    assumptions = ProjectAssumptions(
        mode=CashFlowMode.MODE_B_DETAILED_FCF,
        horizon_years=4,
        initial_outlay=2000000.0,
        discount_rate=0.10,
        annual_gross_savings=800000.0,
        additional_annual_revenue=200000.0,
        savings_realization_pct=0.90,
        annual_operating_cost=120000.0,
        residual_value=400000.0,
        tax_rate=0.25,
        depreciation_method=DepreciationMethod.STRAIGHT_LINE,
        useful_life_years=5,  # ending BV after 4 yrs = 2,000,000 - 4*400,000 = 400,000
        initial_working_capital=100000.0,
        working_capital_pct_of_savings=0.10,
        recover_working_capital_at_end=True,
    )
    sched = build_cash_flow_schedule(assumptions)
    assert sched.ending_book_value == pytest.approx(400000.0)
    # Salvage == ending BV -> zero gain/loss tax -> terminal_value == 400000
    assert sched.rows[-1].terminal_value == pytest.approx(400000.0)
    # Cumulative NWC change across Year 0..4 must be 0 when recovered at end
    assert sum(r.delta_working_capital for r in sched.rows) == pytest.approx(0.0)
    # Y1: gross_benefit=920k, opex=120k, dep=400k -> EBIT=400k -> tax=100k -> OCF=700k
    assert sched.rows[1].gross_benefit == pytest.approx(920000.0)
    assert sched.rows[1].ebit == pytest.approx(400000.0)
    assert sched.rows[1].tax == pytest.approx(100000.0)
    assert sched.rows[1].nopat + sched.rows[1].depreciation == pytest.approx(700000.0)


def test_mode_b_wdv_replacement_capex_and_salvage_tax_shield() -> None:
    assumptions = ProjectAssumptions(
        mode=CashFlowMode.MODE_B_DETAILED_FCF,
        horizon_years=3,
        initial_outlay=1000000.0,
        annual_gross_savings=600000.0,
        annual_operating_cost=100000.0,
        residual_value=100000.0,
        tax_rate=0.25,
        depreciation_method=DepreciationMethod.WDV,
        wdv_rate=0.40,
        replacement_capex_year=2,
        replacement_capex_amount=200000.0,
    )
    sched = build_cash_flow_schedule(assumptions)
    # Initial BV: 1M -> Y1 dep 400k (BV 600k) -> Y2 dep 240k (BV 360k) -> Y3 dep 144k (BV 216k)
    # Repl CapEx in Y2: 200k -> Y2 dep 80k (BV 120k) -> Y3 dep 48k (BV 72k)
    assert sched.rows[1].depreciation == pytest.approx(400000.0)
    assert sched.rows[2].capex_outflow == pytest.approx(200000.0)
    assert sched.rows[2].depreciation == pytest.approx(240000.0 + 80000.0)
    assert sched.rows[3].depreciation == pytest.approx(144000.0 + 48000.0)
    assert sched.ending_book_value == pytest.approx(216000.0 + 72000.0)
    # Salvage 100k < ending BV 288k -> loss of 188k -> tax shield 47k -> terminal = 147k
    assert sched.rows[3].terminal_value == pytest.approx(100000.0 + (288000.0 - 100000.0) * 0.25)


def test_mode_b_allow_negative_tax_shield_and_delay_ramp() -> None:
    assumptions_no_shield = ProjectAssumptions(
        mode=CashFlowMode.MODE_B_DETAILED_FCF,
        horizon_years=3,
        initial_outlay=1500000.0,
        annual_gross_savings=600000.0,
        annual_operating_cost=200000.0,
        implementation_delay_months=18,  # Y1: 0%, Y2: 50%, Y3: 100%
        tax_rate=0.25,
        allow_negative_tax_shield=False,
    )
    sched_no = build_cash_flow_schedule(assumptions_no_shield)
    assert sched_no.rows[1].gross_benefit == pytest.approx(0.0)
    assert sched_no.rows[1].ebit < 0.0
    assert sched_no.rows[1].tax == pytest.approx(0.0)
    assert sched_no.rows[2].gross_benefit == pytest.approx(300000.0)
    assert sched_no.rows[3].gross_benefit == pytest.approx(600000.0)
    assert any("Implementation delay" in w for w in sched_no.warnings)

    assumptions_shield = ProjectAssumptions(
        mode=CashFlowMode.MODE_B_DETAILED_FCF,
        horizon_years=3,
        initial_outlay=1500000.0,
        annual_gross_savings=600000.0,
        annual_operating_cost=200000.0,
        implementation_delay_months=18,
        tax_rate=0.25,
        allow_negative_tax_shield=True,
    )
    sched_yes = build_cash_flow_schedule(assumptions_shield)
    assert sched_yes.rows[1].tax == pytest.approx(sched_yes.rows[1].ebit * 0.25)
    assert sched_yes.rows[1].tax < 0.0


def test_mode_b_real_price_basis_fisher_rate_and_warnings() -> None:
    assumptions = ProjectAssumptions(
        mode=CashFlowMode.MODE_B_DETAILED_FCF,
        price_basis=PriceBasis.REAL,
        discount_rate=0.12,
        inflation_rate=0.05,
        revenue_growth_rate=0.04,  # mismatch in real mode -> warns & keeps real constant terms
        cost_inflation_rate=0.05,
        horizon_years=3,
        annual_gross_savings=500000.0,
        annual_operating_cost=100000.0,
    )
    sched = build_cash_flow_schedule(assumptions)
    expected_real_r = (1.12 / 1.05) - 1.0
    assert sched.effective_discount_rate == pytest.approx(expected_real_r)
    assert sched.rows[2].gross_benefit == pytest.approx(500000.0)
    assert sched.rows[2].operating_cost == pytest.approx(100000.0)
    assert any("price_basis is 'real'" in w for w in sched.warnings)

    nom_warn = ProjectAssumptions(
        mode=CashFlowMode.MODE_B_DETAILED_FCF,
        price_basis=PriceBasis.NOMINAL,
        inflation_rate=0.05,
        revenue_growth_rate=0.0,
        cost_inflation_rate=0.0,
    )
    sched_nom = build_cash_flow_schedule(nom_warn)
    assert any("price_basis is 'nominal'" in w for w in sched_nom.warnings)


def test_format_inr_indian_grouping() -> None:
    assert format_inr(2500000.0) == "₹25,00,000.00"
    assert format_inr(-697611.90) == "-₹6,97,611.90"
    assert format_inr(123.45) == "₹123.45"


@pytest.mark.parametrize(
    "bad_kwargs",
    [
        {"horizon_years": 0},
        {"discount_rate": -1.0},
        {"discount_rate": math.nan},
        {"initial_outlay": -100.0},
        {"mode": "mode_b_detailed_fcf", "tax_rate": 1.2},
        {"mode": "mode_b_detailed_fcf", "implementation_delay_months": 25},
        {"mode": "mode_b_detailed_fcf", "depreciation_method": "wdv", "wdv_rate": 1.0},
        {"mode": "mode_b_detailed_fcf", "replacement_capex_year": 10},
        {"annual_overrides": (YearOverride(period=6),)},
        {
            "annual_overrides": (
                YearOverride(period=1, gross_benefit=10.0),
                YearOverride(period=1, gross_benefit=20.0),
            )
        },
    ],
)
def test_validation_rejects_invalid_assumptions(bad_kwargs: dict) -> None:
    with pytest.raises(DomainValidationError):
        build_cash_flow_schedule(ProjectAssumptions(**bad_kwargs))


def test_mode_b_extra_edge_cases_and_invalid_inputs() -> None:
    # Real price basis with inflation_rate == 0 warns cleanly; useful_life < horizon stops dep early
    assumptions = ProjectAssumptions(
        mode=CashFlowMode.MODE_B_DETAILED_FCF,
        price_basis=PriceBasis.REAL,
        inflation_rate=0.0,
        horizon_years=4,
        useful_life_years=2,
        initial_outlay=1000000.0,
        annual_gross_savings=500000.0,
        annual_operating_cost=50000.0,
        initial_working_capital=100000.0,
        recover_working_capital_at_end=False,
        annual_overrides=(
            YearOverride(period=2, delta_working_capital=25000.0),
            YearOverride(period=4, direct_net_cash_flow=420000.0),
        ),
    )
    sched = build_cash_flow_schedule(assumptions)
    assert sched.rows[1].depreciation == pytest.approx(500000.0)
    assert sched.rows[3].depreciation == pytest.approx(0.0)
    assert sched.rows[2].delta_working_capital == pytest.approx(25000.0)
    assert sched.rows[4].net_cash_flow == pytest.approx(420000.0)
    assert any("inflation_rate = 0%" in w for w in sched.warnings)
    assert any("direct_net_cash_flow override" in w for w in sched.warnings)

    # Fisher real rate <= -1.0 (e.g. underflow to -1.0) must fail validation
    with pytest.raises(DomainValidationError):
        build_cash_flow_schedule(
            ProjectAssumptions(
                mode=CashFlowMode.MODE_B_DETAILED_FCF,
                price_basis=PriceBasis.REAL,
                discount_rate=-0.999999999999,
                inflation_rate=1e8,
            )
        )

    # Bad depreciation method / currency / price basis / useful life
    with pytest.raises(DomainValidationError):
        build_cash_flow_schedule(ProjectAssumptions(mode="unknown"))
    with pytest.raises(DomainValidationError):
        build_cash_flow_schedule(ProjectAssumptions(currency="JPY"))
    with pytest.raises(DomainValidationError):
        build_cash_flow_schedule(ProjectAssumptions(price_basis="bad"))
    with pytest.raises(DomainValidationError):
        build_cash_flow_schedule(ProjectAssumptions(depreciation_method="macrs"))
    with pytest.raises(DomainValidationError):
        build_cash_flow_schedule(
            ProjectAssumptions(mode=CashFlowMode.MODE_B_DETAILED_FCF, useful_life_years=0)
        )
