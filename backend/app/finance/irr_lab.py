"""IRR Limitations Laboratory: all 7 canonical academic cases plus custom stream evaluation."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from app.finance.irr import analyze_irr
from app.finance.types import DomainValidationError, IrrStatus, ValuationResult, ensure_finite
from app.finance.valuation import evaluate_cash_flows


@dataclass(frozen=True, slots=True)
class IrrLabOptionResult:
    """Evaluated option inside an IRR Laboratory case."""

    label: str
    cash_flows: list[float]
    valuation: ValuationResult


@dataclass(frozen=True, slots=True)
class IrrLabCaseResult:
    """Complete IRR Laboratory diagnostic case matching IrrLabCaseResult DTO."""

    case_id: str
    title: str
    academic_concept: str
    discount_rate: float
    options: list[IrrLabOptionResult]
    crossover_rate: float | None
    incremental_cash_flows: list[float] | None
    incremental_valuation: ValuationResult | None
    naive_irr_choice: str
    npv_recommended_choice: str
    explanation: str


def _compute_crossover_and_incremental(
    cf_a: Sequence[float],
    cf_b: Sequence[float],
    discount_rate: float,
) -> tuple[float | None, list[float] | None, ValuationResult | None]:
    """Compute incremental cash flow (B - A) valuation and Fisher crossover rate."""
    if len(cf_a) != len(cf_b):
        return None, None, None
    incremental = [float(b) - float(a) for a, b in zip(cf_a, cf_b, strict=True)]
    inc_val = evaluate_cash_flows(incremental, discount_rate)
    irr_res = analyze_irr(incremental)
    crossover: float | None = None
    if irr_res.irr_roots:
        non_neg = [r for r in irr_res.irr_roots if r >= 0.0]
        crossover = non_neg[0] if non_neg else irr_res.irr_roots[0]
    return crossover, incremental, inc_val


def get_canonical_irr_lab_cases() -> list[IrrLabCaseResult]:
    """Evaluate and return all 7 mandatory IRR Limitations Laboratory cases."""
    cases: list[IrrLabCaseResult] = []

    # 1. Multiple IRRs: [-100, +230, -132] -> roots 10% and 20%
    mr_cf = [-100.0, 230.0, -132.0]
    mr_rate = 0.15
    mr_val = evaluate_cash_flows(
        mr_cf,
        mr_rate,
        profile_rates=[0.0, 0.05, 0.10, 0.15, 0.20, 0.25, 0.30],
    )
    cases.append(
        IrrLabCaseResult(
            case_id="multiple_roots",
            title="Multiple IRRs on Non-Conventional Cash Flows",
            academic_concept="Descartes' Rule of Signs & Non-Conventional Cash Flow Polynomials",
            discount_rate=mr_rate,
            options=[
                IrrLabOptionResult(
                    label="Non-Conventional Project ([-100, +230, -132])",
                    cash_flows=mr_cf,
                    valuation=mr_val,
                )
            ],
            crossover_rate=None,
            incremental_cash_flows=None,
            incremental_valuation=None,
            naive_irr_choice="Ambiguous (two valid IRRs: 10.00% and 20.00%)",
            npv_recommended_choice=(
                "Accept at 15% hurdle (NPV = +0.19 > 0; reject outside 10%–20%)"
            ),
            explanation=(
                "Because the cash flow stream changes sign twice (- -> + -> -), the NPV equation "
                "has two positive real roots: 10.00% and 20.00%. Standard IRR rules break down; "
                "NPV is positive only between 10% and 20% and negative outside that band."
            ),
        )
    )

    # 2. No Real IRR
    nr_cf_a = [100000.0, 120000.0, 140000.0]
    nr_cf_b = [100000.0, -300000.0, 250000.0]
    nr_rate = 0.10
    nr_val_a = evaluate_cash_flows(nr_cf_a, nr_rate)
    nr_val_b = evaluate_cash_flows(nr_cf_b, nr_rate)
    cases.append(
        IrrLabCaseResult(
            case_id="no_real_irr",
            title="Absence of Any Real IRR Root",
            academic_concept="Sign-Invariant & Complex-Root NPV Polynomials",
            discount_rate=nr_rate,
            options=[
                IrrLabOptionResult(
                    label="All-Positive Stream ([+1L, +1.2L, +1.4L])",
                    cash_flows=nr_cf_a,
                    valuation=nr_val_a,
                ),
                IrrLabOptionResult(
                    label="Complex-Root Stream ([+1L, -3L, +2.5L])",
                    cash_flows=nr_cf_b,
                    valuation=nr_val_b,
                ),
            ],
            crossover_rate=None,
            incremental_cash_flows=None,
            incremental_valuation=None,
            naive_irr_choice="Undefined (No real IRR exists for either stream)",
            npv_recommended_choice=(
                "Evaluate via NPV: both streams have strictly positive NPV at 10%"
            ),
            explanation=(
                "An all-positive stream never changes sign, and [+1L, -3L, +2.5L] has two sign "
                "changes with a negative quadratic discriminant (complex roots only). In both "
                "cases NPV never crosses zero across (-100%, +inf), making IRR undefined while "
                "NPV remains exact and well-defined."
            ),
        )
    )

    # 3. Scale Disparity: ₹1L -> ₹1.4L (40% IRR) vs ₹10L -> ₹13L (30% IRR) at 10%
    sc_cf_a = [-100000.0, 140000.0]
    sc_cf_b = [-1000000.0, 1300000.0]
    sc_rate = 0.10
    sc_val_a = evaluate_cash_flows(sc_cf_a, sc_rate)
    sc_val_b = evaluate_cash_flows(sc_cf_b, sc_rate)
    sc_cross, sc_inc, sc_inc_val = _compute_crossover_and_incremental(sc_cf_a, sc_cf_b, sc_rate)
    cases.append(
        IrrLabCaseResult(
            case_id="scale_disparity",
            title="Mutually Exclusive Scale Disparity (40% IRR vs ₹1.82L NPV)",
            academic_concept="Percentage Return vs Absolute Wealth Creation (Value Additivity)",
            discount_rate=sc_rate,
            options=[
                IrrLabOptionResult(
                    label="Option A — Small Scale (₹1,00,000 -> ₹1,40,000)",
                    cash_flows=sc_cf_a,
                    valuation=sc_val_a,
                ),
                IrrLabOptionResult(
                    label="Option B — Large Scale (₹10,00,000 -> ₹13,00,000)",
                    cash_flows=sc_cf_b,
                    valuation=sc_val_b,
                ),
            ],
            crossover_rate=sc_cross,
            incremental_cash_flows=sc_inc,
            incremental_valuation=sc_inc_val,
            naive_irr_choice="Option A (Small Scale — 40.00% IRR > 30.00% IRR)",
            npv_recommended_choice="Option B (Large Scale — ₹1,81,818.18 NPV > ₹27,272.73 NPV)",
            explanation=(
                "IRR ignores investment scale. Option A earns 40% on ₹1,00,000 (₹27,272.73 NPV), "
                "whereas Option B earns 30% on ₹10,00,000 (₹1,81,818.18 NPV). Incremental analysis "
                "(B - A = [-₹9L, +₹11.6L]) yields 28.89% IRR > 10% hurdle (+₹1,54,545.45 "
                "incremental NPV)."
            ),
        )
    )

    # 4. Timing Crossover (Fisher Intersection)
    tc_cf_a = [-1000000.0, 800000.0, 400000.0, 100000.0]
    tc_cf_b = [-1000000.0, 100000.0, 400000.0, 1050000.0]
    tc_rate = 0.08
    tc_val_a = evaluate_cash_flows(tc_cf_a, tc_rate)
    tc_val_b = evaluate_cash_flows(tc_cf_b, tc_rate)
    tc_cross, tc_inc, tc_inc_val = _compute_crossover_and_incremental(tc_cf_a, tc_cf_b, tc_rate)
    cases.append(
        IrrLabCaseResult(
            case_id="timing_crossover",
            title="Cash Flow Timing & Fisher Crossover Rate",
            academic_concept="Fisher Intersection & Discount-Rate Sensitivity of Back-Loaded Flows",
            discount_rate=tc_rate,
            options=[
                IrrLabOptionResult(
                    label="Option A — Front-Loaded Cash Flows",
                    cash_flows=tc_cf_a,
                    valuation=tc_val_a,
                ),
                IrrLabOptionResult(
                    label="Option B — Back-Loaded Growth Cash Flows",
                    cash_flows=tc_cf_b,
                    valuation=tc_val_b,
                ),
            ],
            crossover_rate=tc_cross,
            incremental_cash_flows=tc_inc,
            incremental_valuation=tc_inc_val,
            naive_irr_choice="Option A (Front-Loaded — higher IRR)",
            npv_recommended_choice=(
                "Option B (Back-Loaded — higher NPV below Fisher crossover rate)"
            ),
            explanation=(
                "At 8% hurdle (below the ~16.50% Fisher crossover rate), back-loaded Option B "
                "creates higher NPV than front-loaded Option A despite having a lower IRR. Above "
                "the crossover rate, Option A dominates both on IRR and NPV."
            ),
        )
    )

    # 5. Reinvestment Assumption Distortion (IRR vs MIRR)
    ri_cf = [-1000000.0, 900000.0, 400000.0, 200000.0]
    ri_rate = 0.12
    ri_val = evaluate_cash_flows(ri_cf, ri_rate, finance_rate=0.12, reinvestment_rate=0.12)
    cases.append(
        IrrLabCaseResult(
            case_id="reinvestment_assumption",
            title="Unrealistic IRR Reinvestment Assumption vs MIRR",
            academic_concept="Implicit IRR Compounding vs Cost-of-Capital Reinvestment (MIRR)",
            discount_rate=ri_rate,
            options=[
                IrrLabOptionResult(
                    label="Front-Loaded Automation Project",
                    cash_flows=ri_cf,
                    valuation=ri_val,
                )
            ],
            crossover_rate=None,
            incremental_cash_flows=None,
            incremental_valuation=None,
            naive_irr_choice=(
                f"Projects {ri_val.irr:.2%} return assuming interim reinvestment at "
                f"{ri_val.irr:.2%}"
            ),
            npv_recommended_choice=(
                f"MIRR = {ri_val.mirr:.2%} (reinvesting interim inflows at 12.00% hurdle)"
            ),
            explanation=(
                "Standard IRR mathematically assumes every intermediate cash inflow is "
                "reinvested at the project's own high IRR (~30.3%). MIRR corrects this bias by "
                "compounding inflows at the firm's realistic 12% cost of capital, yielding a "
                "lower, more defensible return."
            ),
        )
    )

    # 6. Negative IRR
    ng_cf = [-1000000.0, 250000.0, 250000.0, 250000.0]
    ng_rate = 0.10
    ng_val = evaluate_cash_flows(ng_cf, ng_rate)
    cases.append(
        IrrLabCaseResult(
            case_id="negative_irr",
            title="Negative IRR When Total Inflows Fail to Recover Outlay",
            academic_concept="Capital Erosion & Negative Real Root Detection",
            discount_rate=ng_rate,
            options=[
                IrrLabOptionResult(
                    label="Underperforming Project (₹7.5L total inflows vs ₹10L outlay)",
                    cash_flows=ng_cf,
                    valuation=ng_val,
                )
            ],
            crossover_rate=None,
            incremental_cash_flows=None,
            incremental_valuation=None,
            naive_irr_choice="Reject (Negative IRR; capital unrecovered even at 0% discount rate)",
            npv_recommended_choice="Reject (Negative NPV across all non-negative discount rates)",
            explanation=(
                "Undiscounted cumulative inflows (₹7,50,000) fall short of the ₹10,00,000 initial "
                "outlay, producing a unique negative real IRR (-13.10%) and undefined simple "
                "payback."
            ),
        )
    )

    # 7. Mutually Exclusive NPV vs IRR Ranking Conflict with Incremental (B - A) Analysis
    rk_cf_a = [-1500000.0, 900000.0, 700000.0, 400000.0]
    rk_cf_b = [-2500000.0, 750000.0, 1000000.0, 1650000.0]
    rk_rate = 0.10
    rk_val_a = evaluate_cash_flows(rk_cf_a, rk_rate)
    rk_val_b = evaluate_cash_flows(rk_cf_b, rk_rate)
    rk_cross, rk_inc, rk_inc_val = _compute_crossover_and_incremental(rk_cf_a, rk_cf_b, rk_rate)
    cases.append(
        IrrLabCaseResult(
            case_id="npv_irr_ranking_conflict",
            title="Mutually Exclusive Ranking Conflict Resolved via Incremental (B - A)",
            academic_concept="Incremental IRR & NPV Dominance for Mutually Exclusive Investments",
            discount_rate=rk_rate,
            options=[
                IrrLabOptionResult(
                    label="Option A — Rapid Payback Automation",
                    cash_flows=rk_cf_a,
                    valuation=rk_val_a,
                ),
                IrrLabOptionResult(
                    label="Option B — Enterprise Platform Automation",
                    cash_flows=rk_cf_b,
                    valuation=rk_val_b,
                ),
            ],
            crossover_rate=rk_cross,
            incremental_cash_flows=rk_inc,
            incremental_valuation=rk_inc_val,
            naive_irr_choice="Option A (higher standalone IRR)",
            npv_recommended_choice=(
                "Option B (higher NPV and incremental B - A NPV > 0, incremental IRR > 10%)"
            ),
            explanation=(
                "When mutually exclusive alternatives differ in scale and timing, Option A offers "
                "a higher percentage IRR while Option B generates greater absolute NPV at 10%. "
                "Evaluating the incremental outlay (B - A) yields positive incremental NPV and an "
                "incremental IRR exceeding the 10% hurdle rate, confirming Option B is optimal."
            ),
        )
    )

    return cases


def evaluate_custom_irr_lab(
    cash_flows: Sequence[float],
    discount_rate: float = 0.12,
    *,
    label: str = "Option A (Custom Stream)",
    compare_cash_flows: Sequence[float] | None = None,
    compare_label: str = "Option B (Comparison Stream)",
) -> IrrLabCaseResult:
    """Evaluate custom single or dual cash flow streams in the IRR Limitations Laboratory."""
    if not cash_flows:
        raise DomainValidationError("cash_flows cannot be empty.", field_name="cash_flows")

    cfs_a = [ensure_finite(x, f"cash_flows[{i}]") for i, x in enumerate(cash_flows)]
    val_a = evaluate_cash_flows(cfs_a, discount_rate)
    options = [IrrLabOptionResult(label=label, cash_flows=cfs_a, valuation=val_a)]

    crossover: float | None = None
    incremental: list[float] | None = None
    inc_val: ValuationResult | None = None

    if compare_cash_flows is not None:
        if not compare_cash_flows:
            raise DomainValidationError(
                "compare_cash_flows cannot be empty when provided.",
                field_name="compare_cash_flows",
            )
        cfs_b = [
            ensure_finite(x, f"compare_cash_flows[{i}]") for i, x in enumerate(compare_cash_flows)
        ]
        val_b = evaluate_cash_flows(cfs_b, discount_rate)
        options.append(IrrLabOptionResult(label=compare_label, cash_flows=cfs_b, valuation=val_b))
        crossover, incremental, inc_val = _compute_crossover_and_incremental(
            cfs_a, cfs_b, discount_rate
        )
        best_npv_opt = max(options, key=lambda o: o.valuation.npv)
        npv_choice = f"{best_npv_opt.label} (highest NPV)"
        irr_valid = [o for o in options if o.valuation.irr is not None]
        if len(irr_valid) == len(options):
            best_irr_opt = max(irr_valid, key=lambda o: o.valuation.irr or float("-inf"))
            irr_choice = f"{best_irr_opt.label} ({best_irr_opt.valuation.irr:.2%} IRR)"
        else:
            irr_choice = "Ambiguous / Undefined (one or more options lack a unique real IRR)"
        explanation = (
            f"Custom pairwise comparison at {discount_rate:.2%} hurdle rate. "
            f"NPV favors {best_npv_opt.label}."
        )
        if crossover is not None:
            explanation += f" Fisher crossover rate is {crossover:.4%}."
    else:
        status = val_a.irr_status
        if status == IrrStatus.MULTIPLE_ROOTS:
            irr_choice = f"Ambiguous ({len(val_a.irr_roots)} IRR roots)"
        elif status in (IrrStatus.ALL_ZERO, IrrStatus.NO_REAL_ROOT):
            irr_choice = f"Undefined ({status.value})"
        else:
            assert val_a.irr is not None
            irr_choice = (
                f"{'Accept' if val_a.irr > discount_rate else 'Reject'} "
                f"(IRR {val_a.irr:.2%} vs {discount_rate:.2%} hurdle)"
            )
        npv_choice = (
            "Accept (NPV > 0)"
            if val_a.npv > 0.0
            else ("Break-even (NPV = 0)" if abs(val_a.npv) <= 1e-9 else "Reject (NPV < 0)")
        )
        explanation = val_a.irr_warning or (
            f"Unique IRR of {val_a.irr:.4%} evaluated against {discount_rate:.2%} hurdle rate."
            if val_a.irr is not None
            else "Evaluate via NPV profile."
        )

    return IrrLabCaseResult(
        case_id="custom",
        title="Custom Cash Flow IRR & NPV Diagnostic",
        academic_concept="Interactive Cash Flow Root Structure & NPV Profile Analysis",
        discount_rate=float(discount_rate),
        options=options,
        crossover_rate=crossover,
        incremental_cash_flows=incremental,
        incremental_valuation=inc_val,
        naive_irr_choice=irr_choice,
        npv_recommended_choice=npv_choice,
        explanation=explanation,
    )
