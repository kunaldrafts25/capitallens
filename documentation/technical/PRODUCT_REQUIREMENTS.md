# Product Requirements Document (PRD) — CapitalLens

**Product Name**: CapitalLens — *Intelligent Capital Budgeting and Investment Decision Support*  
**Version**: `0.1.0` (Contract Baseline `1.1.0`)  
**Academic Context**: Manipal Academy of Higher Education (MAHE) | MBA Finance, Semester 4 | MBO649 — Capstone Project, Track 2B (Coursera Capstone Project) | Student: Sweta Kumari  
**Primary Case Study**: *"Financial Feasibility and Investment Evaluation of Pricing Operations Automation Using NPV and IRR"* (**Hypothetical Financial Services Organization**)

---

## 1. Purpose & Product Vision

CapitalLens is a full-stack, deterministic and probabilistic capital budgeting decision-support platform designed for corporate finance practitioners, operations transformation leaders, and MBA finance research. It bridges textbook discounted cash flow (DCF) theory—specifically *Introduction to Finance: The Basics* (UIUC) and *Corporate Finance Essentials* (IESE Business School, Module 6)—with auditable software engineering, reproducible research pipelines, and formula-driven Excel/PDF executive reporting.

### Core Case Study Integrity Policy
- The bundled benchmark case models a **hypothetical financial services organization** evaluating pricing operations automation.
- Every UI page, database seed record (`is_hypothetical = true`), API dossier, research dataset, Excel workbook, and academic document explicitly discloses that the case study is hypothetical and contains **zero real-world confidential corporate or HSBC data**.

---

## 2. Target Personas

1. **Finance / Investment Analyst**: Models Mode A (Direct) and Mode B (Detailed unlevered Free Cash Flow) cash flows, runs CAPM/WACC hurdle calculations, executes sensitivity grids, and exports editable `.xlsx` models.
2. **Operations Transformation Lead / Project Sponsor**: Reviews executive KPIs (NPV, IRR, MIRR, Simple & Discounted Payback, Profitability Index), tests Pessimistic/Base/Optimistic scenarios, and assesses implementation delay and savings-realization risks.
3. **Investment Committee / Academic Reviewer**: Inspects explainable rule-based decision scorecards, contradictory indicator flags, Monte Carlo tail-risk metrics (`VaR 5%`, `CVaR 5%`, `P(NPV > 0)`), and IRR failure modes in the IRR Limitations Laboratory.

---

## 3. Canonical Simplified Benchmark Anchor (INR)

All engines, seed records, exports, and research artifacts anchor against the canonical Mode A Direct simplified benchmark (`BENCH-SIMPLIFIED`):

| Parameter / Output | Value | Wire Value |
|---|---|---|
| Initial Outlay (`Year 0`) | `₹25,00,000.00` | `2500000.0` (`CF_0 = -2500000.0`) |
| Evaluation Horizon | `5` years (`Years 1..5`) | `5` |
| Annual Gross Savings | `₹9,00,000.00 / yr` | `900000.0` |
| Annual Operating Expense | `₹1,50,000.00 / yr` | `150000.0` |
| Annual Net Cash Flow | `₹7,50,000.00 / yr` | `750000.0` |
| Discount / Hurdle Rate | `12.00%` | `0.12` |
| Residual / Salvage Value | `₹0.00` | `0.0` |
| **NPV** | **`₹2,03,582.15`** | `203582.151759` |
| **IRR** | **`15.238237%`** | `0.15238237` (`irr_status: "single_root"`) |
| **MIRR** | **`13.767427%`** | `0.13767427` |
| **Simple Payback** | **`3.33` yrs (`3y 4m`)** | `3.33333333` |
| **Discounted Payback** | **`4.52` yrs (`4y 6m`)** | `4.52162492` |
| **Profitability Index (PI)** | **`1.0814`** | `1.08143286` |
| **Break-Even Gross Savings** | **`₹8,43,524.33`** | `843524.329853` |
| **Pessimistic Scenario** (`₹6,50,000` savings) | **NPV `-₹6,97,611.90`** | `-697611.898827` |
| **Optimistic Scenario** (`₹11,50,000` savings) | **NPV `₹11,04,776.20`** | `1104776.202345` |

---

## 4. Functional Scope (10 Core Modules & 14 UI Pages)

### 4.1 Core Analytical Modules
1. **Executive Dashboard**: Consolidated KPI strip, decision verdict badge, annual/discounted/cumulative cash flow charts, Year 0 investment breakdown, scenario snapshot, NPV profile, and project/scenario selector.
2. **Project Manager**: Full CRUD, search/category filtering, project cloning, locked benchmark protection (`BENCH-SIMPLIFIED` delete returns HTTP 409), idempotent canonical benchmark reset (`POST /projects/seed-benchmark`), and CSV/XLSX cash flow import + template download.
3. **Cash Flow Modeling Engine**:
   - **Mode A Direct (`mode_a_direct`)**: Pre-tax direct cash flows supporting per-year overrides and `direct_net_cash_flow` for arbitrary multi-sign or delayed-outlay streams.
   - **Mode B Detailed FCF (`mode_b_detailed_fcf`)**: Year 0 CapEx breakdown awareness (without double-counting), savings realization haircut, implementation delay proration (0–24 months), revenue growth & opex inflation, straight-line and WDV depreciation, corporate tax shield (with `allow_negative_tax_shield` toggle), mid-cycle replacement CapEx, Net Working Capital build & end-of-horizon release, terminal salvage tax adjustment, and nominal vs. Fisher real discounting.
