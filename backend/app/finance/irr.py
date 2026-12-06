"""NPV calculation and exhaustive multi-method IRR root analysis."""

from __future__ import annotations

import math
from collections.abc import Sequence

import numpy as np
from scipy import optimize

from app.finance.types import (
    DomainValidationError,
    IrrAnalysisResult,
    IrrStatus,
    ensure_finite,
    ensure_rate_gt_minus_one,
)


def _validate_cash_flow_sequence(cash_flows: Sequence[float]) -> list[float]:
    if not cash_flows:
        raise DomainValidationError(
            "cash_flows must contain at least one period (Year 0).",
            field_name="cash_flows",
        )
    return [ensure_finite(cf, f"cash_flows[{i}]") for i, cf in enumerate(cash_flows)]


def _horner_npv(cash_flows: Sequence[float], discount_rate: float) -> float:
    """Evaluate NPV safely via Horner's method in discount factor d = 1 / (1 + r)."""
    d = 1.0 / (1.0 + discount_rate)
    acc = 0.0
    for cf in reversed(cash_flows):
        acc = acc * d + cf
    return acc


def calculate_npv(cash_flows: Sequence[float], discount_rate: float) -> float:
    """Compute Net Present Value: sum_{t=0..N} CF[t] / (1 + r)^t (Year 0 undiscounted)."""
    cfs = _validate_cash_flow_sequence(cash_flows)
    r = ensure_rate_gt_minus_one(discount_rate, "discount_rate")
    try:
        npv = _horner_npv(cfs, r)
    except OverflowError as exc:
        raise DomainValidationError(
            f"NPV overflowed at discount_rate={r}.",
            field_name="discount_rate",
        ) from exc
    if not math.isfinite(npv):
        raise DomainValidationError(
            f"NPV is non-finite at discount_rate={r}.",
            field_name="discount_rate",
        )
    return float(npv)


def count_sign_changes(cash_flows: Sequence[float], zero_tol: float = 1e-12) -> int:
    """Count sign changes across non-zero elements of a cash flow stream."""
    nonzero_signs = [1 if cf > 0.0 else -1 for cf in cash_flows if abs(cf) > zero_tol]
    if len(nonzero_signs) < 2:
        return 0
    return sum(1 for a, b in zip(nonzero_signs, nonzero_signs[1:], strict=False) if a != b)


def _trim_zero_edges(cash_flows: list[float], zero_tol: float = 1e-15) -> list[float]:
    start = 0
    end = len(cash_flows)
    while start < end and abs(cash_flows[start]) <= zero_tol:
        start += 1
    while end > start and abs(cash_flows[end - 1]) <= zero_tol:
        end -= 1
    return cash_flows[start:end]


def _safe_npv_for_scan(trimmed: list[float], r: float) -> float | None:
    if r <= -1.0:
        return None
    try:
        val = _horner_npv(trimmed, r)
    except OverflowError:
        return None
    return val if math.isfinite(val) else None


def _is_valid_root(trimmed: list[float], r: float) -> tuple[bool, float]:
    """Verify NPV(r) == 0 within scale-aware tolerance."""
    if not math.isfinite(r) or r <= -1.0:
        return False, float("inf")
    val = _safe_npv_for_scan(trimmed, r)
    if val is None:
        return False, float("inf")
    inv_one_plus_r = 1.0 / (1.0 + r)
    term_mag = 0.0
    factor = 1.0
    for cf in trimmed:
        term_mag += abs(cf) * factor
        if not math.isfinite(term_mag):
            return False, float("inf")
        factor *= inv_one_plus_r
    scale = max(term_mag, 1.0)
    return abs(val) <= 1e-6 * scale, abs(val)


def _polish_candidate_root(trimmed: list[float], r: float) -> float | None:
    """Refine candidate root using local bracketing + brentq or secant/newton polishing."""
    for eps in (1e-6, 1e-4, 1e-2, 0.05):
        lo = max(-0.9999999, r - eps * max(1.0, abs(r)))
        hi = r + eps * max(1.0, abs(r))
        f_lo = _safe_npv_for_scan(trimmed, lo)
        f_hi = _safe_npv_for_scan(trimmed, hi)
        if f_lo is not None and f_hi is not None and f_lo * f_hi <= 0.0:
            try:
                refined = float(
                    optimize.brentq(
                        lambda x: _horner_npv(trimmed, x),
                        lo,
                        hi,
                        xtol=1e-12,
                        rtol=1e-12,
                        maxiter=200,
                    )
                )
                valid, _ = _is_valid_root(trimmed, refined)
                if valid:
                    return refined
            except (ValueError, RuntimeError, OverflowError):
                pass
    valid, _ = _is_valid_root(trimmed, r)
    return r if valid else None


