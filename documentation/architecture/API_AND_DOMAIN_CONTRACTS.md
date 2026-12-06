# CapitalLens — API & Domain Contracts

**Version**: `1.0.0` (Phase 1 Contract Baseline)  
**Product**: CapitalLens — *Intelligent Capital Budgeting and Investment Decision Support*  
**Academic Context**: MAHE MBA Finance (Sem 4, MBO649 Capstone Project, Track 2B), Student: Sweta Kumari  
**Base URL**: `/api/v1`

This document is the single source of truth shared by `backend/` (FastAPI + Pydantic v2 + SQLAlchemy 2), `frontend/` (React + TypeScript + Zod), `research/`, and `e2e/`. Any schema or unit change must update this document first.

---

## 1. Fundamental Unit & Formatting Conventions

### 1.1 Monetary Values
- **Internal & Wire Units**: Base currency units as `float` / JSON `number` (e.g., `2500000.0` for ₹25,00,000). Never store or transmit amounts pre-scaled in thousands, lakhs, or millions.
- **Default Currency**: `"INR"` (`₹`). Secondary display currencies (if added later in Settings) must still declare `currency: "INR" | "USD" | "EUR" | "GBP"`.
- **Sign Convention**:
  - Year 0 investment outlays in cash flow schedules are **negative** (`-2500000.0`).
  - Input field `initial_outlay` on project assumptions is stored as a **positive magnitude** (`2500000.0`) and converted to `-initial_outlay` at `period = 0`.
  - Negative INR currency display places the minus sign before the symbol: `-₹6,97,611.90`.
- **Indian Numbering Format**: Use `en-IN` grouping (`₹25,00,000.00`, `₹2,03,582.15`).

### 1.2 Rates, Ratios, and Percentages
- **Internal & Wire Units**: **Always decimals**!
  - `12%` hurdle rate → `0.12`
  - `15.238237%` IRR → `0.15238237`
  - `25%` tax rate → `0.25`
  - `50%` ROI → `0.50`
- **UI Input Rule**: UI percentage fields may render `12` with a `%` adornment, but must convert `value / 100` before API mutation and `value * 100` when hydrating from API responses.
- **Profitability Index (PI)**: Ratio `> 0` (not percentage):
  $$\text{PI} = \frac{\sum_{t=1}^{N} \frac{CF_t}{(1+r)^t}}{\left|CF_0\right|}$$
  For the canonical benchmark: `2703582.151759 / 2500000 = 1.08143286`. (`PI > 1.0` iff `NPV > 0` for positive Year 0 outlay).
- **ROI Metrics**:
  - `total_roi = (sum(CF_1..N) - abs(CF_0)) / abs(CF_0)` (decimal, e.g., `0.50`)
  - `annualized_roi = total_roi / horizon_years` (decimal, e.g., `0.10`)

### 1.3 Time & Payback
- `horizon_years`: integer `>= 1` (canonical default `5`).
- Cash flow array always contains `horizon_years + 1` rows indexed `period = 0, 1, ..., horizon_years`.
- `simple_payback_years` and `discounted_payback_years`: fractional years as `float | null`. Returns `null` if cumulative cash flow / cumulative PV never recovers the initial outlay within `horizon_years`.
- Note on Payback with Non-Conventional Flows: Simple and discounted payback record the **first** crossing to `>= 0` after initial outlay (or `null` if Year 0 is already positive / non-investing without recovery meaning).

### 1.4 Null / Non-Finite JSON Safety
- JSON responses **MUST NEVER** emit `NaN`, `Infinity`, or `-Infinity`.
- Undefined or non-convergent values (`irr` when `no_real_root` / `multiple_roots` / `all_zero`, `simple_payback_years` when unrecovered, `profitability_index` when outlay is `0`) MUST serialize as JSON `null`.

---

## 2. Canonical Simplified Benchmark Anchor (INR)

All engines, tests, seed records, research scripts, and Excel formulas must match these baseline numbers:

