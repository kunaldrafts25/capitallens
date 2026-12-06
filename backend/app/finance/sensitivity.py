"""Sensitivity and Break-Even analysis: 1-way Tornado, 2-way Matrix, and Root-Solved Break-Even."""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass, replace

from scipy import optimize

from app.finance.irr import analyze_irr
from app.finance.types import (
    CashFlowMode,
    DomainValidationError,
    IrrStatus,
    ProjectAssumptions,
    SensitivityVariableKey,
    ensure_finite,
    format_inr,
    sanitize_finite_or_none,
)
from app.finance.valuation import evaluate_project

VARIABLE_LABELS: dict[str, str] = {
    "annual_gross_savings": "Annual Gross Savings",
    "annual_operating_cost": "Annual Operating Cost",
    "initial_outlay": "Initial Capital Outlay",
    "discount_rate": "Discount / Hurdle Rate",
    "residual_value": "Residual / Salvage Value",
    "horizon_years": "Project Horizon (Years)",
    "savings_realization_pct": "Savings Realization %",
    "revenue_growth_rate": "Revenue / Savings Growth Rate",
    "implementation_delay_months": "Implementation Delay (Months)",
}

SUPPORTED_SENSITIVITY_VARIABLES = tuple(VARIABLE_LABELS.keys())

BREAKEVEN_DRIVERS: tuple[SensitivityVariableKey, ...] = (
    "annual_gross_savings",
    "initial_outlay",
    "annual_operating_cost",
    "discount_rate",
    "savings_realization_pct",
)


@dataclass(frozen=True, slots=True)
class TornadoItem:
    """Single 1-way sensitivity driver row ranked for Tornado chart."""

    variable_key: SensitivityVariableKey
    variable_label: str
    base_input: float
    low_input: float
    high_input: float
    low_npv: float
    high_npv: float
    base_npv: float
    swing_abs: float


@dataclass(frozen=True, slots=True)
class TwoWaySensitivityResult:
    """2-way sensitivity matrix across x_variable and y_variable."""

    x_variable: SensitivityVariableKey
    y_variable: SensitivityVariableKey
    x_values: list[float]
    y_values: list[float]
    npv_matrix: list[list[float]]
    irr_matrix: list[list[float | None]]


@dataclass(frozen=True, slots=True)
class BreakEvenItem:
    """Exact root-solved Break-Even (NPV = 0) output for a single financial driver."""

    variable_key: SensitivityVariableKey
    variable_label: str
    base_value: float
    break_even_value: float | None
    margin_of_safety_pct: float | None
    achieved: bool
    interpretation: str


def _validate_variable_key(variable_key: str) -> str:
    if variable_key not in VARIABLE_LABELS:
        raise DomainValidationError(
            f"Unsupported sensitivity variable: {variable_key}. "
            f"Supported: {', '.join(SUPPORTED_SENSITIVITY_VARIABLES)}.",
            field_name="variable_key",
        )
    return variable_key


def _with_variable(
    assumptions: ProjectAssumptions,
    variable_key: str,
    value: float,
) -> ProjectAssumptions:
    """Return updated ProjectAssumptions with variable_key set safely."""
    _validate_variable_key(variable_key)
    val = ensure_finite(value, variable_key)

    if variable_key == "horizon_years":
        horizon = int(round(val))
        if horizon < 1:
            raise DomainValidationError("horizon_years must be >= 1.", field_name="horizon_years")
        overrides = tuple(ov for ov in assumptions.annual_overrides if ov.period <= horizon)
        repl_yr = (
            assumptions.replacement_capex_year
            if assumptions.replacement_capex_year is not None
            and assumptions.replacement_capex_year <= horizon
            else None
        )
        repl_amt = assumptions.replacement_capex_amount if repl_yr is not None else 0.0
        return replace(
            assumptions,
            horizon_years=horizon,
            annual_overrides=overrides,
            replacement_capex_year=repl_yr,
            replacement_capex_amount=repl_amt,
        )

    if variable_key == "implementation_delay_months":
        months = int(round(val))
        if not (0 <= months <= 24):
            raise DomainValidationError(
                "implementation_delay_months must be between 0 and 24.",
                field_name="implementation_delay_months",
            )
        return replace(assumptions, implementation_delay_months=months)

    return replace(assumptions, **{variable_key: val})


def _get_base_value(assumptions: ProjectAssumptions, variable_key: str) -> float:
    _validate_variable_key(variable_key)
    return float(getattr(assumptions, variable_key))


