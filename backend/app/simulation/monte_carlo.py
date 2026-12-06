"""Seeded Monte Carlo risk simulation with independent & Gaussian-copula correlated sampling."""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass, field

import numpy as np
from scipy import stats

from app.finance.cash_flows import validate_project_assumptions
from app.finance.irr import analyze_irr
from app.finance.types import (
    CashFlowMode,
    CorrelationMode,
    DepreciationMethod,
    DistributionType,
    DomainValidationError,
    MonteCarloVariableKey,
    PriceBasis,
    ProjectAssumptions,
    YearOverride,
    ensure_finite,
)

SUPPORTED_MC_VARIABLES: tuple[str, ...] = (
    "annual_gross_savings",
    "annual_operating_cost",
    "initial_outlay",
    "discount_rate",
    "residual_value",
    "revenue_growth_rate",
    "implementation_delay_months",
)

MC_DISCLAIMER = (
    "Monte Carlo simulation results represent conditional probabilities derived from the "
    "specified input distributions, correlation structure, and project cash flow model; they do "
    "not constitute guaranteed real-world outcomes."
)


@dataclass(frozen=True, slots=True)
class DistributionParams:
    """Parameters for Uniform, Triangular, Normal/Truncated-Normal, or Lognormal marginals."""

    min: float | None = None
    mode: float | None = None
    max: float | None = None
    mean: float | None = None
    std: float | None = None


@dataclass(frozen=True, slots=True)
class DistributionSpec:
    """Stochastic distribution specification for one model input variable."""

    variable_key: MonteCarloVariableKey
    distribution: DistributionType | str
    params: DistributionParams


@dataclass(frozen=True, slots=True)
class MonteCarloRequest:
    """Configuration for a reproducible Monte Carlo simulation run."""

    iterations: int = 10000
    seed: int = 42
    bins: int = 30
    distributions: tuple[DistributionSpec, ...] | list[DistributionSpec] = field(
        default_factory=tuple
    )
    correlation_matrix: list[list[float]] | tuple[tuple[float, ...], ...] | None = None


@dataclass(frozen=True, slots=True)
class PercentileSummary:
    """Summary NPV quantiles across Monte Carlo realizations."""

    p5: float
    p10: float
    p25: float
    p50: float
    p75: float
    p90: float
    p95: float


@dataclass(frozen=True, slots=True)
class HistogramBin:
    """Single histogram bucket of simulated NPV realizations."""

    bin_start: float
    bin_end: float
    count: int
    density: float


@dataclass(frozen=True, slots=True)
class CdfPoint:
    """Single point on the empirical cumulative distribution curve."""

    value: float
    cumulative_prob: float


@dataclass(frozen=True, slots=True)
class MonteCarloResult:
    """Complete seeded Monte Carlo simulation output matching MonteCarloResponse DTO."""

    project_id: str
    iterations: int
    seed: int
    hurdle_rate: float
    correlation_mode: CorrelationMode
    disclaimer: str
    mean_npv: float
    median_npv: float
    std_npv: float
    min_npv: float
    max_npv: float
    prob_npv_positive: float
    prob_irr_above_hurdle: float
    var_5_pct: float
    cvar_5_pct: float
    percentiles: PercentileSummary
    histogram: list[HistogramBin]
    cdf_curve: list[CdfPoint]
    warnings: list[str] = field(default_factory=list)