| Parameter / Metric | Value | Wire Representation |
|---|---|---|
| Case Label | Hypothetical Financial Services Organization — Pricing Operations Automation | `is_hypothetical: true` |
| Mode | Mode A Direct (excl. tax, depreciation, inflation, working capital) | `"mode_a_direct"` |
| Initial Outlay (`Year 0`) | ₹25,00,000 | `2500000.0` (`cf[0] = -2500000.0`) |
| Horizon | 5 years | `5` |
| Gross Savings / yr (`Year 1..5`) | ₹9,00,000 | `900000.0` |
| Operating Cost / yr (`Year 1..5`) | ₹1,50,000 | `150000.0` |
| Net Cash Flow / yr (`Year 1..5`) | ₹7,50,000 | `750000.0` |
| Residual Value (`Year 5`) | ₹0 | `0.0` |
| Discount / Hurdle Rate | 12.00% | `0.12` |
| **NPV** | **₹2,03,582.15** | `203582.151759` |
| **IRR** | **15.238237%** | `0.15238237` (`irr_status: "single_root"`) |
| **Simple Payback** | **3.333333 years** | `3.33333333` |
| **Profitability Index (PI)** | **1.08143286** | `1.08143286` |
| **Break-Even Gross Savings** | **₹8,43,524.33** | `843524.329853` |
| **Pessimistic Scenario** (`₹6,50,000` gross savings) | **NPV ≈ -₹6,97,611.90** | `-697611.898827` |
| **Base Scenario** (`₹9,00,000` gross savings) | **NPV ≈ ₹2,03,582.15** | `203582.151759` |
| **Optimistic Scenario** (`₹11,50,000` gross savings) | **NPV ≈ ₹11,04,776.20** | `1104776.202345` |

---

## 3. Domain Data Shapes (Pydantic v2 & TypeScript Contracts)

### 3.1 Enumerations
```ts
export type CurrencyCode = "INR" | "USD" | "EUR" | "GBP";
export type CashFlowMode = "mode_a_direct" | "mode_b_detailed_fcf";
export type DepreciationMethod = "straight_line" | "wdv";
export type IrrStatus =
  | "single_root"
  | "multiple_roots"
  | "no_real_root"
  | "all_zero"
  | "negative_irr";
export type DistributionType = "uniform" | "triangular" | "normal" | "lognormal";
export type DecisionVerdict =
  | "APPROVE"
  | "CONDITIONAL_APPROVE"
  | "REJECT"
  | "DEFER_FOR_REVIEW";
```

### 3.2 Project & Assumptions DTOs
```ts
export interface YearOverride {
  period: number; // 0..horizon_years
  gross_benefit?: number | null;
  operating_cost?: number | null;
  capex_outflow?: number | null;
  delta_working_capital?: number | null;
  one_off_adjustment?: number | null;
}

export interface ProjectAssumptions {
  mode: CashFlowMode;
  currency: CurrencyCode;
  horizon_years: number; // integer >= 1
  initial_outlay: number; // >= 0 (mapped to Year 0 capex_outflow)
  one_time_implementation_cost_y0: number; // >= 0
  discount_rate: number; // decimal, e.g. 0.12
  reinvestment_rate?: number | null; // defaults to discount_rate for MIRR
  finance_rate?: number | null; // defaults to discount_rate for MIRR

  // Mode A Direct parameters
  annual_gross_savings: number;
  annual_operating_cost: number;
  residual_value: number;

  // Mode B Detailed FCF parameters (ignored in Mode A)
  revenue_growth_rate: number; // decimal, default 0.0
  cost_inflation_rate: number; // decimal, default 0.0
  tax_rate: number; // decimal [0, 1], default 0.25
  depreciation_method: DepreciationMethod; // default "straight_line"
  depreciable_base?: number | null; // defaults to initial_outlay if null
  useful_life_years?: number | null; // defaults to horizon_years if null
  wdv_rate: number; // decimal (0, 1), used when depreciation_method === "wdv"
  working_capital_pct_of_savings: number; // decimal, e.g. 0.05; 0 in simplified case
  recover_working_capital_at_end: boolean; // default true
  annual_overrides: YearOverride[];
}

export interface ProjectCreate {
  name: string;
  code?: string | null;
  category: string;
  description: string;
  organization_label: string; // e.g. "Hypothetical Financial Services Organization"
  is_hypothetical: boolean; // default true
  is_benchmark: boolean; // default false
  tags: string[];
  assumptions: ProjectAssumptions;
}

export interface ProjectResponse extends ProjectCreate {
  id: string; // UUID string
  created_at: string; // ISO-8601 UTC
  updated_at: string; // ISO-8601 UTC
  latest_summary?: ValuationSummary | null;
}
```

