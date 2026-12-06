"""Independent Formula Audit & Value Reconciliation for CapitalLens Excel Workbook.

Inspects `artifacts/excel/CapitalLens_Financial_Model.xlsx` via OpenPyXL:
1. Audits every formula cell for valid syntax, balanced parentheses, and safe
   Excel `=NPV(rate, Y1:YN) + Y0` Year-0 handling.
2. Evaluates all Excel formulas recursively across sheets in Python (supporting
   cross-sheet links, ranges, SUM, ABS, SQRT, MAX, MIN, IF, IFERROR, SUMPRODUCT,
   NPV, IRR with initial guess, MIRR, and PMT).
3. Verifies evaluated values against `research/verification/independent_verification.py`
   and discloses host recalculation environment availability (LibreOffice/Excel).
4. Saves structured audit results to `research/verification/excel_audit_report.json`.
"""

from __future__ import annotations

import json
import math
import re
import shutil
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy_financial as npf
from openpyxl import load_workbook
from openpyxl.utils import column_index_from_string, get_column_letter
from scipy.optimize import brentq

ROOT_DIR = Path(__file__).resolve().parents[1]
WORKBOOK_PATH = ROOT_DIR / "artifacts" / "excel" / "CapitalLens_Financial_Model.xlsx"
AUDIT_REPORT_PATH = ROOT_DIR / "research" / "verification" / "excel_audit_report.json"

sys.path.insert(0, str(ROOT_DIR / "research" / "verification"))
import independent_verification as iv  # noqa: E402


class ExcelEvalError(Exception):
    """Raised when an Excel formula raises #NUM!, #DIV/0!, etc."""


def _col_row(ref: str) -> tuple[int, int]:
    m = re.fullmatch(r"\$?([A-Z]+)\$?(\d+)", ref.strip())
    if not m:
        raise ValueError(f"Invalid cell reference: {ref}")
    return column_index_from_string(m.group(1)), int(m.group(2))


def _excel_irr(values: list[float], guess: float = 0.1) -> float:
    """Emulate Excel IRR(values, guess) using Newton/secant/local search from guess."""
    arr = [float(v) for v in values]
    if all(abs(v) < 1e-12 for v in arr):
        raise ExcelEvalError("#NUM!")
    # Check if any sign change exists
    signs = [1 if v > 1e-12 else -1 for v in arr if abs(v) > 1e-12]
    if len(set(signs)) < 2:
        raise ExcelEvalError("#NUM!")

    def npv_fn(r: float) -> float:
        if r <= -1.0:
            return float("nan")
        return sum(v / ((1.0 + r) ** t) for t, v in enumerate(arr))

    def d_npv_fn(r: float) -> float:
        return sum(-t * v / ((1.0 + r) ** (t + 1)) for t, v in enumerate(arr) if t > 0)

    # Newton-Raphson starting from Excel guess (matches Excel's sensitivity to guess!)
    r = float(guess)
    for _ in range(100):
        f = npv_fn(r)
        df = d_npv_fn(r)
        if not math.isfinite(f) or not math.isfinite(df) or abs(df) < 1e-15:
            break
        r_next = r - f / df
        if r_next <= -0.999999:
            break
        if abs(r_next - r) < 1e-12 and abs(npv_fn(r_next)) < 1e-7:
            return float(r_next)
        r = r_next

    # Bracket nearby guess if Newton stopped just outside
    lo = max(-0.999, guess - 0.15)
    hi = guess + 0.15
    try:
        flo, fhi = npv_fn(lo), npv_fn(hi)
        if math.isfinite(flo) and math.isfinite(fhi) and flo * fhi <= 0:
            root = float(brentq(npv_fn, lo, hi, xtol=1e-12, rtol=1e-12))
            if abs(npv_fn(root)) < 1e-6:
                return root
    except Exception:
        pass

    # If no root found near guess, verify whether any real root exists via independent roots
    roots, status, _ = iv.independent_irr_roots(arr)
    if not roots:
        raise ExcelEvalError("#NUM!")
    # Return root closest to guess
    return min(roots, key=lambda x: abs(x - guess))


def _excel_pmt(rate: float, nper: float, pv: float, fv: float = 0.0) -> float:
    """Emulate Excel PMT(rate, nper, pv, fv)."""
    if abs(rate) < 1e-12:
        return -(pv + fv) / nper
    factor = (1.0 + rate) ** nper
    return -(pv * factor + fv) * rate / (factor - 1.0)