def _validate_distribution_spec(spec: DistributionSpec, idx: int) -> DistributionType:
    if spec.variable_key not in SUPPORTED_MC_VARIABLES:
        raise DomainValidationError(
            f"Unsupported Monte Carlo variable: {spec.variable_key}.",
            field_name=f"distributions[{idx}].variable_key",
        )
    try:
        dist_type = DistributionType(spec.distribution)
    except ValueError as exc:
        raise DomainValidationError(
            f"Unsupported distribution type: {spec.distribution}.",
            field_name=f"distributions[{idx}].distribution",
        ) from exc

    p = spec.params
    for attr in ("min", "mode", "max", "mean", "std"):
        val = getattr(p, attr)
        if val is not None:
            ensure_finite(val, f"distributions[{idx}].params.{attr}")

    if dist_type == DistributionType.UNIFORM:
        if p.min is None or p.max is None:
            raise DomainValidationError(
                "Uniform distribution requires 'min' and 'max'.",
                field_name=f"distributions[{idx}].params",
            )
        if p.min > p.max:
            raise DomainValidationError(
                "Uniform distribution requires min <= max.",
                field_name=f"distributions[{idx}].params.min",
            )
    elif dist_type == DistributionType.TRIANGULAR:
        if p.min is None or p.mode is None or p.max is None:
            raise DomainValidationError(
                "Triangular distribution requires 'min', 'mode', and 'max'.",
                field_name=f"distributions[{idx}].params",
            )
        if not (p.min <= p.mode <= p.max):
            raise DomainValidationError(
                "Triangular distribution requires min <= mode <= max.",
                field_name=f"distributions[{idx}].params.mode",
            )
    elif dist_type == DistributionType.NORMAL:
        if p.mean is None or p.std is None:
            raise DomainValidationError(
                "Normal distribution requires 'mean' and 'std'.",
                field_name=f"distributions[{idx}].params",
            )
        if p.std < 0.0:
            raise DomainValidationError(
                "Normal distribution requires std >= 0.",
                field_name=f"distributions[{idx}].params.std",
            )
        if p.min is not None and p.max is not None and p.min > p.max:
            raise DomainValidationError(
                "Truncated Normal distribution requires min <= max.",
                field_name=f"distributions[{idx}].params.min",
            )
    elif dist_type == DistributionType.LOGNORMAL:
        if p.mean is None or p.std is None:
            raise DomainValidationError(
                "Lognormal distribution requires 'mean' and 'std'.",
                field_name=f"distributions[{idx}].params",
            )
        if p.mean <= 0.0 or p.std < 0.0:
            raise DomainValidationError(
                "Lognormal distribution requires mean > 0 and std >= 0.",
                field_name=f"distributions[{idx}].params.mean",
            )
        if p.min is not None and p.min <= 0.0:
            raise DomainValidationError(
                "Lognormal distribution lower bound 'min' must be > 0.",
                field_name=f"distributions[{idx}].params.min",
            )
        if p.min is not None and p.max is not None and p.min > p.max:
            raise DomainValidationError(
                "Lognormal distribution requires min <= max.",
                field_name=f"distributions[{idx}].params.min",
            )

    if spec.variable_key in ("discount_rate", "revenue_growth_rate"):
        if p.min is not None and p.min <= -1.0:
            raise DomainValidationError(
                f"{spec.variable_key} distribution min must be > -1.0.",
                field_name=f"distributions[{idx}].params.min",
            )
    if spec.variable_key == "initial_outlay":
        if p.min is not None and p.min < 0.0:
            raise DomainValidationError(
                "initial_outlay distribution min must be >= 0.0.",
                field_name=f"distributions[{idx}].params.min",
            )
    if spec.variable_key == "implementation_delay_months":
        if p.min is not None and p.min < 0.0:
            raise DomainValidationError(
                "implementation_delay_months min must be >= 0.",
                field_name=f"distributions[{idx}].params.min",
            )
        if p.max is not None and p.max > 24.0:
            raise DomainValidationError(
                "implementation_delay_months max must be <= 24.",
                field_name=f"distributions[{idx}].params.max",
            )

    return dist_type


def _validate_and_factor_correlation_matrix(
    corr_raw: Sequence[Sequence[float]],
    k: int,
) -> np.ndarray:
    """Validate symmetry, unit diagonal, [-1, 1] bounds, and PSD; return Cholesky-like factor L."""
    if len(corr_raw) != k or any(len(row) != k for row in corr_raw):
        raise DomainValidationError(
            f"correlation_matrix must be square with dimensions {k}x{k}.",
            field_name="correlation_matrix",
        )

    corr = np.empty((k, k), dtype=np.float64)
    for i, row in enumerate(corr_raw):
        for j, val in enumerate(row):
            corr[i, j] = ensure_finite(val, f"correlation_matrix[{i}][{j}]")

    if np.any(corr < -1.0 - 1e-8) or np.any(corr > 1.0 + 1e-8):
        raise DomainValidationError(
            "correlation_matrix entries must lie in [-1.0, 1.0].",
            field_name="correlation_matrix",
        )
    if not np.allclose(corr, corr.T, atol=1e-8):
        raise DomainValidationError(
            "correlation_matrix must be symmetric.",
            field_name="correlation_matrix",
        )
    if not np.allclose(np.diag(corr), 1.0, atol=1e-8):
        raise DomainValidationError(
            "correlation_matrix must have unit diagonal (1.0).",
            field_name="correlation_matrix",
        )

    corr_sym = 0.5 * (corr + corr.T)
    eigvals, eigvecs = np.linalg.eigh(corr_sym)
    min_eig = float(np.min(eigvals))
    if min_eig < -1e-8:
        raise DomainValidationError(
            f"correlation_matrix is not positive semi-definite (min eigenvalue = {min_eig:.3e}).",
            field_name="correlation_matrix",
        )

    if min_eig > 1e-10:
        return np.linalg.cholesky(corr_sym)
    clipped = np.maximum(eigvals, 0.0)
    return eigvecs * np.sqrt(clipped)


