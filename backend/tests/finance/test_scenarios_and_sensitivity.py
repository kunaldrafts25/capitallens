"""Unit tests for Scenario Analysis, Tornado, Two-Way Sensitivity, and Break-Even."""

from __future__ import annotations

from dataclasses import replace

import pytest

from app.finance.scenarios import (
    ScenarioItemInput,
    analyze_scenarios,
    default_benchmark_scenarios,
)
from app.finance.sensitivity import (
    calculate_breakeven,
    tornado_sensitivity,
    two_way_sensitivity,
)
from app.finance.types import CashFlowMode, DomainValidationError, ProjectAssumptions
from app.finance.valuation import evaluate_project


def test_canonical_benchmark_scenarios_exact() -> None:
    base = ProjectAssumptions()
    scens = default_benchmark_scenarios(base)
    res = analyze_scenarios(base, scens, project_id="benchmark")

    assert res.probability_sum == pytest.approx(1.0)
    by_name = {s.name: s for s in res.scenarios}
    assert by_name["Pessimistic"].valuation.npv == pytest.approx(-697611.898827, abs=1e-6)
    assert by_name["Base"].valuation.npv == pytest.approx(203582.151759, abs=1e-6)
    assert by_name["Optimistic"].valuation.npv == pytest.approx(1104776.202345, abs=1e-6)
    # 0.25*(-697611.90) + 0.50*(203582.15) + 0.25*(1104776.20) == 203582.151759
    assert res.expected_npv == pytest.approx(203582.151759, abs=1e-6)
    assert res.npv_std_dev > 0.0
    assert res.npv_coefficient_of_variation == pytest.approx(
        res.npv_std_dev / abs(res.expected_npv)
    )


def test_scenarios_mode_b_overrides_and_probability_rules() -> None:
    base = ProjectAssumptions(mode=CashFlowMode.MODE_B_DETAILED_FCF)
    scens = [
        ScenarioItemInput(
            name="Delayed Low Realization",
            probability=0.4,
            savings_realization_pct=0.75,
            implementation_delay_months=6,
            revenue_growth_rate=0.0,
            horizon_years=4,
        ),
        ScenarioItemInput(
            name="High Growth",
            probability=0.6,
            savings_realization_pct=1.0,
            implementation_delay_months=0,
            revenue_growth_rate=0.08,
        ),
    ]
    res = analyze_scenarios(base, scens)
    assert res.scenarios[0].valuation.npv < res.scenarios[1].valuation.npv

    with pytest.raises(DomainValidationError):
        analyze_scenarios(base, [ScenarioItemInput(name="Only", probability=0.5)])

    # Non-strict mode normalizes weights and emits warning
    norm_res = analyze_scenarios(
        base,
        [
            ScenarioItemInput(name="A", probability=0.4),
            ScenarioItemInput(name="B", probability=0.4),
        ],
        strict_probabilities=False,
    )
    assert norm_res.probability_sum == pytest.approx(0.8)
    assert any("normalized" in w for w in norm_res.warnings)


def test_tornado_sensitivity_ranking_and_mode_b_drivers() -> None:
    mode_a = ProjectAssumptions()
    tornado_a = tornado_sensitivity(mode_a, variation_pct=0.20)
    assert len(tornado_a) >= 5
    # Verify descending swing order
    swings = [item.swing_abs for item in tornado_a]
    assert swings == sorted(swings, reverse=True)
    # Gross savings ±20% is top NPV driver in Mode A benchmark
    assert tornado_a[0].variable_key == "annual_gross_savings"

    mode_b = ProjectAssumptions(
        mode=CashFlowMode.MODE_B_DETAILED_FCF,
        revenue_growth_rate=0.03,
        implementation_delay_months=3,
    )
    tornado_b = tornado_sensitivity(mode_b, variation_pct=0.20)
    keys_b = {item.variable_key for item in tornado_b}
    assert {
        "savings_realization_pct",
        "revenue_growth_rate",
        "implementation_delay_months",
    }.issubset(keys_b)

    with pytest.raises(DomainValidationError):
        tornado_sensitivity(mode_a, variation_pct=1.5)


def test_two_way_sensitivity_matrix_shape_and_values() -> None:
    base = ProjectAssumptions()
    x_vals = [700000.0, 900000.0, 1100000.0]
    y_vals = [0.10, 0.12, 0.15, 0.18]
    mat = two_way_sensitivity(
        base,
        x_variable="annual_gross_savings",
        y_variable="discount_rate",
        x_values=x_vals,
        y_values=y_vals,
    )
    assert len(mat.npv_matrix) == 4
    assert len(mat.npv_matrix[0]) == 3
    assert len(mat.irr_matrix) == 4
    # Cell [y=1 (0.12)][x=1 (900000)] matches base benchmark
    assert mat.npv_matrix[1][1] == pytest.approx(203582.151759, abs=1e-6)
    assert mat.irr_matrix[1][1] == pytest.approx(0.15238237, abs=1e-7)

    with pytest.raises(DomainValidationError):
        two_way_sensitivity(base, "discount_rate", "discount_rate", [0.1], [0.1])


