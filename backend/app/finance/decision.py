"""Explainable Investment Decision Engine for CapitalLens."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING

from app.finance.scenarios import ScenarioAnalysisResult
from app.finance.sensitivity import BreakEvenItem
from app.finance.types import (
    VERDICT_STATUS_LABELS,
    CashFlowMode,
    DecisionStatusLabel,
    DecisionVerdict,
    DomainValidationError,
    IrrStatus,
    ProjectAssumptions,
    ValuationResult,
    ensure_finite,
    ensure_non_negative,
    format_inr,
)

if TYPE_CHECKING:
    from app.simulation.monte_carlo import MonteCarloResult


@dataclass(frozen=True, slots=True)
class DecisionPreferences:
    """Configurable governance thresholds for investment decision scoring."""

    max_payback_years: float | None = None
    max_negative_npv_prob: float | None = None
    npv_breakeven_tolerance: float | None = None
    min_pi: float | None = None


@dataclass(frozen=True, slots=True)
class DecisionCriterion:
    """Single transparent scorecard criterion in the decision evaluation."""

    key: str
    label: str
    actual_display: str
    threshold_display: str
    passed: bool
    weight: float
    score: float
    rationale: str


@dataclass(frozen=True, slots=True)
class DecisionRecommendation:
    """Deterministic explainable investment recommendation matching DecisionRecommendation DTO."""

    project_id: str
    verdict: DecisionVerdict
    status_label: DecisionStatusLabel
    confidence_score: float
    headline: str
    executive_rationale: str
    criteria: list[DecisionCriterion]
    contradictory_indicators: list[str]
    assumptions_impacting_decision: list[str]
    key_risks: list[str]
    recommended_actions: list[str]
    disclaimer: str


def _resolve_preferences(
    assumptions: ProjectAssumptions,
    preferences: DecisionPreferences | None,
) -> tuple[float, float, float, float]:
    prefs = preferences or DecisionPreferences()
    max_pb = (
        ensure_non_negative(prefs.max_payback_years, "preferences.max_payback_years")
        if prefs.max_payback_years is not None
        else min(4.0, float(assumptions.horizon_years))
    )
    max_neg_prob = (
        ensure_finite(prefs.max_negative_npv_prob, "preferences.max_negative_npv_prob")
        if prefs.max_negative_npv_prob is not None
        else 0.25
    )
    if not (0.0 <= max_neg_prob <= 1.0):
        raise DomainValidationError(
            "preferences.max_negative_npv_prob must be between 0.0 and 1.0.",
            field_name="preferences.max_negative_npv_prob",
        )
    npv_tol = (
        ensure_non_negative(prefs.npv_breakeven_tolerance, "preferences.npv_breakeven_tolerance")
        if prefs.npv_breakeven_tolerance is not None
        else 10000.0
    )
    min_pi = (
        ensure_non_negative(prefs.min_pi, "preferences.min_pi") if prefs.min_pi is not None else 1.0
    )
    return max_pb, max_neg_prob, npv_tol, min_pi


def evaluate_decision(
    assumptions: ProjectAssumptions,
    valuation: ValuationResult,
    *,
    project_id: str = "stateless",
    preferences: DecisionPreferences | None = None,
    scenarios: ScenarioAnalysisResult | None = None,
    monte_carlo: MonteCarloResult | None = None,
    breakeven: Sequence[BreakEvenItem] | None = None,
    is_hypothetical: bool = True,
) -> DecisionRecommendation:
    """Evaluate a transparent rule-based investment verdict with full driver rationale."""
    max_pb, max_neg_prob, npv_tol, min_pi = _resolve_preferences(assumptions, preferences)
    criteria: list[DecisionCriterion] = []
    contradictions: list[str] = []
    assumptions_list: list[str] = []
    risks: list[str] = []
    actions: list[str] = []

    insufficient = valuation.irr_status == IrrStatus.ALL_ZERO or (
        abs(valuation.npv) <= 1e-6
        and valuation.pv_of_inflows <= 1e-6
        and valuation.pv_of_outflows <= 1e-6
    )

    # 1. NPV criterion (weight 0.35)
    npv_passed = valuation.npv > npv_tol
    if abs(valuation.npv) <= npv_tol:
        npv_score = 50.0
    elif valuation.npv > npv_tol:
        scale_ref = max(valuation.pv_of_outflows, 1.0)
        rel_npv = valuation.npv / scale_ref
        npv_score = min(100.0, 72.0 + 140.0 * rel_npv)
    else:
        scale_ref = max(valuation.pv_of_outflows, 1.0)
        rel_loss = abs(valuation.npv) / scale_ref
        npv_score = max(0.0, 40.0 - 120.0 * rel_loss)

    criteria.append(
        DecisionCriterion(
            key="npv_value_creation",
            label="Net Present Value (NPV)",
            actual_display=format_inr(valuation.npv),
            threshold_display=f"> {format_inr(npv_tol)}",
            passed=npv_passed,
            weight=0.35,
            score=round(npv_score, 2),
            rationale=(
                f"NPV of {format_inr(valuation.npv)} at {valuation.discount_rate:.2%} hurdle "
                f"{'creates' if valuation.npv > 0 else 'destroys'} discounted economic value."
            ),
        )
    )

    # 2. Return vs Hurdle criterion (weight 0.25)
    hurdle = valuation.discount_rate
    if (
        valuation.irr_status in (IrrStatus.SINGLE_ROOT, IrrStatus.NEGATIVE_IRR)
        and valuation.irr is not None
    ):
        ret_val = valuation.irr
        ret_label = f"IRR {ret_val:.2%}"
        ret_passed = ret_val > hurdle
        spread = ret_val - hurdle
        ret_score = (
            min(100.0, max(0.0, 60.0 + spread * 400.0))
            if ret_passed
            else max(0.0, 45.0 + spread * 300.0)
        )
        ret_rationale = (
            f"Unique IRR of {ret_val:.2%} vs {hurdle:.2%} hurdle (spread {spread:+.2%})."
        )
    elif valuation.irr_status == IrrStatus.MULTIPLE_ROOTS and valuation.mirr is not None:
        ret_val = valuation.mirr
        ret_label = f"MIRR {ret_val:.2%} (Multiple IRRs)"
        ret_passed = ret_val > hurdle
        spread = ret_val - hurdle
        ret_score = min(85.0, max(20.0, 55.0 + spread * 350.0))
        ret_rationale = (
            f"Multiple IRR roots detected ({len(valuation.irr_roots)} roots); fallback to "
            f"MIRR {ret_val:.2%} vs {hurdle:.2%} hurdle."
        )
    elif valuation.mirr is not None:
        ret_val = valuation.mirr
        ret_label = f"MIRR {ret_val:.2%}"
        ret_passed = ret_val > hurdle
        ret_score = 70.0 if ret_passed else 30.0
        ret_rationale = f"IRR undefined ({valuation.irr_status.value}); MIRR is {ret_val:.2%}."
    else:
        ret_label = f"Undefined ({valuation.irr_status.value})"
        ret_passed = valuation.npv > npv_tol and not insufficient
        ret_score = 50.0 if ret_passed else 20.0
        ret_rationale = "Both IRR and MIRR are undefined; rely directly on NPV."

    criteria.append(
        DecisionCriterion(
            key="return_vs_hurdle",
            label="Return Spread vs Hurdle (IRR / MIRR)",
            actual_display=ret_label,
            threshold_display=f"> {hurdle:.2%}",
            passed=ret_passed,
            weight=0.25,
            score=round(ret_score, 2),
            rationale=ret_rationale,
        )
    )

    # 3. Profitability Index criterion (weight 0.15)
    if valuation.profitability_index is not None:
        pi = valuation.profitability_index
        pi_passed = pi >= min_pi
        pi_score = (
            min(100.0, max(0.0, 65.0 + (pi - min_pi) * 150.0))
            if pi_passed
            else max(0.0, 45.0 - (min_pi - pi) * 150.0)
        )
        pi_display = f"{pi:.4f}x"
        pi_rationale = f"Profitability Index is {pi:.4f}x against minimum {min_pi:.2f}x."
    else:
        pi_passed = valuation.npv > 0.0 and not insufficient
        pi_score = 50.0
        pi_display = "N/A (No Year 0 Outlay)"
        pi_rationale = "Year 0 cash flow is non-negative; PI ratio is undefined."

    criteria.append(
        DecisionCriterion(
            key="profitability_index",
            label="Capital Efficiency (Profitability Index)",
            actual_display=pi_display,
            threshold_display=f">= {min_pi:.2f}x",
            passed=pi_passed,
            weight=0.15,
            score=round(pi_score, 2),
            rationale=pi_rationale,
        )
    )

    # 4. Payback criterion (weight 0.15)
    pb = valuation.simple_payback_years
    if pb is not None:
        pb_passed = pb <= max_pb
        pb_score = (
            min(100.0, max(35.0, 95.0 - (pb / max(max_pb, 0.5)) * 35.0))
            if pb_passed
            else max(10.0, 45.0 - (pb - max_pb) * 15.0)
        )
        pb_display = f"{pb:.2f} yrs"
        pb_rationale = f"Simple payback is {pb:.2f} years (policy limit {max_pb:.2f} years)."
    else:
        pb_passed = False
        pb_score = 15.0 if not insufficient else 50.0
        pb_display = "Unrecovered"
        pb_rationale = "Initial investment outlay is not recovered within the project horizon."

    criteria.append(
        DecisionCriterion(
            key="payback_recovery",
            label="Capital Recovery (Simple Payback)",
            actual_display=pb_display,
            threshold_display=f"<= {max_pb:.2f} yrs",
            passed=pb_passed,
            weight=0.15,
            score=round(pb_score, 2),
            rationale=pb_rationale,
        )
    )

    # 5. Downside & Probabilistic Risk criterion (weight 0.10)
    min_prob_pos = 1.0 - max_neg_prob
    if monte_carlo is not None:
        prob_pos = monte_carlo.prob_npv_positive
        risk_passed = prob_pos >= min_prob_pos
        risk_score = min(100.0, max(0.0, prob_pos * 100.0))
        risk_display = f"P(NPV>0) = {prob_pos:.1%}"
        risk_threshold = f">= {min_prob_pos:.1%}"
        risk_rationale = (
            f"Monte Carlo ({monte_carlo.iterations} runs, seed={monte_carlo.seed}): "
            f"P(NPV > 0) = {prob_pos:.1%}, VaR(5%) = {format_inr(monte_carlo.var_5_pct)}."
        )
    elif scenarios is not None:
        exp_npv = scenarios.expected_npv
        risk_passed = exp_npv > 0.0
        risk_score = 80.0 if risk_passed else 25.0
        risk_display = f"E[NPV] = {format_inr(exp_npv)}"
        risk_threshold = "> ₹0.00"
        risk_rationale = (
            f"Scenario Expected NPV = {format_inr(exp_npv)} "
            f"(σ = {format_inr(scenarios.npv_std_dev)})."
        )
    else:
        risk_passed = True
        risk_score = 55.0
        risk_display = "Deterministic Only"
        risk_threshold = f"P(NPV>0) >= {min_prob_pos:.1%}"
        risk_rationale = "Probabilistic Monte Carlo / scenarios not yet attached to decision input."

    criteria.append(
        DecisionCriterion(
            key="downside_risk",
            label="Probabilistic / Scenario Downside Resilience",
            actual_display=risk_display,
            threshold_display=risk_threshold,
            passed=risk_passed,
            weight=0.10,
            score=round(risk_score, 2),
            rationale=risk_rationale,
        )
    )

    # Contradictions detection
    if valuation.irr_status == IrrStatus.MULTIPLE_ROOTS:
        contradictions.append(
            f"Non-conventional cash flows yield {len(valuation.irr_roots)} IRR roots; "
            "IRR rule is ambiguous while NPV remains valid."
        )
    elif valuation.irr_status == IrrStatus.NO_REAL_ROOT and valuation.npv > 0:
        contradictions.append(
            "Positive NPV exists despite absence of any real IRR root "
            "(non-standard cash flow signs)."
        )
    if (
        valuation.irr_status == IrrStatus.SINGLE_ROOT
        and valuation.irr is not None
        and (
            (valuation.irr > hurdle and valuation.npv < -npv_tol)
            or (valuation.irr < hurdle and valuation.npv > npv_tol)
        )
    ):
        contradictions.append(
            "IRR vs hurdle rule conflicts with NPV sign (borrowing-type cash flow sign reversal)."
        )
    if valuation.npv > npv_tol and (pb is None or pb > max_pb):
        contradictions.append(
            f"NPV is positive ({format_inr(valuation.npv)}) yet simple payback ({pb_display}) "
            f"fails the {max_pb:.2f}-year liquidity ceiling."
        )
    if valuation.npv > npv_tol and valuation.discounted_payback_years is None:
        contradictions.append(
            "Project has positive NPV via terminal/late flows or boundary rounding, yet "
            "discounted payback is unrecovered."
        )
    if valuation.annualized_roi is not None and valuation.irr is not None:
        if abs(valuation.annualized_roi - valuation.irr) > 0.02:
            contradictions.append(
                f"Simple annualized ROI ({valuation.annualized_roi:.2%}) diverges from "
                f"time-weighted IRR ({valuation.irr:.2%}) because simple ROI ignores timing."
            )
    if scenarios is not None and valuation.npv > npv_tol and scenarios.expected_npv <= 0.0:
        contradictions.append(
            f"Base NPV is positive ({format_inr(valuation.npv)}), but probability-weighted "
            f"Expected NPV is negative/zero ({format_inr(scenarios.expected_npv)})."
        )
    if monte_carlo is not None and valuation.npv > npv_tol and monte_carlo.prob_npv_positive < 0.50:
        contradictions.append(
            "Deterministic base NPV is positive, yet Monte Carlo shows <50% probability of "
            f"positive NPV ({monte_carlo.prob_npv_positive:.1%})."
        )

    # Assumptions impacting decision
    mode_label = (
        "Mode A Direct (pre-tax, excluding depreciation/working capital/inflation)"
        if CashFlowMode(assumptions.mode) == CashFlowMode.MODE_A_DIRECT
        else (
            f"Mode B Detailed FCF (tax={assumptions.tax_rate:.1%}, "
            f"dep={assumptions.depreciation_method}, basis={assumptions.price_basis})"
        )
    )
    assumptions_list.append(f"Cash flow methodology: {mode_label}.")
    assumptions_list.append(
        f"Hurdle rate {valuation.discount_rate:.2%} across a {assumptions.horizon_years}-year "
        f"horizon with {format_inr(assumptions.initial_outlay)} Year 0 outlay."
    )
    assumptions_list.append(
        f"Projected Year 1 gross savings of {format_inr(assumptions.annual_gross_savings)} and "
        f"annual opex of {format_inr(assumptions.annual_operating_cost)}."
    )

    # Risks & Actions from breakeven, Monte Carlo, scenarios, and cash flow warnings
    for w in valuation.warnings:
        risks.append(w)

    tight_breakeven = False
    if breakeven:
        for item in breakeven:
            if item.achieved and item.margin_of_safety_pct is not None:
                if item.margin_of_safety_pct < 0.10:
                    be_str = (
                        f"{item.break_even_value:.4f}"
                        if item.variable_key in ("discount_rate", "savings_realization_pct")
                        else format_inr(item.break_even_value or 0.0)
                    )
                    risks.append(
                        f"Narrow {item.variable_label} margin of safety "
                        f"({item.margin_of_safety_pct:.2%}); break-even occurs at {be_str}."
                    )
                if (
                    item.variable_key in ("annual_gross_savings", "savings_realization_pct")
                    and item.margin_of_safety_pct < 0.03
                ):
                    tight_breakeven = True

    if scenarios is not None:
        neg_scens = [s for s in scenarios.scenarios if s.valuation.npv < 0.0]
        if neg_scens:
            worst = min(neg_scens, key=lambda s: s.valuation.npv)
            risks.append(
                f"Downside '{worst.name}' scenario yields NPV = {format_inr(worst.valuation.npv)} "
                f"(probability {worst.probability:.1%})."
            )
    if monte_carlo is not None:
        if monte_carlo.var_5_pct < 0.0:
            risks.append(
                f"5% tail Value-at-Risk (VaR) is {format_inr(monte_carlo.var_5_pct)}; "
                f"CVaR (Expected Shortfall) is {format_inr(monte_carlo.cvar_5_pct)}."
            )

    # Verdict selection
    if insufficient:
        verdict = DecisionVerdict.DEFER_FOR_REVIEW
        headline = "Defer for Review — Insufficient Non-Zero Cash Flow Information"
        exec_rationale = (
            "All cash flows are zero or lack actionable investment/benefit entries; "
            "provide complete Year 0..N outlay and benefit assumptions before capital commitment."
        )
        actions.append("Complete Year 0 CapEx and Year 1..N gross benefit / opex inputs.")
    elif abs(valuation.npv) <= npv_tol:
        verdict = DecisionVerdict.FINANCIAL_BREAKEVEN
        headline = (
            f"Financial Break-Even — NPV ({format_inr(valuation.npv)}) "
            f"Within ±{format_inr(npv_tol)}"
        )
        exec_rationale = (
            f"Project NPV ({format_inr(valuation.npv)}) sits within the ±{format_inr(npv_tol)} "
            "break-even tolerance around zero, earning approximately the cost of capital without "
            "material economic surplus."
        )
        actions.append(
            "Validate savings realization buffers and explore CapEx/opex optimization "
            "before approval."
        )
    elif valuation.npv < -npv_tol:
        verdict = DecisionVerdict.REJECT
        headline = f"Reject — Financially Unviable (NPV {format_inr(valuation.npv)})"
        exec_rationale = (
            f"Project destroys discounted shareholder value at the {valuation.discount_rate:.2%} "
            f"hurdle rate (NPV = {format_inr(valuation.npv)}). Capital should not be committed "
            "under current assumptions."
        )
        actions.append("Reduce upfront CapEx or improve recurring gross savings above break-even.")
    else:
        concerns: list[str] = []
        if not ret_passed:
            concerns.append("return vs hurdle criterion")
        if not pi_passed:
            concerns.append("Profitability Index floor")
        if not pb_passed:
            concerns.append("payback liquidity limit")
        if not risk_passed:
            concerns.append("downside probability threshold")
        if valuation.irr_status in (IrrStatus.MULTIPLE_ROOTS, IrrStatus.NO_REAL_ROOT):
            concerns.append("non-conventional IRR ambiguity")
        if tight_breakeven:
            concerns.append("ultra-thin break-even margin (<3%)")

        if concerns:
            verdict = DecisionVerdict.CONDITIONAL_APPROVE
            headline = (
                f"Conditionally Approve — Positive NPV ({format_inr(valuation.npv)}) "
                "with Risk Concerns"
            )
            exec_rationale = (
                f"Project generates positive NPV of {format_inr(valuation.npv)}, but triggers "
                f"risk/governance flags on {', '.join(concerns)}."
            )
            actions.append(
                "Establish milestone gates and mitigation controls addressing: "
                f"{', '.join(concerns)}."
            )
        else:
            verdict = DecisionVerdict.APPROVE
            headline = f"Approve — Financially Viable (NPV {format_inr(valuation.npv)})"
            exec_rationale = (
                f"Project exceeds the {valuation.discount_rate:.2%} cost of capital with NPV of "
                f"{format_inr(valuation.npv)}, satisfying return, capital efficiency, payback, and "
                "downside resilience thresholds."
            )
            actions.append(
                "Proceed to staged implementation with quarterly benefit-realization tracking."
            )

    if monte_carlo is None:
        actions.append(
            "Run seeded Monte Carlo simulation (10,000 iterations) to quantify tail risk."
        )
    if CashFlowMode(assumptions.mode) == CashFlowMode.MODE_A_DIRECT:
        actions.append(
            "Validate tax, depreciation, and working capital sensitivity in Mode B Detailed FCF."
        )

    weighted_score = sum(c.weight * c.score for c in criteria)
    confidence_score = round(min(100.0, max(0.0, weighted_score)), 2)

    hypothetical_note = (
        "Evaluated on hypothetical/user-configured case assumptions for academic and "
        "decision-support illustration; not real corporate financial data. "
        if is_hypothetical
        else ""
    )
    disclaimer = (
        f"{hypothetical_note}Deterministic rule-based decision scorecard reflects configured "
        "thresholds and supplied cash flow, scenario, and simulation inputs rather than binding "
        "fiduciary or investment advice."
    )

    return DecisionRecommendation(
        project_id=project_id,
        verdict=verdict,
        status_label=VERDICT_STATUS_LABELS[verdict],
        confidence_score=confidence_score,
        headline=headline,
        executive_rationale=exec_rationale,
        criteria=criteria,
        contradictory_indicators=contradictions,
        assumptions_impacting_decision=assumptions_list,
        key_risks=risks,
        recommended_actions=actions,
        disclaimer=disclaimer,
    )
