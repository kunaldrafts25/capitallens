"""Unit tests for CAPM Cost of Equity and WACC calculation."""

from __future__ import annotations

import pytest

from app.finance.types import DomainValidationError
from app.finance.wacc import WaccInput, calculate_wacc


def test_wacc_explicit_weights_exact() -> None:
    res = calculate_wacc(
        WaccInput(
            risk_free_rate=0.07,
            beta=1.10,
            equity_risk_premium=0.065,
            size_or_specific_premium=0.01,
            pre_tax_cost_of_debt=0.09,
            tax_rate=0.25,
            equity_weight=0.70,
            debt_weight=0.30,
            project_risk_adjustment=0.005,
        )
    )
    expected_ke = 0.07 + 1.10 * 0.065 + 0.01  # 0.1515
    expected_kd = 0.09 * 0.75  # 0.0675
    expected_wacc = 0.70 * expected_ke + 0.30 * expected_kd  # 0.1263
    assert res.cost_of_equity == pytest.approx(expected_ke)
    assert res.after_tax_cost_of_debt == pytest.approx(expected_kd)
    assert res.wacc == pytest.approx(expected_wacc)
    assert res.recommended_hurdle_rate == pytest.approx(expected_wacc + 0.005)
    assert not res.warnings


def test_wacc_market_value_weights_override_explicit_with_warning() -> None:
    res = calculate_wacc(
        WaccInput(
            risk_free_rate=0.07,
            beta=1.0,
            equity_risk_premium=0.06,
            pre_tax_cost_of_debt=0.08,
            tax_rate=0.25,
            equity_weight=0.50,
            debt_weight=0.50,
            market_value_equity=800.0,
            market_value_debt=200.0,
        )
    )
    assert res.equity_weight == pytest.approx(0.80)
    assert res.debt_weight == pytest.approx(0.20)
    assert any("Market-value weights" in w for w in res.warnings)


def test_wacc_financing_warnings() -> None:
    res = calculate_wacc(
        WaccInput(
            risk_free_rate=0.07,
            beta=-0.6,
            equity_risk_premium=0.06,
            pre_tax_cost_of_debt=0.05,  # < risk_free_rate
            tax_rate=0.25,
            equity_weight=0.20,
            debt_weight=0.80,  # high leverage > 0.70
            project_risk_adjustment=-0.05,
        )
    )
    assert any("Negative equity beta" in w for w in res.warnings)
    assert any("High leverage" in w for w in res.warnings)
    assert any("below risk_free_rate" in w for w in res.warnings)
    assert any("at or below after-tax cost of debt" in w for w in res.warnings)
    assert any("Negative project_risk_adjustment" in w for w in res.warnings)
    assert any("non-positive" in w for w in res.warnings)

    high_beta = calculate_wacc(WaccInput(beta=3.0, equity_risk_premium=-0.01))
    assert any("High equity beta" in w for w in high_beta.warnings)
    assert any("Negative equity_risk_premium" in w for w in high_beta.warnings)


@pytest.mark.parametrize(
    "bad_input",
    [
        WaccInput(equity_weight=0.60, debt_weight=0.30),  # doesn't sum to 1
        WaccInput(equity_weight=1.2, debt_weight=0.0),
        WaccInput(equity_weight=None, debt_weight=None),
        WaccInput(market_value_equity=100.0, market_value_debt=None),
        WaccInput(market_value_equity=0.0, market_value_debt=0.0),
        WaccInput(tax_rate=1.5),
        WaccInput(risk_free_rate=-1.0),
        WaccInput(pre_tax_cost_of_debt=-1.0),
    ],
)
def test_wacc_validation_errors(bad_input: WaccInput) -> None:
    with pytest.raises(DomainValidationError):
        calculate_wacc(bad_input)