def test_breakeven_all_five_drivers_mode_a_and_mode_b() -> None:
    mode_a = ProjectAssumptions()
    be_a = {item.variable_key: item for item in calculate_breakeven(mode_a)}
    assert len(be_a) == 5
    assert be_a["annual_gross_savings"].achieved is True
    assert be_a["annual_gross_savings"].break_even_value == pytest.approx(843524.329853, abs=1e-5)
    assert be_a["initial_outlay"].break_even_value == pytest.approx(2703582.151759, abs=1e-5)
    assert be_a["annual_operating_cost"].break_even_value == pytest.approx(206475.670147, abs=1e-5)
    assert be_a["discount_rate"].break_even_value == pytest.approx(0.15238237, abs=1e-7)
    # Mode A savings_realization_pct is Mode B only
    assert be_a["savings_realization_pct"].achieved is False

    # Mode B solves all 5 drivers with exact NPV=0 plug-back verification
    mode_b = ProjectAssumptions(
        mode=CashFlowMode.MODE_B_DETAILED_FCF,
        initial_outlay=2500000.0,
        annual_gross_savings=1200000.0,
        annual_operating_cost=150000.0,
        tax_rate=0.25,
        savings_realization_pct=0.95,
    )
    be_b = calculate_breakeven(mode_b)
    assert all(item.achieved for item in be_b)
    for item in be_b:
        assert item.break_even_value is not None
        perturbed = replace(mode_b, **{item.variable_key: item.break_even_value})
        assert evaluate_project(perturbed).npv == pytest.approx(0.0, abs=1e-2)


def test_sensitivity_breakeven_edge_cases_and_two_way_discrete_drivers() -> None:
    # Unachievable break-even cases
    already_profitable = ProjectAssumptions(
        mode=CashFlowMode.MODE_B_DETAILED_FCF,
        initial_outlay=100000.0,
        annual_gross_savings=100000.0,
        additional_annual_revenue=500000.0,
        annual_operating_cost=50000.0,
        tax_rate=0.0,
        horizon_years=5,
    )
    be_prof = {b.variable_key: b for b in calculate_breakeven(already_profitable)}
    assert be_prof["annual_gross_savings"].achieved is False

    no_inflows = ProjectAssumptions(
        initial_outlay=100000.0,
        annual_gross_savings=0.0,
        annual_operating_cost=50000.0,
        horizon_years=3,
    )
    be_none = {b.variable_key: b for b in calculate_breakeven(no_inflows)}
    assert be_none["initial_outlay"].achieved is False
    assert be_none["annual_operating_cost"].achieved is False
    assert be_none["discount_rate"].achieved is False

    # Mode B real price basis break-even discount_rate
    real_mode_b = ProjectAssumptions(
        mode=CashFlowMode.MODE_B_DETAILED_FCF,
        price_basis="real",
        inflation_rate=0.05,
        initial_outlay=2500000.0,
        annual_gross_savings=1200000.0,
        annual_operating_cost=150000.0,
    )
    be_real = {
        b.variable_key: b for b in calculate_breakeven(real_mode_b, drivers=["discount_rate"])
    }
    assert be_real["discount_rate"].achieved is True
    assert be_real["discount_rate"].break_even_value is not None
    assert evaluate_project(
        replace(real_mode_b, discount_rate=be_real["discount_rate"].break_even_value)
    ).npv == pytest.approx(0.0, abs=1e-2)

    # Mode B zero-baseline Tornado drivers & two-way discrete horizon/delay
    zero_mode_b = ProjectAssumptions(
        mode=CashFlowMode.MODE_B_DETAILED_FCF,
        residual_value=100000.0,
        revenue_growth_rate=0.0,
        implementation_delay_months=0,
        discount_rate=0.0,
    )
    torn = tornado_sensitivity(zero_mode_b)
    assert any(t.variable_key == "residual_value" for t in torn)
    mat = two_way_sensitivity(
        zero_mode_b,
        x_variable="horizon_years",
        y_variable="implementation_delay_months",
        x_values=[3, 5],
        y_values=[0, 6],
    )
    assert len(mat.npv_matrix) == 2
    assert len(mat.npv_matrix[0]) == 2
