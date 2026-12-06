"""Unit and statistical verification tests for seeded Monte Carlo risk simulation."""

from __future__ import annotations

import numpy as np
import pytest

from app.finance.types import (
    CashFlowMode,
    CorrelationMode,
    DepreciationMethod,
    DomainValidationError,
    PriceBasis,
    ProjectAssumptions,
)
from app.finance.valuation import evaluate_project
from app.simulation.monte_carlo import (
    DistributionParams,
    DistributionSpec,
    MonteCarloRequest,
    run_monte_carlo,
)


def test_monte_carlo_seed_bit_reproducibility_independent_and_correlated() -> None:
    base = ProjectAssumptions()
    dists = [
        DistributionSpec(
            "annual_gross_savings",
            "triangular",
            DistributionParams(min=650000.0, mode=900000.0, max=1150000.0),
        ),
        DistributionSpec(
            "annual_operating_cost",
            "normal",
            DistributionParams(mean=150000.0, std=20000.0, min=80000.0, max=250000.0),
        ),
        DistributionSpec(
            "discount_rate",
            "uniform",
            DistributionParams(min=0.10, max=0.14),
        ),
    ]
    corr = [
        [1.0, 0.35, -0.20],
        [0.35, 1.0, 0.10],
        [-0.20, 0.10, 1.0],
    ]

    r1 = run_monte_carlo(base, MonteCarloRequest(iterations=1000, seed=42, distributions=dists))
    r2 = run_monte_carlo(base, MonteCarloRequest(iterations=1000, seed=42, distributions=dists))
    r3 = run_monte_carlo(base, MonteCarloRequest(iterations=1000, seed=99, distributions=dists))

    assert r1.correlation_mode == CorrelationMode.INDEPENDENT
    assert r1.mean_npv == r2.mean_npv
    assert r1.percentiles == r2.percentiles
    assert r1.var_5_pct == r2.var_5_pct
    assert r1.cvar_5_pct == r2.cvar_5_pct
    assert r1.prob_npv_positive == r2.prob_npv_positive
    assert r1.mean_npv != r3.mean_npv

    c1 = run_monte_carlo(
        base,
        MonteCarloRequest(iterations=1000, seed=42, distributions=dists, correlation_matrix=corr),
    )
    c2 = run_monte_carlo(
        base,
        MonteCarloRequest(iterations=1000, seed=42, distributions=dists, correlation_matrix=corr),
    )
    assert c1.correlation_mode == CorrelationMode.CORRELATED
    assert c1.mean_npv == c2.mean_npv
    assert c1.percentiles == c2.percentiles
    assert c1.std_npv != r1.std_npv


def test_monte_carlo_lognormal_parameterization_and_truncated_normal_bounds() -> None:
    # Linear 1-period mapping: NPV = annual_gross_savings (h=1, r=0, opex=0, outlay=0)
    unit_proj = ProjectAssumptions(
        horizon_years=1,
        initial_outlay=0.0,
        annual_operating_cost=0.0,
        discount_rate=0.0,
        annual_gross_savings=100.0,
    )
    target_mean = 900000.0
    target_std = 120000.0
    res_log = run_monte_carlo(
        unit_proj,
        MonteCarloRequest(
            iterations=20000,
            seed=42,
            distributions=[
                DistributionSpec(
                    "annual_gross_savings",
                    "lognormal",
                    DistributionParams(mean=target_mean, std=target_std),
                )
            ],
        ),
    )
    assert res_log.mean_npv == pytest.approx(target_mean, rel=0.015)
    assert res_log.std_npv == pytest.approx(target_std, rel=0.03)
    assert res_log.min_npv > 0.0

    res_trunc = run_monte_carlo(
        unit_proj,
        MonteCarloRequest(
            iterations=5000,
            seed=7,
            distributions=[
                DistributionSpec(
                    "annual_gross_savings",
                    "normal",
                    DistributionParams(mean=500.0, std=200.0, min=350.0, max=650.0),
                )
            ],
        ),
    )
    assert res_trunc.min_npv >= 350.0 - 1e-9
    assert res_trunc.max_npv <= 650.0 + 1e-9