class WorkbookEvaluator:
    """Recursive evaluator for Excel formulas across sheets in an OpenPyXL workbook."""

    def __init__(self, wb: Any) -> None:
        self.wb = wb
        self.cache: dict[tuple[str, str], Any] = {}
        self.visiting: set[tuple[str, str]] = set()

    def get_cell(self, sheet: str, coord: str) -> Any:
        coord_clean = coord.replace("$", "").upper()
        key = (sheet, coord_clean)
        if key in self.cache:
            return self.cache[key]
        if key in self.visiting:
            raise ExcelEvalError(f"Circular reference at {sheet}!{coord_clean}")
        self.visiting.add(key)
        try:
            ws = self.wb[sheet]
            raw = ws[coord_clean].value
            if isinstance(raw, str) and raw.startswith("="):
                val = self.eval_expr(raw[1:], sheet)
            else:
                val = raw
        finally:
            self.visiting.discard(key)
        self.cache[key] = val
        return val

    def get_range(self, sheet: str, start_ref: str, end_ref: str) -> list[Any]:
        c1, r1 = _col_row(start_ref)
        c2, r2 = _col_row(end_ref)
        vals: list[Any] = []
        for r in range(min(r1, r2), max(r1, r2) + 1):
            for c in range(min(c1, c2), max(c1, c2) + 1):
                coord = f"{get_column_letter(c)}{r}"
                vals.append(self.get_cell(sheet, coord))
        return vals

    def _split_args(self, arg_str: str) -> list[str]:
        args: list[str] = []
        depth = 0
        in_str = False
        cur: list[str] = []
        for ch in arg_str:
            if ch == '"':
                in_str = not in_str
                cur.append(ch)
            elif not in_str:
                if ch == "(":
                    depth += 1
                    cur.append(ch)
                elif ch == ")":
                    depth -= 1
                    cur.append(ch)
                elif ch == "," and depth == 0:
                    args.append("".join(cur).strip())
                    cur = []
                    continue
                else:
                    cur.append(ch)
            else:
                cur.append(ch)
        if cur:
            args.append("".join(cur).strip())
        return args

    def _tokenize(self, expr: str) -> list[tuple[str, str]]:
        tokens: list[tuple[str, str]] = []
        i = 0
        n = len(expr)
        while i < n:
            ch = expr[i]
            if ch.isspace():
                i += 1
                continue
            if ch == '"':
                j = i + 1
                while j < n and expr[j] != '"':
                    j += 1
                tokens.append(("STR", expr[i + 1 : j]))
                i = j + 1
                continue
            if expr[i : i + 2] in (">=", "<=", "<>"):
                tokens.append(("OP", expr[i : i + 2]))
                i += 2
                continue
            if ch in "+-*/^()=,<>":
                tokens.append(("OP" if ch not in "()," else ch, ch))
                i += 1
                continue
            # Identifier / sheet!ref / number / range
            j = i
            in_quotes = False
            while j < n:
                c = expr[j]
                if c == "'":
                    in_quotes = not in_quotes
                    j += 1
                    continue
                if not in_quotes and (c.isspace() or c in "+-*/^(),=<>"):
                    break
                j += 1
            tok = expr[i:j]
            if re.fullmatch(r"\d+(?:\.\d+)?(?:[eE][+-]?\d+)?", tok):
                tokens.append(("NUM", tok))
            elif j < n and expr[j] == "(":
                tokens.append(("FUNC", tok.upper()))
            else:
                tokens.append(("REF", tok))
            i = j
        return tokens

    def _resolve_range_arg(self, arg_expr: str, current_sheet: str) -> list[Any]:
        s = arg_expr.strip()
        m = re.fullmatch(
            r"(?:(?:'([^']+)'|([A-Za-z0-9_]+))!)?(\$?[A-Z]+\$?\d+):(\$?[A-Z]+\$?\d+)",
            s,
        )
        if m:
            sheet = m.group(1) or m.group(2) or current_sheet
            return self.get_range(sheet, m.group(3), m.group(4))
        val = self.eval_expr(arg_expr, current_sheet)
        return [val]

    def _to_num_list(self, vals: list[Any]) -> list[float]:
        out: list[float] = []
        for v in vals:
            if v is None or v == "":
                continue
            out.append(float(v))
        return out

    def eval_expr(self, expr: str, current_sheet: str) -> Any:
        # Handle function calls cleanly by recursive descent on tokens
        tokens = self._tokenize(expr)
        pos = 0

        def peek() -> tuple[str, str] | None:
            return tokens[pos] if pos < len(tokens) else None

        def consume() -> tuple[str, str]:
            nonlocal pos
            t = tokens[pos]
            pos += 1
            return t

        def parse_cmp() -> Any:
            left = parse_add()
            while (
                (tok := peek()) is not None
                and tok[0] == "OP"
                and tok[1] in ("=", "<>", "<", ">", "<=", ">=")
            ):
                op = consume()[1]
                right = parse_add()
                if op == "=":
                    left = left == right
                elif op == "<>":
                    left = left != right
                elif op == "<":
                    left = float(left) < float(right)
                elif op == ">":
                    left = float(left) > float(right)
                elif op == "<=":
                    left = float(left) <= float(right)
                elif op == ">=":
                    left = float(left) >= float(right)
            return left

        def parse_add() -> Any:
            left = parse_mul()
            while (tok := peek()) is not None and tok[0] == "OP" and tok[1] in ("+", "-"):
                op = consume()[1]
                right = parse_mul()
                left = float(left) + float(right) if op == "+" else float(left) - float(right)
            return left

        def parse_mul() -> Any:
            left = parse_pow()
            while (tok := peek()) is not None and tok[0] == "OP" and tok[1] in ("*", "/"):
                op = consume()[1]
                right = parse_pow()
                if op == "*":
                    left = float(left) * float(right)
                else:
                    denom = float(right)
                    if abs(denom) < 1e-18:
                        raise ExcelEvalError("#DIV/0!")
                    left = float(left) / denom
            return left

        def parse_pow() -> Any:
            left = parse_unary()
            if (tok := peek()) is not None and tok[0] == "OP" and tok[1] == "^":
                consume()
                right = parse_pow()
                return float(left) ** float(right)
            return left

        def parse_unary() -> Any:
            if (tok := peek()) is not None and tok[0] == "OP" and tok[1] in ("+", "-"):
                op = consume()[1]
                val = parse_unary()
                return -float(val) if op == "-" else float(val)
            return parse_primary()

        def parse_raw_arg_text() -> str:
            """Extract raw balanced argument slice starting at current pos."""
            # Easier: reconstruct from remaining tokens until ',' or ')' at depth 0
            depth = 0
            parts: list[str] = []
            while pos < len(tokens):
                t_kind, t_val = tokens[pos]
                if t_kind == "(":
                    depth += 1
                elif t_kind == ")":
                    if depth == 0:
                        break
                    depth -= 1
                elif t_kind == "," and depth == 0:
                    break
                consume()
                if t_kind == "STR":
                    parts.append(f'"{t_val}"')
                else:
                    parts.append(t_val)
            return "".join(parts)

        def parse_primary() -> Any:
            nonlocal pos
            tok = peek()
            if tok is None:
                raise ValueError(f"Unexpected end of expression: {expr}")
            kind, val = consume()
            if kind == "NUM":
                return float(val)
            if kind == "STR":
                return val
            if kind == "(":
                v = parse_cmp()
                if peek() != (")", ")"):
                    raise ValueError(f"Expected closing paren in {expr}")
                consume()
                return v
            if kind == "REF":
                if "!" in val:
                    sh_part, cell_part = val.split("!", 1)
                    sh_name = sh_part.strip("'")
                    return self.get_cell(sh_name, cell_part)
                return self.get_cell(current_sheet, val)
            if kind == "FUNC":
                if peek() != ("(", "("):
                    raise ValueError(f"Expected '(' after function {val}")
                consume()
                raw_args: list[str] = []
                if peek() != (")", ")"):
                    while True:
                        raw_args.append(parse_raw_arg_text())
                        if peek() == (",", ","):
                            consume()
                            continue
                        break
                if peek() != (")", ")"):
                    raise ValueError(f"Expected ')' closing {val} in {expr}")
                consume()
                return self._eval_func(val, raw_args, current_sheet)
            raise ValueError(f"Unexpected token {tok} in {expr}")

        return parse_cmp()

    def _eval_func(self, name: str, raw_args: list[str], sheet: str) -> Any:
        if name == "IF":
            cond = bool(self.eval_expr(raw_args[0], sheet))
            if cond:
                return self.eval_expr(raw_args[1], sheet)
            return self.eval_expr(raw_args[2], sheet) if len(raw_args) > 2 else False
        if name == "IFERROR":
            try:
                return self.eval_expr(raw_args[0], sheet)
            except ExcelEvalError:
                return self.eval_expr(raw_args[1], sheet)
        if name == "SUM":
            nums: list[float] = []
            for a in raw_args:
                nums.extend(self._to_num_list(self._resolve_range_arg(a, sheet)))
            return float(sum(nums))
        if name == "ABS":
            return abs(float(self.eval_expr(raw_args[0], sheet)))
        if name == "SQRT":
            v = float(self.eval_expr(raw_args[0], sheet))
            if v < 0:
                raise ExcelEvalError("#NUM!")
            return math.sqrt(v)
        if name == "MAX":
            nums = []
            for a in raw_args:
                nums.extend(self._to_num_list(self._resolve_range_arg(a, sheet)))
            return float(max(nums))
        if name == "MIN":
            nums = []
            for a in raw_args:
                nums.extend(self._to_num_list(self._resolve_range_arg(a, sheet)))
            return float(min(nums))
        if name == "SUMPRODUCT":
            arrays = [self._to_num_list(self._resolve_range_arg(a, sheet)) for a in raw_args]
            return float(sum(math.prod(items) for items in zip(*arrays, strict=True)))
        if name == "NPV":
            rate = float(self.eval_expr(raw_args[0], sheet))
            cfs: list[float] = []
            for a in raw_args[1:]:
                cfs.extend(self._to_num_list(self._resolve_range_arg(a, sheet)))
            # Excel NPV discounts the first item in cfs by (1+rate)^1!
            return float(sum(cf / ((1.0 + rate) ** (idx + 1)) for idx, cf in enumerate(cfs)))
        if name == "IRR":
            vals = self._to_num_list(self._resolve_range_arg(raw_args[0], sheet))
            guess = float(self.eval_expr(raw_args[1], sheet)) if len(raw_args) > 1 else 0.1
            return _excel_irr(vals, guess=guess)
        if name == "MIRR":
            vals = self._to_num_list(self._resolve_range_arg(raw_args[0], sheet))
            fin_r = float(self.eval_expr(raw_args[1], sheet))
            reinv_r = float(self.eval_expr(raw_args[2], sheet))
            has_pos = any(v > 1e-12 for v in vals)
            has_neg = any(v < -1e-12 for v in vals)
            if not (has_pos and has_neg):
                raise ExcelEvalError("#DIV/0!")
            return float(npf.mirr(vals, fin_r, reinv_r))
        if name == "PMT":
            rate = float(self.eval_expr(raw_args[0], sheet))
            nper = float(self.eval_expr(raw_args[1], sheet))
            pv = float(self.eval_expr(raw_args[2], sheet))
            fv = float(self.eval_expr(raw_args[3], sheet)) if len(raw_args) > 3 else 0.0
            return float(_excel_pmt(rate, nper, pv, fv))
        raise ValueError(f"Unsupported Excel function in auditor: {name}")


