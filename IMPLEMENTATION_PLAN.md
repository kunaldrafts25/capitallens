# IMPLEMENTATION_PLAN.md — CapitalLens Master Plan

## 1. Vision & Academic Context
- **Product**: **CapitalLens** — *Intelligent Capital Budgeting and Investment Decision Support*
- **Academic Context**:
  - University: Manipal Academy of Higher Education (MAHE)
  - Degree / Term: MBA Finance, Semester 4
  - Course: MBO649 — Capstone Project, Track 2B (Coursera Capstone Project)
  - Student: Sweta Kumari
  - Reference Courses: *Introduction to Finance: The Basics* (UIUC) & *Corporate Finance Essentials* (IESE Business School, Module 6)
  - Report Title: *"Financial Feasibility and Investment Evaluation of Pricing Operations Automation Using NPV and IRR"*
  - Required Format: **Annexure 6 format** (NOT Format 3)
- **Case Study Framing**: Hypothetical financial services organization evaluating pricing operations automation (explicitly labeled hypothetical; never claims actual HSBC or real corporate data).

---

## 2. Canonical Financial Benchmark (INR)
- **Assumptions**: Outlay `₹25,00,000` at Year 0; Horizon `5` years; Gross savings `₹9,00,000/yr`; Opex `₹1,50,000/yr`; Net CF `₹7,50,000/yr`; Hurdle rate `12%` (`0.12`); Residual `₹0`; Mode A Direct (excluding tax, depreciation, inflation, working capital).
- **Benchmark Outputs**:
  - NPV = `₹2,03,582.15`
  - IRR = `15.238237%`
  - Simple Payback = `3.333333` years
  - Profitability Index (PI) = `1.08143286`
  - Break-even Gross Savings = `₹8,43,524.33`
- **Scenarios**:
  - Pessimistic (`₹6,50,000` gross savings) → NPV ≈ `-₹6,97,611.90`
  - Base (`₹9,00,000` gross savings) → NPV ≈ `₹2,03,582.15`
  - Optimistic (`₹11,50,000` gross savings) → NPV ≈ `₹11,04,776.20`

---

## 3. Core Functional Modules (Modules 1–10)
1. **Module 1 — Executive Dashboard**: High-level KPI strip, decision verdict badge, cumulative PV profile, scenario snapshot, quick sensitivity overview.
2. **Module 2 — Project Manager**: Full CRUD for capital investment proposals, templates (including canonical Pricing Operations Automation benchmark & Mode B detailed FCF preset), cloning, tagging, and archiving.
3. **Module 3 — Cash Flow Modeling Engine**:
   - **Mode A (Direct)**: Gross benefit/savings, operating costs, one-off costs, residual value → Net Cash Flow `Year 0..N`.
   - **Mode B (Detailed FCF)**: Revenue/cost savings, opex, straight-line/WDV depreciation, EBIT, corporate tax shield, NOPAT + D&A, CapEx, change in Working Capital (`ΔWC`), terminal/salvage after-tax cash flow → Free Cash Flow `Year 0..N`.
4. **Module 4 — Capital Budgeting Engine**:
   - NPV, IRR (with multi-root, no-root, negative IRR, and all-zero detection + NPV profile roots), MIRR (explicit finance & reinvestment rates), Simple Payback, Discounted Payback, Profitability Index (PI), Accounting/Simple ROI.
5. **Module 5 — Cost of Capital & WACC**:
   - CAPM Cost of Equity (`Ke = Rf + β * ERP + alpha/country premium`), pre-tax & after-tax Cost of Debt (`Kd * (1 - T)`), Market-value capital weights (`E/V`, `D/V`), computed WACC usable directly as project hurdle rate.
6. **Module 6 — Scenario Analysis**:
   - Base / Pessimistic / Optimistic (plus custom scenarios), probability-weighted expected NPV (`E[NPV]`), standard deviation of NPV, and comparative metric tables.
7. **Module 7 — Sensitivity & Break-Even Analysis**:
   - 1-variable sensitivity sweep & Tornado ranking chart (gross savings, opex, outlay, hurdle rate, horizon/residual), 2-variable sensitivity heatmap (e.g., Gross Savings vs Discount Rate), and exact root-solved Break-Even analysis (`NPV = 0`) for key drivers.
8. **Module 8 — Monte Carlo Risk Simulation**:
   - Reproducible PRNG (`seed`), configurable iterations (`1,000` / `5,000` / `10,000`), distributions (`Uniform`, `Triangular`, `Normal`, `Lognormal`), NPV/IRR distributions, `P(NPV > 0)`, `P(IRR > hurdle)`, VaR (5%), CVaR / Expected Shortfall, percentile table (`P5, P10, P25, P50, P75, P90, P95`), histogram & cumulative S-curve.
