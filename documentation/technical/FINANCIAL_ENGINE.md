# Financial & Simulation Engine Documentation — CapitalLens

**Packages**: `backend/app/finance/` and `backend/app/simulation/`  
**Design Invariant**: Pure Python dataclasses, NumPy, SciPy (`optimize.brentq`, `stats.norm`, `stats.truncnorm`); **zero FastAPI or SQLAlchemy dependencies**.

---

## 1. Module Architecture & Public API

| Module | Primary Dataclasses & Functions | Responsibility |
|---|---|---|
| `app/finance/types.py` | `DomainValidationError`, `ProjectAssumptions`, `YearOverride`, `CashFlowPeriodRow`, `CashFlowScheduleResult`, `ValuationResult`, `format_inr()`, finite validators | Core enums (`CurrencyCode`, `CashFlowMode`, `DepreciationMethod`, `PriceBasis`, `IrrStatus`, `DecisionVerdict`, `DecisionStatusLabel`) and Indian INR formatting (`en-IN` lakh/crore grouping) |
| `app/finance/cash_flows.py` | `validate_project_assumptions()`, `build_cash_flow_schedule()` | Generates `Year 0..N` cash flow table for Mode A Direct (`_build_mode_a_rows`) and Mode B Detailed FCF (`_build_mode_b_rows`) |
| `app/finance/irr.py` | `calculate_npv()`, `count_sign_changes()`, `analyze_irr()` | Horner-method NPV and exhaustive multi-root real IRR solver |
| `app/finance/valuation.py` | `calculate_mirr()`, `calculate_payback()`, `calculate_profitability_index()`, `build_npv_profile()`, `evaluate_cash_flows()`, `evaluate_project()` | Full valuation KPIs, payback reversal warnings, and NPV profile curve |
| `app/finance/wacc.py` | `WaccInput`, `WaccResult`, `calculate_wacc()` | CAPM Cost of Equity, after-tax debt cost, market/explicit capital weights, WACC, financing risk warnings |
| `app/finance/scenarios.py` | `ScenarioItemInput`, `ScenarioAnalysisResult`, `default_benchmark_scenarios()`, `analyze_scenarios()` | Probability-normalized scenario valuation, $E[\text{NPV}]$, $\sigma(\text{NPV})$, CV |
| `app/finance/sensitivity.py` | `tornado_sensitivity()`, `two_way_sensitivity()`, `calculate_breakeven()` | Ranked 1-way tornado (`±variation_pct`), 2-way NPV/IRR matrix, exact `brentq` root-solved break-even across 5 drivers |
| `app/finance/irr_lab.py` | `get_canonical_irr_lab_cases()`, `evaluate_custom_irr_lab()` | All 7 canonical IRR failure/limitation cases + custom stream & incremental `(B - A)` diagnostics |
| `app/finance/decision.py` | `DecisionPreferences`, `DecisionCriterion`, `DecisionRecommendation`, `evaluate_decision()` | Deterministic 5-criterion governance scorecard, contradiction detection, risks & actions |
| `app/simulation/monte_carlo.py` | `DistributionSpec`, `MonteCarloRequest`, `MonteCarloResult`, `run_monte_carlo()` | Vectorized `PCG64(seed)` simulation with independent or Gaussian-copula correlated sampling |

---

## 2. Mode A Direct vs. Mode B Detailed FCF Behavior

### 2.1 Mode A Direct (`mode_a_direct`)
- Designed for transparent, textbook capital budgeting benchmarks (e.g., `BENCH-SIMPLIFIED`).
- **Excludes**: taxes (`tax = 0`), depreciation (`depreciation = 0`), inflation escalation, and automatic NWC build/release.
- Supports `annual_overrides` including `direct_net_cash_flow` so non-conventional streams (multiple sign changes, zero rows, mid-life CapEx outflows) can be modeled directly.