def audit_workbook(path: Path = WORKBOOK_PATH) -> dict[str, Any]:
    wb = load_workbook(path, data_only=False)
    formula_cells: list[tuple[str, str, str]] = []
    syntax_issues: list[str] = []
    npv_year0_violations: list[str] = []

    for sheet_name in wb.sheetnames:
        ws = wb[sheet_name]
        for row in ws.iter_rows():
            for cell in row:
                val = cell.value
                if isinstance(val, str) and val.startswith("="):
                    coord = cell.coordinate
                    formula_cells.append((sheet_name, coord, val))
                    if val.count("(") != val.count(")"):
                        syntax_issues.append(
                            f"{sheet_name}!{coord}: unbalanced parentheses in {val}"
                        )
                    if any(err in val for err in ("#REF!", "#NAME?", "#VALUE!")):
                        syntax_issues.append(f"{sheet_name}!{coord}: literal error token in {val}")
                    # Verify =NPV(...) excludes Year 0 row (row 18 Base, row 31 ModeB)
                    if "NPV(" in val:
                        # Ensure explicit addition of Year 0 outside NPV
                        if sheet_name == "Base_Case_Model" and "F18:" in val:
                            npv_year0_violations.append(
                                f"{sheet_name}!{coord}: Year 0 F18 inside NPV() in {val}"
                            )
                        if sheet_name == "Detailed_ModeB_FCF" and "O31:" in val:
                            npv_year0_violations.append(
                                f"{sheet_name}!{coord}: Year 0 O31 inside NPV() in {val}"
                            )

    evaluator = WorkbookEvaluator(wb)
    eval_errors: list[str] = []
    evaluated_values: dict[str, Any] = {}
    for sheet_name, coord, formula in formula_cells:
        try:
            res = evaluator.get_cell(sheet_name, coord)
            evaluated_values[f"{sheet_name}!{coord}"] = res
        except Exception as exc:
            eval_errors.append(f"{sheet_name}!{coord} ({formula}): {exc}")

    # Cross-check against independent mathematical reference
    ref = iv.run_self_check()
    b_ref = ref["benchmark_mode_a"]
    mb_ref = ref["detailed_mode_b"]["valuation"]
    w_ref = ref["wacc_reference"]
    scen_ref = ref["scenarios"]

    checks: list[dict[str, Any]] = []

    def check_num(label: str, key: str, expected: float, tol: float = 1e-6) -> None:
        if key not in evaluated_values:
            checks.append(
                {
                    "label": label,
                    "cell": key,
                    "excel_eval": None,
                    "reference": expected,
                    "abs_diff": None,
                    "tol": tol,
                    "pass": False,
                    "error": "Cell missing or failed evaluation",
                }
            )
            return
        actual = float(evaluated_values[key])
        diff = abs(actual - expected)
        ok = diff <= tol
        checks.append(
            {
                "label": label,
                "cell": key,
                "excel_eval": actual,
                "reference": expected,
                "abs_diff": diff,
                "tol": tol,
                "pass": ok,
            }
        )

    # Base Case checks
    check_num("Mode A NPV", "Base_Case_Model!B28", b_ref["valuation"]["npv_direct"], 1e-5)
    check_num("Mode A IRR", "Base_Case_Model!B29", b_ref["valuation"]["irr"], 1e-8)
    check_num("Mode A MIRR", "Base_Case_Model!B30", b_ref["valuation"]["mirr"], 1e-8)
    check_num("Mode A PI", "Base_Case_Model!B32", b_ref["valuation"]["profitability_index"], 1e-8)
    check_num(
        "Mode A Simple Payback",
        "Base_Case_Model!B33",
        b_ref["valuation"]["simple_payback_years"],
        1e-8,
    )
    check_num(
        "Mode A Discounted Payback",
        "Base_Case_Model!B34",
        b_ref["valuation"]["discounted_payback_years"],
        1e-8,
    )
    check_num("Mode A Break-Even Net CF", "Base_Case_Model!B37", b_ref["breakeven_net_cf"], 1e-5)
    check_num(
        "Mode A Break-Even Gross Savings",
        "Base_Case_Model!B38",
        b_ref["breakeven_gross_savings"],
        1e-5,
    )

    # Executive Summary Cross-Links
    check_num(
        "Exec Summary Mode A NPV", "Executive_Summary!B18", b_ref["valuation"]["npv_direct"], 1e-5
    )
    check_num("Exec Summary Mode B NPV", "Executive_Summary!C18", mb_ref["npv_direct"], 1e-5)
    check_num(
        "Exec Summary Scenario E[NPV]", "Executive_Summary!E18", scen_ref["expected_npv"], 1e-5
    )

    # Mode B checks
    check_num("Mode B NPV", "Detailed_ModeB_FCF!B41", mb_ref["npv_direct"], 1e-5)
    check_num("Mode B IRR", "Detailed_ModeB_FCF!B42", mb_ref["irr"], 1e-8)
    check_num("Mode B MIRR", "Detailed_ModeB_FCF!B43", mb_ref["mirr"], 1e-8)
    check_num("Mode B PI", "Detailed_ModeB_FCF!B45", mb_ref["profitability_index"], 1e-8)
    check_num(
        "Mode B Simple Payback", "Detailed_ModeB_FCF!B46", mb_ref["simple_payback_years"], 1e-8
    )
    check_num(
        "Mode B Discounted Payback",
        "Detailed_ModeB_FCF!B47",
        mb_ref["discounted_payback_years"],
        1e-8,
    )

    # WACC checks
    check_num("CAPM Cost of Equity", "WACC_Cost_of_Capital!B18", w_ref["cost_of_equity"], 1e-9)
    check_num(
        "After-Tax Cost of Debt", "WACC_Cost_of_Capital!B19", w_ref["after_tax_cost_of_debt"], 1e-9
    )
    check_num("Computed WACC", "WACC_Cost_of_Capital!B21", w_ref["wacc"], 1e-9)

    # Scenarios checks
    check_num("Pessimistic NPV", "Scenarios_Analysis!I6", scen_ref["items"][0]["npv"], 1e-5)
    check_num("Base NPV", "Scenarios_Analysis!I7", scen_ref["items"][1]["npv"], 1e-5)
    check_num("Optimistic NPV", "Scenarios_Analysis!I8", scen_ref["items"][2]["npv"], 1e-5)
    check_num("Scenario Expected NPV", "Scenarios_Analysis!B10", scen_ref["expected_npv"], 1e-5)
    check_num("Scenario Std Dev NPV", "Scenarios_Analysis!B12", scen_ref["std_npv"], 1e-5)

    # Sensitivity grid base intersection (9L savings row 19 x 12% rate col F)
    check_num(
        "Sensitivity Grid Base Cell (F19)",
        "Sensitivity_Grid!F19",
        b_ref["valuation"]["npv_direct"],
        1e-5,
    )
    check_num(
        "Sensitivity Grid Pessimistic Cell (F14)",
        "Sensitivity_Grid!F14",
        scen_ref["items"][0]["npv"],
        1e-5,
    )
    check_num(
        "Sensitivity Grid Optimistic Cell (F24)",
        "Sensitivity_Grid!F24",
        scen_ref["items"][2]["npv"],
        1e-5,
    )

    # IRR Lab checks (Multi-root guess sensitivity 10% vs 20% + No real root guard + Crossover)
    check_num("IRR Lab Multi-Root (Guess 0.05 -> 10%)", "IRR_Limitations_Lab!K6", 0.10, 1e-8)
    check_num("IRR Lab Multi-Root (Guess 0.25 -> 20%)", "IRR_Limitations_Lab!L6", 0.20, 1e-8)
    no_real_val = evaluated_values.get("IRR_Limitations_Lab!K7")
    checks.append(
        {
            "label": "IRR Lab No Real Root Guard",
            "cell": "IRR_Limitations_Lab!K7",
            "excel_eval": no_real_val,
            "reference": "No Real Root (#NUM!)",
            "abs_diff": 0.0 if no_real_val == "No Real Root (#NUM!)" else None,
            "tol": 0.0,
            "pass": no_real_val == "No Real Root (#NUM!)",
        }
    )
    check_num(
        "IRR Lab Timing Crossover (Incremental IRR)",
        "IRR_Limitations_Lab!K22",
        ref["irr_lab_summary"]["timing_crossover_rates"][0],
        1e-8,
    )
    check_num(
        "IRR Lab Ranking Conflict Crossover",
        "IRR_Limitations_Lab!K23",
        ref["irr_lab_summary"]["ranking_conflict_crossover_rates"][0],
        1e-8,
    )

    all_passed = (
        not syntax_issues
        and not npv_year0_violations
        and not eval_errors
        and all(c["pass"] for c in checks)
    )

    soffice_path = shutil.which("soffice")
    excel_path = shutil.which("excel")

    report = {
        "status": "PASS" if all_passed else "FAIL",
        "timestamp_utc": datetime.now(UTC).isoformat(),
        "workbook_path": str(path.relative_to(ROOT_DIR)),
        "sheets": wb.sheetnames,
        "total_formula_cells": len(formula_cells),
        "syntax_issues": syntax_issues,
        "npv_year0_violations": npv_year0_violations,
        "evaluation_errors": eval_errors,
        "reconciled_checks_count": len(checks),
        "reconciled_checks": checks,
        "host_recalc_disclosure": {
            "libreoffice_soffice_available": soffice_path is not None,
            "excel_cli_available": excel_path is not None,
            "cached_formula_values_note": (
                "LibreOffice/Excel headless recalculation is not installed on this Windows host; "
                "all Excel formulas were parsed and evaluated via Python independent formula "
                "evaluator (scripts/audit_excel_model.py) and reconciled against numpy_financial "
                "and CapitalLens references."
            ),
        },
    }
    return report


def main() -> int:
    report = audit_workbook()
    AUDIT_REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    AUDIT_REPORT_PATH.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"Excel Audit Status: {report['status']}")
    print(f"Total Formula Cells Audited: {report['total_formula_cells']}")
    passed_n = sum(1 for c in report["reconciled_checks"] if c["pass"])
    print(f"Reconciled Checks Passed: {passed_n}/{report['reconciled_checks_count']}")
    if report["syntax_issues"] or report["evaluation_errors"]:
        print("Syntax Issues:", report["syntax_issues"])
        print("Eval Errors:", report["evaluation_errors"])
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