9. **Module 9 — IRR Limitations Laboratory**:
   - Interactive & deterministic exploration of all **7 mandatory IRR failure/limitation cases**:
     1. Mutually exclusive scale disparity (small high-IRR vs large high-NPV)
     2. Timing / cash-flow velocity differences (early vs back-loaded inflows & Fisher intersection / crossover rate)
     3. Non-conventional cash flows with **multiple IRRs** (Descartes' sign changes & polynomial roots)
     4. **No real IRR** (all-positive or negative-definite NPV profile)
     5. Reinvestment rate assumption distortion (IRR vs MIRR at realistic corporate cost of capital)
     6. Borrowing vs Investing cash-flow sign reversal (`+CF0, -CF1..N` where `IRR < hurdle` is actually value-creating)
     7. Negative IRR & near-zero / zero-NPV boundary behavior (salvage/loss recovery and all-zero cash flows)
10. **Module 10 — Explainable Investment Decision Engine**:
    - Transparent rule-based recommendation (`APPROVE`, `CONDITIONAL_APPROVE`, `REJECT`, `DEFER_FOR_REVIEW`), weighted scorecard across NPV, IRR spread over hurdle, PI, Payback vs horizon, downside `P(NPV > 0)`, and plain-English driver rationale & risk flags.

---

## 4. 14 Frontend UI Pages
1. Executive Dashboard (`/`)
2. Investment Projects (`/projects`)
3. Project Assumptions Workspace (`/projects/:id/assumptions`)
4. Cash Flow Model (`/projects/:id/cash-flows`)
5. Capital Budgeting Valuation (`/projects/:id/valuation`)
6. Cost of Capital (`/projects/:id/wacc`)
7. Scenario Analysis (`/projects/:id/scenarios`)
8. Sensitivity and Break-Even Analysis (`/projects/:id/sensitivity`)
9. Monte Carlo Risk Laboratory (`/projects/:id/monte-carlo`)
10. IRR Limitations Laboratory (`/irr-lab`)
11. Investment Comparison (`/compare`)
12. Decision Report (`/projects/:id/report`)
13. Research and Evidence Center (`/research`)
14. Settings and Methodology (`/settings`)

---

## 5. Phased Execution Plan
- **Phase 1 — Repo, Environment & Shared Contracts** (Current):
  - Inspect host tooling, initialize directories, `.gitignore`, `.env.example`, `AGENTS.md`, `PROJECT_STATUS.md`, `IMPLEMENTATION_PLAN.md`, `CHANGELOG.md`, `docker-compose.yml`.
  - Provision Python 3.13 `.venv` with pinned scientific/web stack & Ruff/Pytest/Hypothesis.
  - Initialize Vite + React + strict TypeScript + Tailwind + shadcn-style primitives + Recharts + Vitest/RTL.
  - Author `documentation/architecture/API_AND_DOMAIN_CONTRACTS.md`.
  - Initial git commit.
- **Phase 2 — Core Financial & Simulation Engines + Persistence**:
  - Implement SQLAlchemy 2 models, Alembic migrations, seed scripts, and pure Python financial/WACC/scenario/sensitivity/Monte Carlo/IRR-lab/decision engines.
  - Extensive Pytest + Hypothesis property-based tests anchoring benchmark numbers.
- **Phase 3 — FastAPI Endpoints & Reporting Exports**:
  - REST API endpoints under `/api/v1`, JSON/CSV/PDF (ReportLab) and formula-driven Excel workbook (`artifacts/excel/CapitalLens_Financial_Model.xlsx` via OpenPyXL).
  - Integration tests with `httpx.AsyncClient` / FastAPI `TestClient`.
- **Phase 4 — Frontend UI (14 Pages) & Interactive Visualizations**:
  - Shared layout, INR formatting utilities, Zod forms, TanStack Query client, accessible UI primitives, Recharts visualizations, all 14 pages + Vitest component/logic tests.
- **Phase 5 — Reproducible Research Pipeline & Academic Documentation**:
  - Datasets, assumptions JSON, simulation/verification CSVs/JSONs, Matplotlib high-DPI figures, executed Jupyter notebook (`nbformat`/`ipykernel`), complete **Annexure 6** capstone report, technical architecture docs, and user guide.
- **Phase 6 — End-to-End Verification, Screenshots & Academic Handover**:
  - Playwright E2E suite covering core user journeys + 16 verification screenshots in `artifacts/screenshots/`.
  - Formula verification of Excel workbook, link/build/lint/test sweeps, and packaging `CapitalLens_Academic_Handover.zip`.