def _inverse_cdf_sample(
    u: np.ndarray,
    dist_type: DistributionType,
    params: DistributionParams,
) -> np.ndarray:
    """Map uniform quantiles u in (0, 1) to target marginal distribution."""
    if dist_type == DistributionType.UNIFORM:
        assert params.min is not None and params.max is not None
        if params.min == params.max:
            return np.full_like(u, params.min)
        return params.min + u * (params.max - params.min)

    if dist_type == DistributionType.TRIANGULAR:
        assert params.min is not None and params.mode is not None and params.max is not None
        a, c, b = float(params.min), float(params.mode), float(params.max)
        if a == b:
            return np.full_like(u, a)
        fc = (c - a) / (b - a)
        left = a + np.sqrt(np.maximum(0.0, u * (b - a) * (c - a)))
        right = b - np.sqrt(np.maximum(0.0, (1.0 - u) * (b - a) * (b - c)))
        return np.where(u < fc, left, right)

    if dist_type == DistributionType.NORMAL:
        assert params.mean is not None and params.std is not None
        mu, sigma = float(params.mean), float(params.std)
        if sigma == 0.0:
            return np.full_like(u, mu)
        if params.min is None and params.max is None:
            return mu + sigma * stats.norm.ppf(u)
        lo = (float(params.min) - mu) / sigma if params.min is not None else -np.inf
        hi = (float(params.max) - mu) / sigma if params.max is not None else np.inf
        if lo == hi:
            return np.full_like(u, float(params.min) if params.min is not None else mu)
        return stats.truncnorm.ppf(u, a=lo, b=hi, loc=mu, scale=sigma)

    # LOGNORMAL parameterized by target arithmetic mean & std
    assert params.mean is not None and params.std is not None
    mu_target, sigma_target = float(params.mean), float(params.std)
    if sigma_target == 0.0:
        return np.full_like(u, mu_target)
    sigma_ln_sq = math.log(1.0 + (sigma_target * sigma_target) / (mu_target * mu_target))
    sigma_ln = math.sqrt(sigma_ln_sq)
    mu_ln = math.log(mu_target) - 0.5 * sigma_ln_sq

    if params.min is None and params.max is None:
        return np.exp(mu_ln + sigma_ln * stats.norm.ppf(u))

    lo_z = (math.log(float(params.min)) - mu_ln) / sigma_ln if params.min is not None else -np.inf
    hi_z = (math.log(float(params.max)) - mu_ln) / sigma_ln if params.max is not None else np.inf
    if lo_z == hi_z:
        return np.full_like(u, float(params.min) if params.min is not None else mu_target)
    z_trunc = stats.truncnorm.ppf(u, a=lo_z, b=hi_z, loc=0.0, scale=1.0)
    return np.exp(mu_ln + sigma_ln * z_trunc)