def test_monte_carlo_correlation_direction_and_psd_boundary() -> None:
    base = ProjectAssumptions(horizon_years=1, initial_outlay=0.0, discount_rate=0.0)
    dists = [
        DistributionSpec(
            "annual_gross_savings",
            "normal",
            DistributionParams(mean=1000.0, std=100.0),
        ),
        DistributionSpec(
            "annual_operating_cost",
            "normal",
            DistributionParams(mean=500.0, std=100.0),
        ),
    ]
    # Positive correlation between savings and cost reduces spread of (savings - cost)
    res_pos = run_monte_carlo(
        base,
        MonteCarloRequest(
            iterations=5000,
            seed=42,
            distributions=dists,
            correlation_matrix=[[1.0, 0.9], [0.9, 1.0]],
        ),
    )
    # Negative correlation amplifies spread of (savings - cost)
    res_neg = run_monte_carlo(
        base,
        MonteCarloRequest(
            iterations=5000,
            seed=42,
            distributions=dists,
            correlation_matrix=[[1.0, -0.9], [-0.9, 1.0]],
        ),
    )
    assert res_pos.std_npv < res_neg.std_npv

    # Singular PSD boundary (correlation == 1.0) should still run cleanly
    res_psd_boundary = run_monte_carlo(
        base,
        MonteCarloRequest(
            iterations=500,
            seed=42,
            distributions=dists,
            correlation_matrix=[[1.0, 1.0], [1.0, 1.0]],
        ),
    )
    assert res_psd_boundary.std_npv < 5.0


def test_monte_carlo_mode_b_vectorized_parity_and_outputs() -> None:
    mode_b = ProjectAssumptions(
        mode=CashFlowMode.MODE_B_DETAILED_FCF,
        horizon_years=5,
        initial_outlay=2500000.0,
        annual_gross_savings=1100000.0,
        annual_operating_cost=160000.0,
        residual_value=200000.0,
        discount_rate=0.12,
        tax_rate=0.25,
        depreciation_method=DepreciationMethod.WDV,
        wdv_rate=0.25,
        replacement_capex_year=3,
        replacement_capex_amount=150000.0,
        initial_working_capital=50000.0,
        working_capital_pct_of_savings=0.05,
        implementation_delay_months=3,
        revenue_growth_rate=0.04,
        cost_inflation_rate=0.03,
        price_basis=PriceBasis.NOMINAL,
    )
    det_val = evaluate_project(mode_b)

    # Degenerate zero-width simulation must match evaluate_project bit-for-bit
    mc_exact = run_monte_carlo(
        mode_b,
        MonteCarloRequest(
            iterations=200,
            seed=42,
            bins=10,
            distributions=[
                DistributionSpec(
                    "annual_gross_savings",
                    "uniform",
                    DistributionParams(min=1100000.0, max=1100000.0),
                ),
                DistributionSpec(
                    "revenue_growth_rate",
                    "normal",
                    DistributionParams(mean=0.04, std=0.0),
                ),
                DistributionSpec(
                    "implementation_delay_months",
                    "uniform",
                    DistributionParams(min=3.0, max=3.0),
                ),
            ],
        ),
    )
    assert mc_exact.mean_npv == pytest.approx(det_val.npv, abs=1e-6)
    assert mc_exact.cvar_5_pct <= mc_exact.var_5_pct + 1e-9
    assert sum(b.count for b in mc_exact.histogram) == 200
    assert mc_exact.cdf_curve[0].cumulative_prob == pytest.approx(0.0)
    assert mc_exact.cdf_curve[-1].cumulative_prob == pytest.approx(1.0)
    assert "conditional probabilities" in mc_exact.disclaimer.lower()


@pytest.mark.parametrize(
    "bad_corr",
    [
        [[1.0, 0.9, 0.9], [0.9, 1.0, -0.9], [0.9, -0.9, 1.0]],  # non-PSD
        [[1.0, 0.5, 0.0], [0.2, 1.0, 0.0], [0.0, 0.0, 1.0]],  # asymmetric
        [[0.9, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]],  # non-unit diagonal
        [[1.0, 0.0], [0.0, 1.0]],  # wrong size for 3 distributions
    ],
)
def test_monte_carlo_rejects_invalid_correlation_matrices(bad_corr: list[list[float]]) -> None:
    dists = [
        DistributionSpec("annual_gross_savings", "uniform", DistributionParams(min=100, max=200)),
        DistributionSpec("annual_operating_cost", "uniform", DistributionParams(min=10, max=20)),
        DistributionSpec("discount_rate", "uniform", DistributionParams(min=0.1, max=0.15)),
    ]
    with pytest.raises(DomainValidationError):
        run_monte_carlo(
            ProjectAssumptions(),
            MonteCarloRequest(iterations=200, distributions=dists, correlation_matrix=bad_corr),
        )