### 3.3 Cash Flow Schedule Row (`Year 0..N`)
```ts
export interface CashFlowPeriodRow {
  period: number; // 0..horizon_years
  label: string; // "Year 0", "Year 1", ...
  gross_benefit: number;
  operating_cost: number;
  ebitda: number;
  depreciation: number;
  ebit: number;
  tax: number;
  nopat: number;
  capex_outflow: number; // positive number representing cash spent
  delta_working_capital: number; // +ve = cash outflow (NWC build), -ve = cash inflow (NWC release)
  terminal_value: number; // after-tax residual / salvage inflow
  net_cash_flow: number; // nopat + depreciation - capex_outflow - delta_working_capital + terminal_value (Mode A: gross_benefit - operating_cost - capex_outflow + terminal_value)
  discount_factor: number; // 1 / (1 + discount_rate)^period
  present_value: number; // net_cash_flow * discount_factor
  cumulative_cash_flow: number;
  cumulative_present_value: number;
}
```

### 3.4 Capital Budgeting Valuation Response
```ts
export interface NpvProfilePoint {
  rate: number; // decimal
  npv: number;
}

export interface ValuationSummary {
  discount_rate: number;
  npv: number;
  irr: number | null;
  irr_status: IrrStatus;
  mirr: number | null;
  profitability_index: number | null;
  simple_payback_years: number | null;
  discounted_payback_years: number | null;
  total_roi: number | null;
  annualized_roi: number | null;
}

export interface ValuationResult extends ValuationSummary {
  pv_of_inflows: number; // sum of PV of positive cash flows (or t >= 1 inflows)
  pv_of_outflows: number; // positive magnitude of PV of outflows (e.g. initial outlay)
  irr_roots: number[]; // all real roots in (-1, +inf) sorted ascending
  sign_changes_count: number;
  irr_warning: string | null;
  mirr_finance_rate: number;
  mirr_reinvestment_rate: number;
  npv_profile: NpvProfilePoint[];
  cash_flows: CashFlowPeriodRow[];
}
```

**IRR Policy**:
- When `sign_changes_count == 0` or no real root exists in `(-1.0, 100.0)`: `irr_status = "no_real_root"`, `irr = null`, `irr_roots = []`.
- When all cash flows are `0`: `irr_status = "all_zero"`, `irr = null`, `irr_roots = []`.
- When `len(irr_roots) > 1`: `irr_status = "multiple_roots"`, `irr = null` (so ambiguous IRR is never presented as unique truth), `irr_roots = [...]`, `irr_warning = "Multiple real IRRs detected..."`.
- When `len(irr_roots) == 1` and `irr_roots[0] < 0`: `irr_status = "negative_irr"`, `irr = irr_roots[0]`.
- When `len(irr_roots) == 1` and `irr_roots[0] >= 0`: `irr_status = "single_root"`, `irr = irr_roots[0]`.

### 3.5 Cost of Capital (CAPM + WACC) DTOs
```ts
export interface WaccInput {
  risk_free_rate: number; // decimal, e.g. 0.07
  beta: number; // dimensionless, e.g. 1.10
  equity_risk_premium: number; // decimal, e.g. 0.065
  size_or_specific_premium: number; // decimal, default 0.0
  pre_tax_cost_of_debt: number; // decimal, e.g. 0.09
  tax_rate: number; // decimal, e.g. 0.25
  equity_weight: number; // decimal [0, 1]
  debt_weight: number; // decimal [0, 1], equity_weight + debt_weight == 1.0
  market_value_equity?: number | null;
  market_value_debt?: number | null;
  project_risk_adjustment: number; // decimal, default 0.0
}

export interface WaccResult extends WaccInput {
  cost_of_equity: number; // Rf + beta * ERP + size_or_specific_premium
  after_tax_cost_of_debt: number; // pre_tax_cost_of_debt * (1 - tax_rate)
  wacc: number; // equity_weight * cost_of_equity + debt_weight * after_tax_cost_of_debt
  recommended_hurdle_rate: number; // wacc + project_risk_adjustment
}
```