def _simulate_cash_flow_matrix(
    assumptions: ProjectAssumptions,
    mode: CashFlowMode,
    price_basis: PriceBasis,
    dep_method: DepreciationMethod,
    override_map: dict[int, YearOverride],
    sampled: dict[str, np.ndarray],
    iterations: int,
    warnings: list[str],
) -> tuple[np.ndarray, np.ndarray]:
    """Compute vectorized cash flows (M, T+1) and effective discount rates (M,)."""
    t_horizon = assumptions.horizon_years
    m = iterations

    def vec_param(key: str, default_val: float) -> np.ndarray:
        if key in sampled:
            return sampled[key]
        return np.full(m, float(default_val), dtype=np.float64)

    gs = vec_param("annual_gross_savings", assumptions.annual_gross_savings)
    opex = vec_param("annual_operating_cost", assumptions.annual_operating_cost)
    outlay = vec_param("initial_outlay", assumptions.initial_outlay)
    if np.any(outlay < 0.0):
        outlay = np.maximum(outlay, 0.0)
        warnings.append("Simulated initial_outlay draws below 0 were clamped to ₹0.00.")

    disc = vec_param("discount_rate", assumptions.discount_rate)
    if np.any(disc <= -0.9999):
        disc = np.maximum(disc, -0.9999)
        warnings.append(
            "Simulated discount_rate draws <= -99.99% were clamped for numerical safety."
        )

    resid = vec_param("residual_value", assumptions.residual_value)
    rev_growth = vec_param("revenue_growth_rate", assumptions.revenue_growth_rate)
    if np.any(rev_growth <= -0.9999):
        rev_growth = np.maximum(rev_growth, -0.9999)
        warnings.append("Simulated revenue_growth_rate draws <= -99.99% were clamped.")

    if "implementation_delay_months" in sampled:
        delay = np.clip(np.rint(sampled["implementation_delay_months"]), 0, 24).astype(np.int64)
    else:
        delay = np.full(m, int(assumptions.implementation_delay_months), dtype=np.int64)

    cf = np.zeros((m, t_horizon + 1), dtype=np.float64)

    if mode == CashFlowMode.MODE_A_DIRECT:
        eff_r = disc
        for period in range(t_horizon + 1):
            ov = override_map.get(period)
            if period == 0:
                gb = (
                    np.full(m, ov.gross_benefit, dtype=np.float64)
                    if ov and ov.gross_benefit is not None
                    else np.zeros(m)
                )
                oc = (
                    np.full(m, ov.operating_cost, dtype=np.float64)
                    if ov and ov.operating_cost is not None
                    else np.zeros(m)
                )
                if ov and ov.capex_outflow is not None:
                    capex = np.full(m, ov.capex_outflow, dtype=np.float64)
                else:
                    capex = outlay + float(assumptions.one_time_implementation_cost_y0)
                dwc = (
                    np.full(m, ov.delta_working_capital, dtype=np.float64)
                    if ov and ov.delta_working_capital is not None
                    else np.zeros(m)
                )
                tv = np.zeros(m)
            else:
                gb = (
                    np.full(m, ov.gross_benefit, dtype=np.float64)
                    if ov and ov.gross_benefit is not None
                    else gs
                )
                oc = (
                    np.full(m, ov.operating_cost, dtype=np.float64)
                    if ov and ov.operating_cost is not None
                    else opex
                )
                capex = (
                    np.full(m, ov.capex_outflow, dtype=np.float64)
                    if ov and ov.capex_outflow is not None
                    else np.zeros(m)
                )
                dwc = (
                    np.full(m, ov.delta_working_capital, dtype=np.float64)
                    if ov and ov.delta_working_capital is not None
                    else np.zeros(m)
                )
                tv = resid if period == t_horizon else np.zeros(m)
            one_off = (
                np.full(m, ov.one_off_adjustment, dtype=np.float64)
                if ov and ov.one_off_adjustment is not None
                else np.zeros(m)
            )
            net_cf = gb - oc - capex - dwc + tv + one_off
            if ov and ov.direct_net_cash_flow is not None:
                net_cf = np.full(m, ov.direct_net_cash_flow, dtype=np.float64)
            cf[:, period] = net_cf
        return cf, eff_r

    # Mode B Detailed FCF vectorized across iterations
    if price_basis == PriceBasis.REAL:
        eff_r = (1.0 + disc) / (1.0 + float(assumptions.inflation_rate)) - 1.0
        if np.any(eff_r <= -0.9999):
            eff_r = np.maximum(eff_r, -0.9999)
            warnings.append("Fisher real discount rate was clamped above -100%.")
    else:
        eff_r = disc

    dep_base = (
        np.full(m, float(assumptions.depreciable_base), dtype=np.float64)
        if assumptions.depreciable_base is not None
        else outlay.copy()
    )
    useful_life = (
        int(assumptions.useful_life_years)
        if assumptions.useful_life_years is not None
        else int(t_horizon)
    )
    book_value = dep_base.copy()
    repl_sl_annual = 0.0
    repl_book_value = np.zeros(m, dtype=np.float64)
    cumulative_nwc = np.zeros(m, dtype=np.float64)
    tax_rate = float(assumptions.tax_rate)

    for period in range(t_horizon + 1):
        ov = override_map.get(period)
        if period == 0:
            gb = (
                np.full(m, ov.gross_benefit, dtype=np.float64)
                if ov and ov.gross_benefit is not None
                else np.zeros(m)
            )
            oc = (
                np.full(m, ov.operating_cost, dtype=np.float64)
                if ov and ov.operating_cost is not None
                else np.zeros(m)
            )
            ebit = gb - oc
            tax = (
                ebit * tax_rate
                if assumptions.allow_negative_tax_shield
                else np.maximum(0.0, ebit * tax_rate)
            )
            nopat = ebit - tax
            if ov and ov.capex_outflow is not None:
                capex = np.full(m, ov.capex_outflow, dtype=np.float64)
            else:
                capex = outlay + float(assumptions.one_time_implementation_cost_y0)
            if ov and ov.delta_working_capital is not None:
                dwc = np.full(m, ov.delta_working_capital, dtype=np.float64)
            else:
                dwc = np.full(m, float(assumptions.initial_working_capital), dtype=np.float64)
            cumulative_nwc += dwc
            one_off = (
                np.full(m, ov.one_off_adjustment, dtype=np.float64)
                if ov and ov.one_off_adjustment is not None
                else np.zeros(m)
            )
            net_cf = nopat - capex - dwc + one_off
        else:
            if price_basis == PriceBasis.REAL:
                benefit_esc = np.ones(m, dtype=np.float64)
                cost_esc = np.ones(m, dtype=np.float64)
            else:
                benefit_esc = (1.0 + rev_growth) ** (period - 1)
                cost_esc = np.full(
                    m,
                    (1.0 + float(assumptions.cost_inflation_rate)) ** (period - 1),
                    dtype=np.float64,
                )
            active_fraction = np.clip(12.0 * period - delay, 0.0, 12.0) / 12.0
            default_gb = (
                (
                    gs * float(assumptions.savings_realization_pct)
                    + float(assumptions.additional_annual_revenue)
                )
                * benefit_esc
                * active_fraction
            )
            default_oc = opex * cost_esc

            gb = (
                np.full(m, ov.gross_benefit, dtype=np.float64)
                if ov and ov.gross_benefit is not None
                else default_gb
            )
            oc = (
                np.full(m, ov.operating_cost, dtype=np.float64)
                if ov and ov.operating_cost is not None
                else default_oc
            )
            default_repl = (
                float(assumptions.replacement_capex_amount)
                if assumptions.replacement_capex_year == period
                else 0.0
            )
            capex = (
                np.full(m, ov.capex_outflow, dtype=np.float64)
                if ov and ov.capex_outflow is not None
                else np.full(m, default_repl)
            )

            if (
                assumptions.replacement_capex_year == period
                and assumptions.replacement_capex_amount > 0.0
            ):
                repl_amt = float(assumptions.replacement_capex_amount)
                repl_book_value += repl_amt
                if dep_method == DepreciationMethod.STRAIGHT_LINE:
                    remaining_periods = max(1, t_horizon - period + 1)
                    repl_sl_annual = repl_amt / remaining_periods

            if dep_method == DepreciationMethod.STRAIGHT_LINE:
                base_dep = (
                    np.minimum(dep_base / useful_life, book_value)
                    if period <= useful_life
                    else np.zeros(m)
                )
                book_value -= base_dep
                repl_dep = np.minimum(repl_sl_annual, repl_book_value)
                repl_book_value -= repl_dep
                dep = base_dep + repl_dep
            else:
                base_dep = (
                    book_value * float(assumptions.wdv_rate)
                    if period <= useful_life
                    else np.zeros(m)
                )
                book_value -= base_dep
                repl_dep = repl_book_value * float(assumptions.wdv_rate)
                repl_book_value -= repl_dep
                dep = base_dep + repl_dep

            ebit = gb - oc - dep
            tax = (
                ebit * tax_rate
                if assumptions.allow_negative_tax_shield
                else np.maximum(0.0, ebit * tax_rate)
            )
            nopat = ebit - tax

            if ov and ov.delta_working_capital is not None:
                dwc = np.full(m, ov.delta_working_capital, dtype=np.float64)
                cumulative_nwc += dwc
            elif period == t_horizon and assumptions.recover_working_capital_at_end:
                dwc = -cumulative_nwc
                cumulative_nwc = np.zeros(m, dtype=np.float64)
            else:
                target_nwc = (
                    float(assumptions.initial_working_capital)
                    + float(assumptions.working_capital_pct_of_savings) * gb
                )
                dwc = target_nwc - cumulative_nwc
                cumulative_nwc = target_nwc

            if period == t_horizon:
                ending_bv = book_value + repl_book_value
                gain_or_loss = resid - ending_bv
                salvage_tax = gain_or_loss * tax_rate
                tv = resid - salvage_tax
            else:
                tv = np.zeros(m, dtype=np.float64)

            one_off = (
                np.full(m, ov.one_off_adjustment, dtype=np.float64)
                if ov and ov.one_off_adjustment is not None
                else np.zeros(m)
            )
            net_cf = (nopat + dep) - capex - dwc + tv + one_off

        if ov and ov.direct_net_cash_flow is not None:
            net_cf = np.full(m, ov.direct_net_cash_flow, dtype=np.float64)
        cf[:, period] = net_cf

    return cf, eff_r