def _default_tornado_variables(assumptions: ProjectAssumptions) -> list[str]:
    mode = CashFlowMode(assumptions.mode)
    if mode == CashFlowMode.MODE_A_DIRECT:
        drivers = [
            "annual_gross_savings",
            "annual_operating_cost",
            "initial_outlay",
            "discount_rate",
            "horizon_years",
        ]
        if abs(assumptions.residual_value) > 1e-12:
            drivers.append("residual_value")
        return drivers

    drivers = [
        "annual_gross_savings",
        "savings_realization_pct",
        "annual_operating_cost",
        "initial_outlay",
        "discount_rate",
        "revenue_growth_rate",
        "implementation_delay_months",
        "horizon_years",
    ]
    if abs(assumptions.residual_value) > 1e-12:
        drivers.append("residual_value")
    return drivers


def _compute_bounds(
    assumptions: ProjectAssumptions,
    variable_key: str,
    variation_pct: float,
) -> tuple[float, float, float]:
    """Compute (base_input, low_input, high_input) respecting domain constraints."""
    base = _get_base_value(assumptions, variable_key)

    if variable_key == "horizon_years":
        h = int(round(base))
        lo_h = max(1, int(round(h * (1.0 - variation_pct))))
        hi_h = max(lo_h + 1, int(round(h * (1.0 + variation_pct))))
        return float(h), float(lo_h), float(hi_h)

    if variable_key == "implementation_delay_months":
        m = int(round(base))
        if m == 0:
            return 0.0, 0.0, float(min(24, max(3, int(round(12 * variation_pct)))))
        lo_m = max(0, int(round(m * (1.0 - variation_pct))))
        hi_m = min(24, int(round(m * (1.0 + variation_pct))))
        if lo_m == hi_m:
            lo_m = max(0, m - 1)
            hi_m = min(24, m + 1)
        return float(m), float(lo_m), float(hi_m)

    if variable_key == "revenue_growth_rate" and abs(base) <= 1e-12:
        return 0.0, -0.02, 0.02

    if variable_key == "discount_rate":
        if abs(base) <= 1e-12:
            return 0.0, 0.0, 0.05
        lo = max(-0.95, base * (1.0 - variation_pct))
        hi = base * (1.0 + variation_pct)
        return base, min(lo, hi), max(lo, hi)

    lo = base * (1.0 - variation_pct)
    hi = base * (1.0 + variation_pct)
    if variable_key in (
        "initial_outlay",
        "annual_operating_cost",
        "annual_gross_savings",
        "savings_realization_pct",
    ):
        lo = max(0.0, lo)
    return base, min(lo, hi), max(lo, hi)


def tornado_sensitivity(
    assumptions: ProjectAssumptions,
    *,
    variation_pct: float = 0.20,
    variables: Sequence[SensitivityVariableKey] | None = None,
) -> list[TornadoItem]:
    """Run 1-way Tornado sensitivity analysis ranked descending by absolute NPV swing."""
    pct = ensure_finite(variation_pct, "variation_pct")
    if not (0.0 < pct < 1.0):
        raise DomainValidationError(
            "variation_pct must be strictly between 0.0 and 1.0 (e.g., 0.20 for ±20%).",
            field_name="variation_pct",
        )

    base_npv = evaluate_project(assumptions).npv
    target_vars = (
        [_validate_variable_key(v) for v in variables]
        if variables is not None
        else _default_tornado_variables(assumptions)
    )

    items: list[TornadoItem] = []
    for var_key in target_vars:
        base_in, low_in, high_in = _compute_bounds(assumptions, var_key, pct)
        low_npv = evaluate_project(_with_variable(assumptions, var_key, low_in)).npv
        high_npv = evaluate_project(_with_variable(assumptions, var_key, high_in)).npv
        swing = abs(high_npv - low_npv)
        items.append(
            TornadoItem(
                variable_key=var_key,
                variable_label=VARIABLE_LABELS[var_key],
                base_input=float(base_in),
                low_input=float(low_in),
                high_input=float(high_in),
                low_npv=float(low_npv),
                high_npv=float(high_npv),
                base_npv=float(base_npv),
                swing_abs=float(swing),
            )
        )

    items.sort(key=lambda item: item.swing_abs, reverse=True)
    return items