### 3.6 Scenario Analysis DTOs
```ts
export interface ScenarioItemInput {
  name: string; // e.g. "Pessimistic", "Base", "Optimistic"
  probability: number; // decimal [0, 1]
  annual_gross_savings?: number | null;
  annual_operating_cost?: number | null;
  initial_outlay?: number | null;
  discount_rate?: number | null;
  residual_value?: number | null;
  horizon_years?: number | null;
}

export interface ScenarioItemResult extends ScenarioItemInput {
  id: string;
  valuation: ValuationSummary;
}

export interface ScenarioAnalysisResponse {
  project_id: string;
  scenarios: ScenarioItemResult[];
  expected_npv: number;
  npv_std_dev: number;
  npv_coefficient_of_variation: number | null;
  probability_sum: number;
}
```

### 3.7 Sensitivity & Break-Even DTOs
```ts
export type SensitivityVariableKey =
  | "annual_gross_savings"
  | "annual_operating_cost"
  | "initial_outlay"
  | "discount_rate"
  | "residual_value"
  | "horizon_years";

export interface TornadoItem {
  variable_key: SensitivityVariableKey;
  variable_label: string;
  base_input: number;
  low_input: number;
  high_input: number;
  low_npv: number;
  high_npv: number;
  base_npv: number;
  swing_abs: number;
}

export interface TwoWaySensitivityRequest {
  x_variable: SensitivityVariableKey;
  y_variable: SensitivityVariableKey;
  x_values: number[];
  y_values: number[];
}

export interface TwoWaySensitivityResponse {
  x_variable: SensitivityVariableKey;
  y_variable: SensitivityVariableKey;
  x_values: number[];
  y_values: number[];
  npv_matrix: number[][]; // shape [y_values.length][x_values.length]
  irr_matrix: (number | null)[][];
}

export interface BreakEvenItem {
  variable_key: SensitivityVariableKey;
  variable_label: string;
  base_value: number;
  break_even_value: number | null;
  margin_of_safety_pct: number | null; // decimal, e.g. (base - be)/base for inflows
  achieved: boolean;
  interpretation: string;
}
```

### 3.8 Monte Carlo Simulation DTOs
```ts
export interface DistributionSpec {
  variable_key:
    | "annual_gross_savings"
    | "annual_operating_cost"
    | "initial_outlay"
    | "discount_rate"
    | "residual_value";
  distribution: DistributionType;
  params: {
    min?: number;
    mode?: number;
    max?: number;
    mean?: number;
    std?: number;
  };
}

export interface MonteCarloRequest {
  iterations: number; // 100..50000 (standard presets: 1000, 5000, 10000)
  seed: number; // default 42
  bins: number; // default 30
  distributions: DistributionSpec[];
}

export interface MonteCarloResponse {
  project_id: string;
  iterations: number;
  seed: number;
  hurdle_rate: number;
  mean_npv: number;
  median_npv: number;
  std_npv: number;
  min_npv: number;
  max_npv: number;
  prob_npv_positive: number; // decimal [0, 1]
  prob_irr_above_hurdle: number; // decimal [0, 1]
  var_5_pct: number; // 5th percentile NPV
  cvar_5_pct: number; // mean of bottom 5% NPV realizations
  percentiles: {
    p5: number;
    p10: number;
    p25: number;
    p50: number;
    p75: number;
    p90: number;
    p95: number;
  };
  histogram: {
    bin_start: number;
    bin_end: number;
    count: number;
    density: number;
  }[];
  cdf_curve: {
    value: number;
    cumulative_prob: number;
  }[];
}
```

### 3.9 IRR Limitations Laboratory DTOs
```ts
export type IrrLabCaseId =
  | "scale_disparity"
  | "timing_crossover"
  | "multiple_roots"
  | "no_real_irr"
  | "reinvestment_assumption"
  | "borrowing_vs_investing"
  | "negative_and_zero_boundary";

export interface IrrLabOptionResult {
  label: string;
  cash_flows: number[];
  valuation: ValuationResult;
}

export interface IrrLabCaseResult {
  case_id: IrrLabCaseId;
  title: string;
  academic_concept: string;
  discount_rate: number;
  options: IrrLabOptionResult[];
  crossover_rate: number | null;
  naive_irr_choice: string;
  npv_recommended_choice: string;
  explanation: string;
}
```

