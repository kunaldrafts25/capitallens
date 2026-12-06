# Software Requirements Specification (SRS) — CapitalLens

**System**: CapitalLens v0.1.0  
**Contract Baseline**: `documentation/architecture/API_AND_DOMAIN_CONTRACTS.md` (v1.1.0)  
**Backend Stack**: Python 3.13, FastAPI 0.165.2, Pydantic v2 (`2.14.4`), SQLAlchemy 2 (`2.1.10`), Alembic (`1.20.1`), NumPy/SciPy/numpy-financial, OpenPyXL, ReportLab  
**Frontend Stack**: React 19, TypeScript (`strict: true`), Vite 8, Tailwind CSS 4, TanStack Query 5, React Hook Form + Zod, Recharts 3

---

## 1. System Scope & Operating Environment

CapitalLens operates as a local-first or containerized web application backed by SQLite (`sqlite:///./capitallens.db`, with `PRAGMA foreign_keys=ON` and PostgreSQL compatibility via SQLAlchemy 2). All backend financial domain logic (`app/finance/`) and stochastic simulation logic (`app/simulation/`) are strictly decoupled from web framework and ORM layers using Python `dataclasses`.

---

## 2. Functional Requirements

### FR-01: Project Lifecycle & Benchmark Seeding
- **FR-01.1**: System shall automatically execute Alembic migrations (`alembic upgrade head`) and idempotently seed 3 hypothetical projects (`BENCH-SIMPLIFIED`, `BENCH-MODE-B`, `BENCH-ALT-CLOUD`) when the database is empty on startup.
- **FR-01.2**: `BENCH-SIMPLIFIED` shall have `is_locked = true` and reject `DELETE /api/v1/projects/{id}` with HTTP `409` (`PROJECT_LOCKED`).
- **FR-01.3**: `POST /api/v1/projects/seed-benchmark` shall restore/upsert the 3 canonical hypothetical projects without deleting user-created projects.
- **FR-01.4**: System shall support project creation, partial updates (`PATCH`), cloning (`POST /{id}/clone`, copying WACC & scenarios), search/category filtering, and pagination (`skip`, `limit`).

### FR-02: Cash Flow Modeling (`app/finance/cash_flows.py`)
- **FR-02.1**: Every project evaluation shall generate an explicit `Year 0 .. Year N` schedule (`horizon_years` $\in [1, 50]$ in API schema; domain permits $1..100$).
- **FR-02.2**: Mode A Direct (`mode_a_direct`) shall compute $NCF_t = \text{GrossBenefit}_t - \text{Opex}_t - \text{CapEx}_t - \Delta WC_t + \text{Terminal}_t + \text{OneOff}_t$ with zero tax, depreciation, escalation, or automatic NWC; if `direct_net_cash_flow` override is supplied for period $t$, it shall replace $NCF_t$ directly.
- **FR-02.3**: Mode B Detailed FCF (`mode_b_detailed_fcf`) shall model:
  - Informational Year 0 breakdown (`software_license_cost`, `infrastructure_cost`, `implementation_cost`, `training_cost`) with non-double-counting divergence warning if positive sum $\ne$ `initial_outlay`.
  - Cash-realizable benefit scaling (`savings_realization_pct`), `additional_annual_revenue`, and `implementation_delay_months` $\in [0, 24]$ proration.
  - Straight-line and WDV depreciation on `depreciable_base` plus mid-cycle `replacement_capex_amount` in `replacement_capex_year`.
  - Corporate tax (`tax_rate` $\in [0, 1]$) floored at zero unless `allow_negative_tax_shield = true`.
  - Net Working Capital (`initial_working_capital` + `working_capital_pct_of_savings` $\times$ `gross_benefit`) and optional end-of-horizon release (`recover_working_capital_at_end`).
  - Terminal value after capital gain/loss tax adjustment against ending book value.
  - Nominal escalation vs. real constant-price Fisher discounting.

### FR-03: Capital Budgeting Valuation & IRR Safety (`app/finance/irr.py`, `valuation.py`)
- **FR-03.1**: Reject discount rates $\le -1.0$ (`-100%`).
- **FR-03.2**: Compute NPV via Horner evaluation of $d = 1/(1+r)$ (`Year 0` undiscounted).
- **FR-03.3**: Detect and classify IRR into `all_zero`, `no_real_root`, `multiple_roots` (`irr = null`, sorted `irr_roots` exposed), `negative_irr`, or `single_root` using companion-matrix `numpy.roots` plus dense multi-scale bracket scanning across $(-0.999999, 100.0)$ and `scipy.optimize.brentq` root verification.
- **FR-03.4**: Compute MIRR (`finance_rate`, `reinvestment_rate`), Simple & Discounted Payback (returning `null` if unrecovered and warning on subsequent negative CF reversals), Profitability Index, Total ROI, Annualized ROI, and NPV profile coordinates including exact detected IRR roots.

