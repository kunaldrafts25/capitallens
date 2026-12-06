"""Cost of Capital engine: CAPM Cost of Equity, After-Tax Debt, Capital Weights, WACC."""

from __future__ import annotations

from dataclasses import dataclass, field

from app.finance.types import (
    DomainValidationError,
    ensure_finite,
    ensure_non_negative,
)


@dataclass(frozen=True, slots=True)
class WaccInput:
    """Inputs for CAPM + WACC calculation matching WaccInput DTO."""

    risk_free_rate: float = 0.07
    beta: float = 1.10
    equity_risk_premium: float = 0.065
    size_or_specific_premium: float = 0.0
    pre_tax_cost_of_debt: float = 0.09
    tax_rate: float = 0.25
    equity_weight: float | None = 0.70
    debt_weight: float | None = 0.30
    market_value_equity: float | None = None
    market_value_debt: float | None = None
    project_risk_adjustment: float = 0.0


@dataclass(frozen=True, slots=True)
class WaccResult:
    """Complete CAPM + WACC calculation output matching WaccResult DTO."""

    risk_free_rate: float
    beta: float
    equity_risk_premium: float
    size_or_specific_premium: float
    pre_tax_cost_of_debt: float
    tax_rate: float
    equity_weight: float
    debt_weight: float
    market_value_equity: float | None
    market_value_debt: float | None
    project_risk_adjustment: float
    cost_of_equity: float
    after_tax_cost_of_debt: float
    wacc: float
    recommended_hurdle_rate: float
    warnings: list[str] = field(default_factory=list)


def calculate_wacc(wacc_input: WaccInput) -> WaccResult:
    """Compute CAPM Cost of Equity, After-Tax Cost of Debt, WACC, and recommended hurdle rate."""
    rf = ensure_finite(wacc_input.risk_free_rate, "risk_free_rate")
    beta = ensure_finite(wacc_input.beta, "beta")
    erp = ensure_finite(wacc_input.equity_risk_premium, "equity_risk_premium")
    size_prem = ensure_finite(wacc_input.size_or_specific_premium, "size_or_specific_premium")
    kd_pre = ensure_finite(wacc_input.pre_tax_cost_of_debt, "pre_tax_cost_of_debt")
    tax_rate = ensure_finite(wacc_input.tax_rate, "tax_rate")
    risk_adj = ensure_finite(wacc_input.project_risk_adjustment, "project_risk_adjustment")

    if not (0.0 <= tax_rate <= 1.0):
        raise DomainValidationError(
            "tax_rate must be between 0.0 and 1.0.",
            field_name="tax_rate",
        )
    if rf <= -1.0:
        raise DomainValidationError("risk_free_rate must be > -1.0.", field_name="risk_free_rate")
    if kd_pre <= -1.0:
        raise DomainValidationError(
            "pre_tax_cost_of_debt must be > -1.0.",
            field_name="pre_tax_cost_of_debt",
        )

    warnings: list[str] = []

    mv_e = wacc_input.market_value_equity
    mv_d = wacc_input.market_value_debt
    if (mv_e is not None) ^ (mv_d is not None):
        raise DomainValidationError(
            "Both market_value_equity and market_value_debt must be provided together.",
            field_name="market_value_equity",
        )

    if mv_e is not None and mv_d is not None:
        mv_e_val = ensure_non_negative(mv_e, "market_value_equity")
        mv_d_val = ensure_non_negative(mv_d, "market_value_debt")
        total_mv = mv_e_val + mv_d_val
        if total_mv <= 0.0:
            raise DomainValidationError(
                "Sum of market_value_equity and market_value_debt must be > 0.",
                field_name="market_value_equity",
            )
        eq_w = mv_e_val / total_mv
        debt_w = mv_d_val / total_mv

        if wacc_input.equity_weight is not None and wacc_input.debt_weight is not None:
            exp_e = ensure_finite(wacc_input.equity_weight, "equity_weight")
            exp_d = ensure_finite(wacc_input.debt_weight, "debt_weight")
            if abs(exp_e - eq_w) > 1e-4 or abs(exp_d - debt_w) > 1e-4:
                warnings.append(
                    f"Market-value weights (E={eq_w:.2%}, D={debt_w:.2%}) override differing "
                    f"explicit weights (E={exp_e:.2%}, D={exp_d:.2%})."
                )
    else:
        if wacc_input.equity_weight is None or wacc_input.debt_weight is None:
            raise DomainValidationError(
                "Provide either explicit equity_weight & debt_weight or market values.",
                field_name="equity_weight",
            )
        eq_w = ensure_non_negative(wacc_input.equity_weight, "equity_weight")
        debt_w = ensure_non_negative(wacc_input.debt_weight, "debt_weight")
        if eq_w > 1.0 or debt_w > 1.0:
            raise DomainValidationError(
                "Capital weights must be in [0.0, 1.0].",
                field_name="equity_weight",
            )
        if abs((eq_w + debt_w) - 1.0) > 1e-6:
            raise DomainValidationError(
                f"equity_weight ({eq_w}) + debt_weight ({debt_w}) must sum to 1.0.",
                field_name="equity_weight",
            )
        mv_e_val = None
        mv_d_val = None

    ke = rf + beta * erp + size_prem
    kd_after = kd_pre * (1.0 - tax_rate)
    wacc = eq_w * ke + debt_w * kd_after
    hurdle = wacc + risk_adj

    if beta < 0.0:
        warnings.append(f"Negative equity beta ({beta:.2f}) lowers Ke below the risk-free rate.")
    elif beta > 2.5:
        warnings.append(f"High equity beta ({beta:.2f}) indicates elevated systematic risk.")
    if erp < 0.0:
        warnings.append("Negative equity_risk_premium is unusual; verify market assumptions.")
    if debt_w > 0.70:
        warnings.append(
            f"High leverage ({debt_w:.1%} debt): financial distress risk may offset tax shields."
        )
    if kd_pre < rf and debt_w > 0.0:
        warnings.append(
            "pre_tax_cost_of_debt is below risk_free_rate; verify corporate borrowing spread."
        )
    if ke <= kd_after and eq_w > 0.0 and debt_w > 0.0:
        warnings.append(
            "Cost of equity is at or below after-tax cost of debt; verify beta and ERP inputs."
        )
    if risk_adj < 0.0:
        warnings.append(
            "Negative project_risk_adjustment lowers the hurdle rate below corporate WACC."
        )
    if hurdle <= 0.0:
        warnings.append(
            f"Recommended hurdle rate ({hurdle:.2%}) is non-positive; "
            "verify cost-of-capital inputs."
        )

    return WaccResult(
        risk_free_rate=rf,
        beta=beta,
        equity_risk_premium=erp,
        size_or_specific_premium=size_prem,
        pre_tax_cost_of_debt=kd_pre,
        tax_rate=tax_rate,
        equity_weight=eq_w,
        debt_weight=debt_w,
        market_value_equity=mv_e_val,
        market_value_debt=mv_d_val,
        project_risk_adjustment=risk_adj,
        cost_of_equity=ke,
        after_tax_cost_of_debt=kd_after,
        wacc=wacc,
        recommended_hurdle_rate=hurdle,
        warnings=warnings,
    )