### 2.2 Mode B Detailed FCF (`mode_b_detailed_fcf`)
- Models incremental **unlevered** Free Cash Flow (interest expense is intentionally excluded because financing cost is captured in the discount rate / WACC):
  1. **Year 0 CapEx Breakdown Guard**: Sums `software_license_cost + infrastructure_cost + implementation_cost + training_cost` for informational display; never double-counts on top of `initial_outlay`, and emits a warning if positive components diverge from `initial_outlay`.
  2. **Implementation Delay Proration**: `implementation_delay_months` ($0..24$) scales active operating benefit in year $t \ge 1$ by $\text{clip}(12t - d, 0, 12) / 12$, while recurring OpEx runs full-year (modeling AMC/cloud readiness costs).
  3. **Depreciation & Mid-Cycle Replacement**: Supports `straight_line` and `wdv` over `useful_life_years` on `depreciable_base` plus optional `replacement_capex_amount` in `replacement_capex_year` (depreciated over remaining horizon periods).
  4. **Conservative Tax Shield**: $\text{Tax}_t = \max(0, \text{EBIT}_t \cdot T)$ by default (`allow_negative_tax_shield = false`) so operating losses do not manufacture artificial tax refunds unless explicitly toggled.
  5. **Working Capital & Terminal Salvage**: Tracks cumulative NWC (`initial_working_capital + working_capital_pct_of_savings * gross_benefit_t`) and releases `-cumulative_nwc` at Year $N$ when `recover_working_capital_at_end = true`. Terminal value adjusts `residual_value` for tax on gain/loss over ending book value.
  6. **Nominal vs. Real Price Basis**: `"nominal"` escalates benefits/costs by `revenue_growth_rate` / `cost_inflation_rate` and discounts at `discount_rate`; `"real"` holds real cash flows constant and discounts at the Fisher real rate $(1 + r_{\text{nom}})/(1 + \pi) - 1$.

---

## 3. Exhaustive IRR Root Analysis (`app/finance/irr.py`)

Standard `irr()` routines often return a single arbitrary root or fail silently. CapitalLens implements a 3-stage pipeline in `analyze_irr()`:
1. **Pre-Checks**: Detects `all_zero` ($\max |CF_t| \le 10^{-12}$) and zero sign changes (`no_real_root`).
2. **Companion-Matrix Polynomial Roots**: Strips trailing zero periods (avoiding spurious $r=-1$ roots) and extracts eigenvalues via `np.roots` on $x = 1 + r > 0$, polishing real candidates with `scipy.optimize.brentq`.
3. **Dense Multi-Scale Bracket Scan + Extreme Tail Scan**: Evaluates Horner NPV across $>1,400$ points in $(-0.999999, 100.0)$ (plus inserted midpoints between polynomial candidates and extreme-root extension up to $10^9$ when `sign_changes == 1`), solves sign-change brackets via `brentq` (`xtol=1e-12, rtol=1e-12`), deduplicates within $10^{-8}$, and verifies every root against scale-normalized $|\text{NPV}(r)| \le 10^{-6} \cdot \max(\sum |CF_t|/(1+r)^t, 1)$.

---

## 4. Monte Carlo Vectorization & Correlation (`app/simulation/monte_carlo.py`)

- **Reproducibility**: `np.random.Generator(np.random.PCG64(request.seed))` guarantees bit-identical outcomes across runs and platforms for a given `seed`.
- **Inverse-CDF Marginals**: Supports `uniform`, `triangular`, `normal` (optional bounds via `scipy.stats.truncnorm.ppf`), and `lognormal` (converting arithmetic target $\mu, \sigma$ to log-space $\mu_{\ln}, \sigma_{\ln}$).
- **Gaussian Copula Correlation**: When `correlation_matrix` ($K \times K$) is supplied, validates symmetry, unit diagonal, $[-1, 1]$ entries, and positive semi-definiteness (`min_eig >= -1e-8`), applies Cholesky (or clipped eigendecomposition if singular PSD), transforms correlated standard normals via `stats.norm.cdf`, and maps to target marginals.
- **Fast Exact `P(IRR > hurdle)`**: Uses the mathematical monotonicity theorem for conventional streams ($CF_0 < 0, CF_{t \ge 1} \ge 0 \implies \text{IRR} > r \iff \text{NPV}(r) > 0$) and falls back to exact `analyze_irr()` only on non-conventional draws.