4. **Capital Budgeting Valuation Engine**: NPV, exhaustive IRR root detection (`single_root`, `multiple_roots`, `no_real_root`, `all_zero`, `negative_irr`), MIRR, Simple & Discounted Payback (with reversal warnings), Profitability Index, Total/Annualized ROI, and dynamic NPV profile curves.
5. **Cost of Capital (CAPM + WACC)**: CAPM Cost of Equity ($K_e = R_f + \beta \cdot ERP + \alpha$), after-tax Cost of Debt ($K_d(1-T)$), explicit or market-value weights, project risk adjustment, and one-click hurdle-rate application.
6. **Scenario Analysis**: Pessimistic/Base/Optimistic and custom scenarios with probability validation, expected NPV ($E[\text{NPV}]$), standard deviation ($\sigma$), and coefficient of variation ($CV$).
7. **Sensitivity & Break-Even**: Ranked 1-way Tornado sensitivity (configurable $\pm\%$ swing), 2-variable NPV/IRR sensitivity matrix, and exact root-solved Break-Even ($\text{NPV}=0$) across 5 drivers.
8. **Monte Carlo Risk Laboratory**: Reproducible `PCG64(seed)` sampling (`100`–`50,000` iterations, presets `1,000 / 5,000 / 10,000`), Uniform/Triangular/Truncated-Normal/Lognormal distributions, optional Gaussian-copula correlated sampling, `P(NPV > 0)`, `P(IRR > hurdle)`, VaR (5%), CVaR (5%), `P5..P95` percentiles, histogram, and empirical CDF S-curve.
9. **IRR Limitations Laboratory**: Interactive analysis of all 7 canonical IRR failure modes plus custom single/pairwise cash flow evaluation and Fisher crossover diagnostics.
10. **Explainable Investment Decision Engine**: Weighted deterministic scorecard across 5 governance criteria producing `APPROVE`, `CONDITIONAL_APPROVE`, `FINANCIAL_BREAKEVEN`, `REJECT`, or `DEFER_FOR_REVIEW`, alongside contradictory indicators, driver assumptions, key risks, and actionable recommendations.

### 4.2 14 Implemented Frontend Routes
1. `/` — Executive Dashboard (`DashboardPage.tsx`)
2. `/projects` — Investment Projects (`ProjectsPage.tsx`)
3. `/projects/:id/assumptions` — Assumptions Workspace (`AssumptionsPage.tsx`)
4. `/projects/:id/cash-flows` — Cash Flow Model (`CashFlowsPage.tsx`)
5. `/projects/:id/valuation` — Capital Budgeting Valuation (`ValuationPage.tsx`)
6. `/projects/:id/wacc` — Cost of Capital (`WaccPage.tsx`)
7. `/projects/:id/scenarios` — Scenario Analysis (`ScenariosPage.tsx`)
8. `/projects/:id/sensitivity` — Sensitivity & Break-Even (`SensitivityPage.tsx`)
9. `/projects/:id/monte-carlo` — Monte Carlo Risk Laboratory (`MonteCarloPage.tsx`)
10. `/irr-lab` — IRR Limitations Laboratory (`IrrLabPage.tsx`)
11. `/compare` — Investment Comparison (`ComparePage.tsx`)
12. `/projects/:id/report` — Decision Report & Exports (`DecisionReportPage.tsx`)
13. `/research` — Research & Evidence Center (`ResearchPage.tsx`)
14. `/settings` — Settings & Methodology (`SettingsPage.tsx`)

---

## 5. Non-Functional Requirements

- **Numerical Determinism & Precision**: Rates transmitted strictly as decimals; Indian numbering (`en-IN`) applied solely at presentation/export layers; no `NaN` or `Infinity` ever emitted in JSON (`CapitalLensModel` `ser_json_inf_nan="null"` + `FiniteFloat`).
- **Stale Result Prevention**: Assumption mutations recalculate `config_hash` (SHA-256) so stale valuation, simulation, and decision snapshots are never served.
- **Upload & Export Security**: Max 2 MB CSV/XLSX imports, ZIP-bomb and VBA-macro rejection (`vbaProject.bin`), strict finite numeric cell validation, and leading-apostrophe (`'`) spreadsheet formula neutralization on both imports and CSV/Excel exports.
- **Accessibility & UX**: Enterprise Light/Dark theme toggle, `tabular-nums` alignment, responsive desktop (`1440x900`) and mobile (`390x844`) layouts, and explicit FX non-conversion warning in Settings.