def _deduplicate_roots(trimmed: list[float], candidates: list[float]) -> list[float]:
    """Sort and merge roots closer than 1e-8 (keeping lowest residual)."""
    valid_pairs: list[tuple[float, float]] = []
    for r in candidates:
        ok, err = _is_valid_root(trimmed, r)
        if ok:
            valid_pairs.append((float(r), err))
    if not valid_pairs:
        return []
    valid_pairs.sort(key=lambda item: item[0])
    deduped: list[tuple[float, float]] = [valid_pairs[0]]
    for r, err in valid_pairs[1:]:
        prev_r, prev_err = deduped[-1]
        if abs(r - prev_r) <= 1e-8 * max(1.0, abs(prev_r)):
            if err < prev_err:
                deduped[-1] = (r, err)
        else:
            deduped.append((r, err))
    return [r for r, _ in deduped]


def analyze_irr(cash_flows: Sequence[float]) -> IrrAnalysisResult:
    """Exhaustively detect all real IRR roots in (-1, +inf) and classify IRR status."""
    cfs = _validate_cash_flow_sequence(cash_flows)
    max_abs = max(abs(cf) for cf in cfs)
    if max_abs <= 1e-12:
        return IrrAnalysisResult(
            irr=None,
            irr_status=IrrStatus.ALL_ZERO,
            irr_roots=[],
            sign_changes_count=0,
            irr_warning="All cash flows are zero; IRR is mathematically undefined.",
        )

    sign_changes = count_sign_changes(cfs)
    if sign_changes == 0:
        return IrrAnalysisResult(
            irr=None,
            irr_status=IrrStatus.NO_REAL_ROOT,
            irr_roots=[],
            sign_changes_count=0,
            irr_warning=(
                "Cash flows have no sign change (all non-negative or all non-positive); "
                "no real IRR exists."
            ),
        )

    trimmed = _trim_zero_edges(cfs)
    if len(trimmed) < 2:
        return IrrAnalysisResult(
            irr=None,
            irr_status=IrrStatus.NO_REAL_ROOT,
            irr_roots=[],
            sign_changes_count=sign_changes,
            irr_warning="Insufficient non-zero cash flow periods to define IRR.",
        )

    candidates: list[float] = []
    poly_uncertain = False

    # 1. Polynomial roots via companion matrix on x = 1 + r
    try:
        poly_roots = np.roots(np.asarray(trimmed, dtype=np.float64))
        for z in poly_roots:
            scale_z = max(1.0, float(abs(z.real)))
            if abs(float(z.imag)) <= 1e-6 * scale_z and float(z.real) > 1e-9:
                r_cand = float(z.real - 1.0)
                polished = _polish_candidate_root(trimmed, r_cand)
                if polished is not None:
                    candidates.append(polished)
            elif abs(float(z.imag)) <= 1e-2 * scale_z and float(z.real) > 1e-9:
                # Near-real root in high-degree / ill-conditioned polynomial: flag for careful scan
                poly_uncertain = True
    except Exception:
        poly_uncertain = True

    # 2. Dense multi-scale bracket scan across (-0.999999, 100.0) + midpoints between poly roots
    grid_points: list[float] = [
        -0.999999,
        -0.99999,
        -0.9999,
        -0.999,
        -0.99,
    ]
    grid_points.extend(np.linspace(-0.98, 2.0, 1193).tolist())
    grid_points.extend(np.geomspace(2.01, 100.0, 250).tolist())

    # Insert extra brackets around polynomial root candidates so close multiple roots are isolated
    sorted_poly_cands = sorted(set(candidates))
    for i, c in enumerate(sorted_poly_cands):
        if -0.999999 < c < 100.0:
            grid_points.append(c)
        if i + 1 < len(sorted_poly_cands):
            mid = 0.5 * (c + sorted_poly_cands[i + 1])
            if -0.999999 < mid < 100.0:
                grid_points.append(mid)

    grid = sorted(set(grid_points))
    prev_r: float | None = None
    prev_val: float | None = None
    for r in grid:
        val = _safe_npv_for_scan(trimmed, r)
        if val is None:
            prev_r = None
            prev_val = None
            continue
        if abs(val) == 0.0:
            candidates.append(r)
        elif prev_r is not None and prev_val is not None and prev_val * val < 0.0:
            try:
                root = float(
                    optimize.brentq(
                        lambda x: _horner_npv(trimmed, x),
                        prev_r,
                        r,
                        xtol=1e-12,
                        rtol=1e-12,
                        maxiter=200,
                    )
                )
                candidates.append(root)
            except (ValueError, RuntimeError, OverflowError):
                pass
        prev_r = r
        prev_val = val

    roots = _deduplicate_roots(trimmed, candidates)

    # 3. Guarantee finding extreme single roots outside (-0.999999, 100.0) when sign_changes == 1
    if sign_changes == 1 and not roots:
        extreme_grid = [-1.0 + 10.0 ** (-k) for k in range(12, 5, -1)] + np.geomspace(
            100.0, 1e9, 100
        ).tolist()
        p_r: float | None = None
        p_v: float | None = None
        for r in sorted(set(extreme_grid)):
            v = _safe_npv_for_scan(trimmed, r)
            if v is None:
                p_r = None
                p_v = None
                continue
            if p_r is not None and p_v is not None and p_v * v <= 0.0:
                try:
                    root = float(
                        optimize.brentq(
                            lambda x: _horner_npv(trimmed, x),
                            p_r,
                            r,
                            xtol=1e-12,
                            rtol=1e-12,
                            maxiter=200,
                        )
                    )
                    candidates.append(root)
                except (ValueError, RuntimeError, OverflowError):
                    pass
            p_r = r
            p_v = v
        roots = _deduplicate_roots(trimmed, candidates)

    if not roots:
        if sign_changes == 1 or poly_uncertain:
            warning = (
                "No real IRR root could be verified within (-0.999999, +inf); "
                "numerical conditioning prevented confirming root existence—inspect the NPV "
                "profile."
            )
        else:
            warning = (
                f"Cash flows exhibit {sign_changes} sign changes, but the NPV polynomial has no "
                "real root in (-1, +inf); NPV never crosses zero."
            )
        return IrrAnalysisResult(
            irr=None,
            irr_status=IrrStatus.NO_REAL_ROOT,
            irr_roots=[],
            sign_changes_count=sign_changes,
            irr_warning=warning,
        )

    is_borrowing_stream = cfs[0] > 0.0 and sum(cfs[1:]) < 0.0

    if len(roots) > 1:
        formatted_roots = ", ".join(f"{r:.4%}" for r in roots)
        return IrrAnalysisResult(
            irr=None,
            irr_status=IrrStatus.MULTIPLE_ROOTS,
            irr_roots=roots,
            sign_changes_count=sign_changes,
            irr_warning=(
                f"Multiple real IRRs detected ({len(roots)} roots: {formatted_roots}) due to "
                f"{sign_changes} cash flow sign changes. Unique IRR is undefined; rely on NPV "
                "and MIRR."
            ),
        )

    unique_root = roots[0]
    if unique_root < 0.0:
        warning_msg = (
            f"Negative IRR ({unique_root:.4%}): total undiscounted inflows are below total "
            "outflows."
        )
        if is_borrowing_stream:
            warning_msg += (
                " Borrowing-type stream (positive Year 0 inflow): lower IRR indicates cheaper "
                "financing rather than poorer project performance."
            )
        return IrrAnalysisResult(
            irr=unique_root,
            irr_status=IrrStatus.NEGATIVE_IRR,
            irr_roots=roots,
            sign_changes_count=sign_changes,
            irr_warning=warning_msg,
        )

    borrowing_warning = (
        "Borrowing-type cash flow stream (positive Year 0 inflow followed by net outflows): "
        "accept when IRR < hurdle rate rather than IRR > hurdle rate."
        if is_borrowing_stream
        else None
    )
    return IrrAnalysisResult(
        irr=unique_root,
        irr_status=IrrStatus.SINGLE_ROOT,
        irr_roots=roots,
        sign_changes_count=sign_changes,
        irr_warning=borrowing_warning,
    )