def _compute_prob_irr_above_hurdle(
    cf_matrix: np.ndarray,
    eff_r: np.ndarray,
    npvs: np.ndarray,
) -> float:
    """Compute P(IRR > hurdle): fast for conventional streams, exact otherwise."""
    m = cf_matrix.shape[0]
    above = np.zeros(m, dtype=bool)

    # Fast exact theorem: when CF[0] < 0 and all CF[1:] >= 0 with sum(CF[1:]) > 0,
    # NPV(r) is strictly decreasing on (-1, +inf), so IRR > r iff NPV(r) > 0.
    conventional_mask = (
        (cf_matrix[:, 0] < -1e-12)
        & np.all(cf_matrix[:, 1:] >= -1e-12, axis=1)
        & (np.sum(cf_matrix[:, 1:], axis=1) > 1e-12)
    )
    above[conventional_mask] = npvs[conventional_mask] > 0.0

    non_conv_indices = np.flatnonzero(~conventional_mask)
    for idx in non_conv_indices:
        irr_res = analyze_irr(cf_matrix[idx].tolist())
        above[idx] = irr_res.irr is not None and irr_res.irr > float(eff_r[idx])

    return float(np.mean(above))


def run_monte_carlo(
    assumptions: ProjectAssumptions,
    request: MonteCarloRequest,
    *,
    project_id: str = "stateless",
) -> MonteCarloResult:
    """Run seeded Monte Carlo risk simulation over ProjectAssumptions."""
    mode, _, price_basis, dep_method, override_map = validate_project_assumptions(assumptions)

    if isinstance(request.iterations, bool) or not isinstance(request.iterations, int):
        raise DomainValidationError("iterations must be an integer.", field_name="iterations")
    if not (100 <= request.iterations <= 50000):
        raise DomainValidationError(
            "iterations must be between 100 and 50000.",
            field_name="iterations",
        )
    if isinstance(request.seed, bool) or not isinstance(request.seed, int) or request.seed < 0:
        raise DomainValidationError("seed must be a non-negative integer.", field_name="seed")
    if (
        isinstance(request.bins, bool)
        or not isinstance(request.bins, int)
        or not (5 <= request.bins <= 200)
    ):
        raise DomainValidationError("bins must be an integer between 5 and 200.", field_name="bins")
    if not request.distributions:
        raise DomainValidationError(
            "At least one distribution specification is required.",
            field_name="distributions",
        )

    seen_vars: set[str] = set()
    dist_types: list[DistributionType] = []
    for idx, spec in enumerate(request.distributions):
        if spec.variable_key in seen_vars:
            raise DomainValidationError(
                f"Duplicate distribution for variable '{spec.variable_key}'.",
                field_name=f"distributions[{idx}].variable_key",
            )
        seen_vars.add(spec.variable_key)
        dist_types.append(_validate_distribution_spec(spec, idx))

    k = len(request.distributions)
    rng = np.random.Generator(np.random.PCG64(request.seed))

    if request.correlation_matrix is not None:
        chol = _validate_and_factor_correlation_matrix(request.correlation_matrix, k)
        z_indep = rng.standard_normal(size=(request.iterations, k))
        z_corr = z_indep @ chol.T
        u_matrix = np.clip(stats.norm.cdf(z_corr), 1e-12, 1.0 - 1e-12)
        corr_mode = CorrelationMode.CORRELATED
    else:
        u_matrix = rng.uniform(1e-12, 1.0 - 1e-12, size=(request.iterations, k))
        corr_mode = CorrelationMode.INDEPENDENT

    sampled: dict[str, np.ndarray] = {}
    for col, (spec, dist_type) in enumerate(zip(request.distributions, dist_types, strict=True)):
        sampled[spec.variable_key] = _inverse_cdf_sample(
            u_matrix[:, col],
            dist_type,
            spec.params,
        )

    warnings: list[str] = []
    if mode == CashFlowMode.MODE_A_DIRECT:
        ignored_mode_b = [
            v for v in ("revenue_growth_rate", "implementation_delay_months") if v in sampled
        ]
        if ignored_mode_b:
            warnings.append(
                f"Mode A Direct ignores Mode B stochastic variable(s): {', '.join(ignored_mode_b)}."
            )

    cf_matrix, eff_r = _simulate_cash_flow_matrix(
        assumptions=assumptions,
        mode=mode,
        price_basis=price_basis,
        dep_method=dep_method,
        override_map=override_map,
        sampled=sampled,
        iterations=request.iterations,
        warnings=warnings,
    )

    periods = np.arange(assumptions.horizon_years + 1, dtype=np.float64)[None, :]
    discounts = 1.0 / ((1.0 + eff_r[:, None]) ** periods)
    npvs = np.sum(cf_matrix * discounts, axis=1)

    mean_npv = float(np.mean(npvs))
    median_npv = float(np.median(npvs))
    std_npv = float(np.std(npvs, ddof=1)) if request.iterations > 1 else 0.0
    min_npv = float(np.min(npvs))
    max_npv = float(np.max(npvs))

    p5, p10, p25, p50, p75, p90, p95 = (
        float(x) for x in np.percentile(npvs, [5, 10, 25, 50, 75, 90, 95])
    )
    var_5_pct = p5
    tail_count = max(1, int(math.floor(0.05 * request.iterations)))
    sorted_npvs = np.sort(npvs)
    cvar_5_pct = float(np.mean(sorted_npvs[:tail_count]))

    prob_npv_positive = float(np.mean(npvs > 0.0))
    prob_irr_above_hurdle = _compute_prob_irr_above_hurdle(cf_matrix, eff_r, npvs)

    histogram: list[HistogramBin] = []
    if max_npv - min_npv <= 1e-12:
        histogram.append(
            HistogramBin(
                bin_start=min_npv,
                bin_end=max_npv,
                count=request.iterations,
                density=0.0,
            )
        )
    else:
        counts, bin_edges = np.histogram(npvs, bins=request.bins)
        for i in range(len(counts)):
            start = float(bin_edges[i])
            end = float(bin_edges[i + 1])
            width = end - start
            density = float(counts[i] / (request.iterations * width)) if width > 1e-12 else 0.0
            histogram.append(
                HistogramBin(
                    bin_start=start,
                    bin_end=end,
                    count=int(counts[i]),
                    density=density,
                )
            )

    num_cdf = min(101, request.iterations)
    cdf_probs = np.linspace(0.0, 1.0, num_cdf)
    cdf_vals = np.quantile(sorted_npvs, cdf_probs)
    cdf_curve = [
        CdfPoint(value=float(v), cumulative_prob=float(p))
        for v, p in zip(cdf_vals, cdf_probs, strict=True)
    ]

    base_hurdle = (
        (1.0 + float(assumptions.discount_rate)) / (1.0 + float(assumptions.inflation_rate)) - 1.0
        if mode == CashFlowMode.MODE_B_DETAILED_FCF and price_basis == PriceBasis.REAL
        else float(assumptions.discount_rate)
    )

    return MonteCarloResult(
        project_id=project_id,
        iterations=request.iterations,
        seed=request.seed,
        hurdle_rate=float(base_hurdle),
        correlation_mode=corr_mode,
        disclaimer=MC_DISCLAIMER,
        mean_npv=mean_npv,
        median_npv=median_npv,
        std_npv=std_npv,
        min_npv=min_npv,
        max_npv=max_npv,
        prob_npv_positive=prob_npv_positive,
        prob_irr_above_hurdle=prob_irr_above_hurdle,
        var_5_pct=var_5_pct,
        cvar_5_pct=cvar_5_pct,
        percentiles=PercentileSummary(
            p5=p5,
            p10=p10,
            p25=p25,
            p50=p50,
            p75=p75,
            p90=p90,
            p95=p95,
        ),
        histogram=histogram,
        cdf_curve=cdf_curve,
        warnings=warnings,
    )