def test_monte_carlo_rejects_invalid_requests() -> None:
    valid_dists = [
        DistributionSpec("annual_gross_savings", "uniform", DistributionParams(min=100, max=200))
    ]
    with pytest.raises(DomainValidationError):
        run_monte_carlo(
            ProjectAssumptions(), MonteCarloRequest(iterations=50, distributions=valid_dists)
        )
    with pytest.raises(DomainValidationError):
        run_monte_carlo(
            ProjectAssumptions(), MonteCarloRequest(iterations=60000, distributions=valid_dists)
        )
    with pytest.raises(DomainValidationError):
        run_monte_carlo(ProjectAssumptions(), MonteCarloRequest(iterations=200, distributions=[]))
    with pytest.raises(DomainValidationError):
        run_monte_carlo(
            ProjectAssumptions(),
            MonteCarloRequest(
                iterations=200,
                distributions=[
                    DistributionSpec(
                        "discount_rate", "uniform", DistributionParams(min=-1.2, max=0.1)
                    )
                ],
            ),
        )
    # Non-conventional cash flow branch inside _compute_prob_irr_above_hurdle
    non_conv = ProjectAssumptions(
        initial_outlay=100.0,
        horizon_years=2,
        annual_gross_savings=230.0,
        annual_operating_cost=0.0,
    )
    res_nc = run_monte_carlo(
        non_conv,
        MonteCarloRequest(
            iterations=200,
            seed=42,
            distributions=[
                DistributionSpec(
                    "residual_value", "uniform", DistributionParams(min=-362.0, max=-360.0)
                )
            ],
        ),
    )
    assert np.isfinite(res_nc.prob_irr_above_hurdle)


def test_monte_carlo_additional_branches_and_validation() -> None:
    # Lognormal with explicit min & max bounds + Mode A warning for Mode B vars
    res_bounds = run_monte_carlo(
        ProjectAssumptions(horizon_years=2, initial_outlay=100.0, annual_operating_cost=0.0),
        MonteCarloRequest(
            iterations=500,
            seed=42,
            distributions=[
                DistributionSpec(
                    "annual_gross_savings",
                    "lognormal",
                    DistributionParams(mean=500.0, std=150.0, min=350.0, max=700.0),
                ),
                DistributionSpec(
                    "revenue_growth_rate",
                    "uniform",
                    DistributionParams(min=0.01, max=0.05),
                ),
            ],
        ),
    )
    assert any("Mode A Direct ignores" in w for w in res_bounds.warnings)

    # Mode B real price basis + annual_overrides in simulation
    from app.finance.types import YearOverride

    mode_b_real = ProjectAssumptions(
        mode=CashFlowMode.MODE_B_DETAILED_FCF,
        price_basis=PriceBasis.REAL,
        inflation_rate=0.05,
        horizon_years=3,
        annual_overrides=(
            YearOverride(period=1, gross_benefit=1000000.0),
            YearOverride(period=3, direct_net_cash_flow=950000.0),
        ),
    )
    det = evaluate_project(mode_b_real)
    mc_real = run_monte_carlo(
        mode_b_real,
        MonteCarloRequest(
            iterations=150,
            seed=42,
            distributions=[
                DistributionSpec(
                    "residual_value",
                    "triangular",
                    DistributionParams(min=0.0, mode=0.0, max=0.0),
                )
            ],
        ),
    )
    assert mc_real.mean_npv == pytest.approx(det.npv, abs=1e-6)

    # Distribution validation rejections
    bad_specs = [
        DistributionSpec("unknown_var", "uniform", DistributionParams(min=1, max=2)),
        DistributionSpec("annual_gross_savings", "poisson", DistributionParams(mean=10)),
        DistributionSpec("annual_gross_savings", "uniform", DistributionParams(min=10)),
        DistributionSpec("annual_gross_savings", "uniform", DistributionParams(min=20, max=10)),
        DistributionSpec("annual_gross_savings", "triangular", DistributionParams(min=1, max=3)),
        DistributionSpec(
            "annual_gross_savings", "triangular", DistributionParams(min=10, mode=5, max=20)
        ),
        DistributionSpec("annual_gross_savings", "normal", DistributionParams(mean=10)),
        DistributionSpec("annual_gross_savings", "normal", DistributionParams(mean=10, std=-1)),
        DistributionSpec(
            "annual_gross_savings",
            "normal",
            DistributionParams(mean=10, std=2, min=20, max=10),
        ),
        DistributionSpec("annual_gross_savings", "lognormal", DistributionParams(mean=0, std=1)),
        DistributionSpec(
            "annual_gross_savings",
            "lognormal",
            DistributionParams(mean=100, std=10, min=0),
        ),
        DistributionSpec(
            "annual_gross_savings",
            "lognormal",
            DistributionParams(mean=100, std=10, min=50, max=20),
        ),
        DistributionSpec("initial_outlay", "uniform", DistributionParams(min=-1, max=10)),
        DistributionSpec(
            "implementation_delay_months", "uniform", DistributionParams(min=-1, max=5)
        ),
        DistributionSpec(
            "implementation_delay_months", "uniform", DistributionParams(min=0, max=30)
        ),
    ]
    for spec in bad_specs:
        with pytest.raises(DomainValidationError):
            run_monte_carlo(
                ProjectAssumptions(), MonteCarloRequest(iterations=100, distributions=[spec])
            )