def two_way_sensitivity(
    assumptions: ProjectAssumptions,
    x_variable: SensitivityVariableKey,
    y_variable: SensitivityVariableKey,
    x_values: Sequence[float],
    y_values: Sequence[float],
) -> TwoWaySensitivityResult:
    """Compute 2-way sensitivity NPV and IRR matrices of shape [len(y_values)][len(x_values)]."""
    x_key = _validate_variable_key(x_variable)
    y_key = _validate_variable_key(y_variable)
    if x_key == y_key:
        raise DomainValidationError(
            "x_variable and y_variable must be distinct drivers.",
            field_name="y_variable",
        )
    if not x_values or not y_values:
        raise DomainValidationError(
            "x_values and y_values must both be non-empty.",
            field_name="x_values",
        )

    xs = [ensure_finite(v, f"x_values[{i}]") for i, v in enumerate(x_values)]
    ys = [ensure_finite(v, f"y_values[{i}]") for i, v in enumerate(y_values)]

    npv_matrix: list[list[float]] = []
    irr_matrix: list[list[float | None]] = []

    for y_val in ys:
        y_assump = _with_variable(assumptions, y_key, y_val)
        npv_row: list[float] = []
        irr_row: list[float | None] = []
        for x_val in xs:
            cell_assump = _with_variable(y_assump, x_key, x_val)
            res = evaluate_project(cell_assump)
            npv_row.append(float(res.npv))
            irr_row.append(sanitize_finite_or_none(res.irr))
        npv_matrix.append(npv_row)
        irr_matrix.append(irr_row)

    return TwoWaySensitivityResult(
        x_variable=x_key,
        y_variable=y_key,
        x_values=xs,
        y_values=ys,
        npv_matrix=npv_matrix,
        irr_matrix=irr_matrix,
    )


def _solve_monotone_breakeven(
    fn,
    *,
    lo: float,
    hi_candidates: Sequence[float],
) -> float | None:
    """Bracket and solve f(x) == 0 on [lo, hi] via brentq."""
    f_lo = fn(lo)
    if abs(f_lo) <= 1e-9:
        return float(lo)

    prev_x = lo
    prev_f = f_lo
    for hi in hi_candidates:
        if hi <= prev_x:
            continue
        f_hi = fn(hi)
        if abs(f_hi) <= 1e-9:
            return float(hi)
        if prev_f * f_hi < 0.0:
            root = float(optimize.brentq(fn, prev_x, hi, xtol=1e-12, rtol=1e-12, maxiter=200))
            return root
        prev_x = hi
        prev_f = f_hi
    return None


def _solve_discount_rate_breakeven(
    assumptions: ProjectAssumptions,
) -> tuple[float | None, str]:
    """Solve nominal discount_rate where NPV(assumptions) == 0."""
    base_val = evaluate_project(assumptions)
    cfs = [row.net_cash_flow for row in base_val.cash_flows]

    # When cash flows depend on discount_rate only via discounting (Mode A or Mode B nominal/real),
    # analyze_irr finds exact roots for the actual scheduled cash flows.
    irr_res = analyze_irr(cfs)
    if irr_res.irr_status == IrrStatus.MULTIPLE_ROOTS:
        return None, (
            "Multiple break-even discount rates exist due to non-conventional cash flows; "
            "unique break-even hurdle rate is undefined."
        )
    if irr_res.irr_status in (IrrStatus.ALL_ZERO, IrrStatus.NO_REAL_ROOT):
        return None, "No real break-even discount rate exists for this cash flow stream."

    eff_root = irr_res.irr
    assert eff_root is not None

    # Convert Fisher real rate back to nominal discount_rate when price_basis == "real"
    if (
        CashFlowMode(assumptions.mode) == CashFlowMode.MODE_B_DETAILED_FCF
        and str(assumptions.price_basis) == "real"
    ):
        nominal_root = (1.0 + eff_root) * (1.0 + float(assumptions.inflation_rate)) - 1.0
    else:
        nominal_root = eff_root

    # Verify via full evaluate_project
    if nominal_root <= -1.0:
        return None, "Solved break-even discount rate is <= -100%, outside valid domain."
    check_npv = evaluate_project(replace(assumptions, discount_rate=nominal_root)).npv
    scale = max(1.0, abs(assumptions.initial_outlay))
    if abs(check_npv) > 1e-4 * scale:
        # Fallback direct brentq if Mode B somehow couples discount_rate into cash flows
        def npv_at_r(r: float) -> float:
            return evaluate_project(replace(assumptions, discount_rate=r)).npv

        try:
            nominal_root = float(
                optimize.brentq(
                    npv_at_r,
                    max(-0.99, nominal_root - 0.1),
                    nominal_root + 0.1,
                    xtol=1e-12,
                    rtol=1e-12,
                )
            )
        except ValueError:
            return None, "Break-even discount rate could not be isolated cleanly."

    return float(nominal_root), (
        f"NPV reaches zero at a hurdle rate of {nominal_root:.4%} "
        f"(vs baseline {assumptions.discount_rate:.2%})."
    )