### 3.10 Explainable Decision Engine DTOs
```ts
export interface DecisionCriterion {
  key: string;
  label: string;
  actual_display: string;
  threshold_display: string;
  passed: boolean;
  weight: number;
  score: number;
  rationale: string;
}

export interface DecisionRecommendation {
  project_id: string;
  verdict: DecisionVerdict;
  confidence_score: number; // 0..100
  headline: string;
  executive_rationale: string;
  criteria: DecisionCriterion[];
  key_risks: string[];
  recommended_actions: string[];
}
```

---

## 4. REST API Endpoints (`/api/v1`)

| Group | Method & Path | Purpose |
|---|---|---|
| Health | `GET /health` | Service & SQLite connectivity check |
| Projects | `GET /projects` | List all projects with latest valuation summaries |
| Projects | `POST /projects` | Create project and compute initial valuation |
| Projects | `GET /projects/{project_id}` | Fetch project details, assumptions, valuation |
| Projects | `PATCH /projects/{project_id}` | Update metadata or assumptions & recalculate |
| Projects | `DELETE /projects/{project_id}` | Delete non-locked project |
| Projects | `POST /projects/{project_id}/clone` | Clone project for side-by-side comparison |
| Projects | `POST /projects/seed-benchmark` | Ensure/restore canonical benchmark project |
| Valuation | `POST /valuation/evaluate` | Stateless preview valuation from `ProjectAssumptions` |
| Valuation | `POST /projects/{project_id}/evaluate` | Recompute & persist valuation snapshot |
| WACC | `POST /wacc/calculate` | Stateless CAPM & WACC calculator |
| WACC | `GET /projects/{project_id}/wacc` | Get project WACC config & calculation |
| WACC | `PUT /projects/{project_id}/wacc` | Save WACC & optionally apply as hurdle rate |
| Scenarios | `GET /projects/{project_id}/scenarios` | Fetch & evaluate project scenarios |
| Scenarios | `PUT /projects/{project_id}/scenarios` | Replace/update project scenarios & recalculate |
| Sensitivity | `POST /projects/{project_id}/sensitivity/tornado` | 1-variable tornado sensitivity (`±pct` or explicit bounds) |
| Sensitivity | `POST /projects/{project_id}/sensitivity/two-way` | 2-variable NPV/IRR heatmap matrix |
| Break-Even | `POST /projects/{project_id}/breakeven` | Exact root-solved NPV=0 break-even values |
| Monte Carlo | `POST /projects/{project_id}/monte-carlo` | Run seeded simulation (`1000/5000/10000`) & store summary |
| Monte Carlo | `GET /projects/{project_id}/monte-carlo/latest` | Retrieve most recent Monte Carlo run |
| IRR Lab | `GET /irr-lab/cases` | Evaluate all 7 canonical IRR limitation cases |
| IRR Lab | `POST /irr-lab/evaluate` | Evaluate custom cash flows in the IRR Laboratory |
| Compare | `POST /projects/compare` | Side-by-side multi-project comparison matrix |
| Decision | `GET /projects/{project_id}/decision` | Explainable verdict, scorecard, risks, actions |
| Research | `GET /research/summary` | Read verified research benchmark & metadata |
| Exports | `GET /projects/{project_id}/export/json` | Full structured JSON dossier download |
| Exports | `GET /projects/{project_id}/export/csv` | Cash flow & valuation summary CSV download |
| Exports | `GET /projects/{project_id}/export/excel` | Formula-driven `.xlsx` workbook download |
| Exports | `GET /projects/{project_id}/export/pdf` | ReportLab executive PDF decision brief download |

---

## 5. Standard Error Envelope

All `4xx` / `5xx` responses return:
```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Discount rate must be greater than -1.0 (-100%).",
    "details": [
      { "field": "assumptions.discount_rate", "reason": "Input should be greater than -1" }
    ]
  }
}
```