### FR-04: Cost of Capital (CAPM + WACC) (`app/finance/wacc.py`)
- **FR-04.1**: Compute $K_e = R_f + \beta \cdot ERP + \text{Size/Specific Premium}$ and $K_{d,\text{after-tax}} = K_d(1 - T)$.
- **FR-04.2**: Support explicit weights ($w_e + w_d = 1.0$) or positive market-value weights ($MVE, MVD$), plus `project_risk_adjustment`.
- **FR-04.3**: `PUT /api/v1/projects/{id}/wacc` with `apply_as_hurdle_rate = true` shall update project `discount_rate` and recompute valuation snapshots.

### FR-05: Scenario, Sensitivity & Break-Even Analysis (`scenarios.py`, `sensitivity.py`)
- **FR-05.1**: Evaluate weighted scenarios (`Pessimistic`, `Base`, `Optimistic`, plus custom) and output `expected_npv`, `npv_std_dev`, `npv_coefficient_of_variation`, and `probability_sum`.
- **FR-05.2**: Rank 1-way Tornado variables descending by `swing_abs` (default $\pm 20\%$).
- **FR-05.3**: Compute 2-way `npv_matrix` and `irr_matrix` for any two distinct `SensitivityVariableKey` variables (`2..25` grid points per axis).
- **FR-05.4**: Solve exact $\text{NPV}=0$ break-even values across all 5 drivers (`annual_gross_savings`, `initial_outlay`, `annual_operating_cost`, `discount_rate`, `savings_realization_pct`).

### FR-06: Monte Carlo Risk Simulation (`app/simulation/monte_carlo.py`)
- **FR-06.1**: Use explicit non-negative integer `seed` (default `42`) with `numpy.random.Generator(PCG64(seed))` for bit-identical repeatability across `100..50,000` iterations.
- **FR-06.2**: Support `uniform`, `triangular`, `normal` (optional bounds via truncated normal), and `lognormal` (target arithmetic mean/std) distributions across 7 variables.
- **FR-06.3**: Support optional $K \times K$ symmetric, unit-diagonal, positive semi-definite `correlation_matrix` via Gaussian copula Cholesky/eigen decomposition.
- **FR-06.4**: Output mean, median, std, min, max, `prob_npv_positive`, `prob_irr_above_hurdle`, `var_5_pct`, `cvar_5_pct`, `percentiles` (`p5..p95`), `histogram`, `cdf_curve`, `correlation_mode`, and conditional-probability disclaimer.

### FR-07: IRR Limitations Laboratory & Project Comparison (`irr_lab.py`, `project_service.py`)
- **FR-07.1**: Serve all 7 canonical IRR failure cases via `GET /api/v1/irr-lab/cases` and evaluate custom single or pairwise streams via `POST /api/v1/irr-lab/evaluate`.
- **FR-07.2**: Compare multiple projects via `POST /api/v1/projects/compare`, surfacing NPV vs. IRR ranking conflicts, incremental cash flows ($\text{Challenger} - \text{Base}$), and Fisher crossover rates.

### FR-08: Explainable Decision Engine & Multi-Format Exports
- **FR-08.1**: Evaluate 5 weighted criteria (`npv_value_creation` 35%, `return_vs_hurdle` 25%, `profitability_index` 15%, `payback_recovery` 15%, `downside_risk` 10%) under default or custom `DecisionPreferences` to issue `APPROVE`, `CONDITIONAL_APPROVE`, `FINANCIAL_BREAKEVEN`, `REJECT`, or `DEFER_FOR_REVIEW`.
- **FR-08.2**: Export finite-safe JSON dossier (`export/json`), formula-safe CSV (`export/csv`), editable formula-driven `.xlsx` (`export/excel`), and ReportLab PDF executive brief (`export/pdf`).

### FR-09: Secure Cash Flow Imports
- **FR-09.1**: Accept only `.csv` and `.xlsx` files $\le 2\text{ MB}$ (`2,097,152` bytes) and $\le 200$ data rows.
- **FR-09.2**: Reject binary null bytes in CSV, missing ZIP magic headers, ZIP bombs ($>20\text{ MB}$ uncompressed or $>500$ entries), `vbaProject.bin` macro workbooks, and formula-prefixed numeric cells (`=`, `+`, `@`, `\t`, `\r`). Neutralize formula-like text cells with a leading apostrophe `'`.

---

## 3. Data & Interface Requirements

- **Standard Error Envelope**: All `4xx` / `5xx` API responses return `{"error": {"code": string, "message": string, "details": [{"field"?: string, "reason": string}]}}`.
- **Audit Logging**: Every project create/update/clone/delete, cashflow import, benchmark seed, valuation recompute, WACC save, scenario update, Monte Carlo run, and decision evaluation is appended to `audit_logs`.
- **Frontend Decimal-Percent Translation**: UI forms accept user-friendly percentages (e.g., `12`) and convert via `percentInputToDecimal` / `decimalToPercentInput` before API calls.