def calculate_breakeven(
    assumptions: ProjectAssumptions,
    drivers: Sequence[SensitivityVariableKey] | None = None,
) -> list[BreakEvenItem]:
    """Solve exact NPV = 0 break-even values for the 5 key capital budgeting drivers."""
    target_drivers = (
        [_validate_variable_key(d) for d in drivers]
        if drivers is not None
        else list(BREAKEVEN_DRIVERS)
    )
    mode = CashFlowMode(assumptions.mode)
    items: list[BreakEvenItem] = []

    for key in target_drivers:
        label = VARIABLE_LABELS[key]
        base = _get_base_value(assumptions, key)

        if key == "annual_gross_savings":
            hi_grid = [
                max(1e6, abs(base) * m, abs(assumptions.initial_outlay) * m)
                for m in (2.0, 10.0, 100.0, 1000.0, 1e5)
            ]
            be = _solve_monotone_breakeven(
                lambda x: evaluate_project(replace(assumptions, annual_gross_savings=x)).npv,
                lo=0.0,
                hi_candidates=hi_grid,
            )
            if be is None:
                items.append(
                    BreakEvenItem(
                        variable_key=key,
                        variable_label=label,
                        base_value=base,
                        break_even_value=None,
                        margin_of_safety_pct=None,
                        achieved=False,
                        interpretation=(
                            "No non-negative break-even annual gross savings brings NPV to zero."
                        ),
                    )
                )
            else:
                mos = sanitize_finite_or_none((base - be) / base) if base > 1e-12 else None
                mos_txt = f" ({mos:.2%} margin of safety)" if mos is not None else ""
                items.append(
                    BreakEvenItem(
                        variable_key=key,
                        variable_label=label,
                        base_value=base,
                        break_even_value=be,
                        margin_of_safety_pct=mos,
                        achieved=True,
                        interpretation=(
                            f"Project breaks even at {format_inr(be)} annual gross "
                            f"savings{mos_txt}."
                        ),
                    )
                )

        elif key == "initial_outlay":
            hi_grid = [
                max(
                    1e6,
                    abs(base) * m,
                    abs(assumptions.annual_gross_savings) * assumptions.horizon_years * m,
                )
                for m in (2.0, 10.0, 100.0, 1000.0, 1e5)
            ]
            be = _solve_monotone_breakeven(
                lambda x: evaluate_project(replace(assumptions, initial_outlay=x)).npv,
                lo=0.0,
                hi_candidates=hi_grid,
            )
            if be is None:
                items.append(
                    BreakEvenItem(
                        variable_key=key,
                        variable_label=label,
                        base_value=base,
                        break_even_value=None,
                        margin_of_safety_pct=None,
                        achieved=False,
                        interpretation=(
                            "Project remains unviable even at ₹0.00 initial outlay "
                            "(or no positive break-even outlay exists)."
                        ),
                    )
                )
            else:
                mos = sanitize_finite_or_none((be - base) / base) if base > 1e-12 else None
                mos_txt = f" ({mos:.2%} CapEx tolerance buffer)" if mos is not None else ""
                items.append(
                    BreakEvenItem(
                        variable_key=key,
                        variable_label=label,
                        base_value=base,
                        break_even_value=be,
                        margin_of_safety_pct=mos,
                        achieved=True,
                        interpretation=(
                            "Maximum tolerable initial outlay for NPV = 0 is "
                            f"{format_inr(be)}{mos_txt}."
                        ),
                    )
                )

        elif key == "annual_operating_cost":
            hi_grid = [
                max(1e6, abs(base) * m, abs(assumptions.annual_gross_savings) * m)
                for m in (2.0, 10.0, 100.0, 1000.0, 1e5)
            ]
            be = _solve_monotone_breakeven(
                lambda x: evaluate_project(replace(assumptions, annual_operating_cost=x)).npv,
                lo=0.0,
                hi_candidates=hi_grid,
            )
            if be is None:
                items.append(
                    BreakEvenItem(
                        variable_key=key,
                        variable_label=label,
                        base_value=base,
                        break_even_value=None,
                        margin_of_safety_pct=None,
                        achieved=False,
                        interpretation=("No non-negative annual operating cost achieves NPV = 0."),
                    )
                )
            else:
                mos = sanitize_finite_or_none((be - base) / base) if base > 1e-12 else None
                mos_txt = f" ({mos:.2%} opex headroom)" if mos is not None else ""
                items.append(
                    BreakEvenItem(
                        variable_key=key,
                        variable_label=label,
                        base_value=base,
                        break_even_value=be,
                        margin_of_safety_pct=mos,
                        achieved=True,
                        interpretation=(
                            f"Annual operating cost can rise up to {format_inr(be)} before NPV "
                            f"turns negative{mos_txt}."
                        ),
                    )
                )

        elif key == "discount_rate":
            be, note = _solve_discount_rate_breakeven(assumptions)
            if be is None:
                items.append(
                    BreakEvenItem(
                        variable_key=key,
                        variable_label=label,
                        base_value=base,
                        break_even_value=None,
                        margin_of_safety_pct=None,
                        achieved=False,
                        interpretation=note,
                    )
                )
            else:
                mos = (
                    sanitize_finite_or_none((be - base) / abs(base)) if abs(base) > 1e-12 else None
                )
                items.append(
                    BreakEvenItem(
                        variable_key=key,
                        variable_label=label,
                        base_value=base,
                        break_even_value=be,
                        margin_of_safety_pct=mos,
                        achieved=True,
                        interpretation=note,
                    )
                )

        elif key == "savings_realization_pct":
            if mode == CashFlowMode.MODE_A_DIRECT:
                # Mode A ignores savings_realization_pct; report equivalent gross savings ratio.
                be_gs = _solve_monotone_breakeven(
                    lambda x: evaluate_project(replace(assumptions, annual_gross_savings=x)).npv,
                    lo=0.0,
                    hi_candidates=[
                        max(
                            1e6,
                            abs(assumptions.annual_gross_savings) * m,
                            abs(assumptions.initial_outlay) * m,
                        )
                        for m in (2.0, 10.0, 100.0, 1000.0, 1e5)
                    ],
                )
                equiv_msg = (
                    f" Equivalent Mode A gross savings threshold is "
                    f"{be_gs / assumptions.annual_gross_savings:.2%} of baseline gross savings."
                    if be_gs is not None and assumptions.annual_gross_savings > 1e-12
                    else ""
                )
                items.append(
                    BreakEvenItem(
                        variable_key=key,
                        variable_label=label,
                        base_value=base,
                        break_even_value=None,
                        margin_of_safety_pct=None,
                        achieved=False,
                        interpretation=(
                            "savings_realization_pct applies only in Mode B (Detailed FCF); "
                            f"Mode A Direct assumes 100% baseline savings.{equiv_msg}"
                        ),
                    )
                )
            else:
                be = _solve_monotone_breakeven(
                    lambda x: evaluate_project(replace(assumptions, savings_realization_pct=x)).npv,
                    lo=0.0,
                    hi_candidates=[1.0, 2.0, 5.0, 20.0, 100.0, 1000.0],
                )
                if be is None:
                    items.append(
                        BreakEvenItem(
                            variable_key=key,
                            variable_label=label,
                            base_value=base,
                            break_even_value=None,
                            margin_of_safety_pct=None,
                            achieved=False,
                            interpretation=(
                                "No non-negative savings realization % achieves NPV = 0."
                            ),
                        )
                    )
                else:
                    mos = sanitize_finite_or_none((base - be) / base) if base > 1e-12 else None
                    mos_txt = f" ({mos:.2%} margin of safety)" if mos is not None else ""
                    items.append(
                        BreakEvenItem(
                            variable_key=key,
                            variable_label=label,
                            base_value=base,
                            break_even_value=be,
                            margin_of_safety_pct=mos,
                            achieved=True,
                            interpretation=(
                                f"At least {be:.2%} of baseline gross savings must be realized "
                                f"for NPV = 0{mos_txt}."
                            ),
                        )
                    )

        else:
            # Generic fallback for other SensitivityVariableKey drivers when requested
            if math.isfinite(base):
                items.append(
                    BreakEvenItem(
                        variable_key=key,
                        variable_label=label,
                        base_value=base,
                        break_even_value=None,
                        margin_of_safety_pct=None,
                        achieved=False,
                        interpretation=f"Break-even root solver is not configured for {key}.",
                    )
                )

    return items
