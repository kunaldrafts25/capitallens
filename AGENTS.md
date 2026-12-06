# AGENTS.md — CapitalLens Engineering & Academic Guidelines

## 1. Product & Academic Identity
- **Product**: **CapitalLens** — *"Intelligent Capital Budgeting and Investment Decision Support"*
- **Academic Context**:
  - Institution: **Manipal Academy of Higher Education (MAHE)**
  - Program: **MBA Finance, Semester 4**
  - Course / Code: **MBO649 — Capstone Project, Track 2B (Coursera Capstone Project)**
  - Student: **Sweta Kumari**
  - Reference Courses: *Introduction to Finance: The Basics* (University of Illinois Urbana-Champaign — UIUC) & *Corporate Finance Essentials* (IESE Business School, Module 6)
  - Report Title: *"Financial Feasibility and Investment Evaluation of Pricing Operations Automation Using NPV and IRR"*
  - Submission Format: **Annexure 6 format** (NOT Format 3)
- **Case Study Integrity Rule**:
  - The primary case study evaluates pricing operations automation for a **hypothetical financial services organization**.
  - Every UI screen, seed record, dataset, notebook, and document MUST explicitly label this case study as **hypothetical**.
  - **NEVER** claim actual HSBC data or any real-world confidential corporate dataset.

---

## 2. Canonical Simplified Benchmark Case (Regression Anchor)
All financial engines (backend, frontend display validation, research scripts, Excel model) must reproduce these exact benchmark figures in **INR**:
- **Initial Outlay (Year 0)**: `-₹25,00,000` (`outlay = 2500000.0`)
- **Horizon**: `5` years (Years `1..5`)
- **Annual Gross Savings**: `₹9,00,000/yr`
- **Annual Operating Expense (Opex)**: `₹1,50,000/yr`
- **Annual Net Cash Flow**: `₹7,50,000/yr`
- **Discount / Hurdle Rate**: `12%` (`0.12`)
- **Residual / Salvage Value**: `₹0`
- **Scope**: Mode A Direct simplified benchmark (excluding tax, depreciation, inflation, and working capital)
- **Verified Outputs**:
  - **NPV**: `₹2,03,582.15` (`203582.151759`)
  - **IRR**: `15.238237%` (`0.15238237...`)
  - **Simple Payback**: `3.333333` years (`3 years, 4 months`)
  - **Profitability Index (PI)**: `1.08143286` (`PV(inflows) / Outlay = 2703582.151759 / 2500000`)
  - **Break-even Gross Savings**: `₹8,43,524.33` (`843524.329853`, corresponding to break-even net CF `₹6,93,524.33`)
- **Canonical Scenarios**:
  - **Pessimistic**: `₹6,50,000` gross savings (`₹5,00,000` net CF) → **NPV** ≈ `-₹6,97,611.90` (`-697611.898827`)
  - **Base**: `₹9,00,000` gross savings (`₹7,50,000` net CF) → **NPV** ≈ `₹2,03,582.15` (`203582.151759`)
  - **Optimistic**: `₹11,50,000` gross savings (`₹10,00,000` net CF) → **NPV** ≈ `₹11,04,776.20` (`1104776.202345`)

---

## 3. Architecture & Domain Contract Rules
Before implementing any backend schema, API route, frontend type, or research script, read:
- `documentation/architecture/API_AND_DOMAIN_CONTRACTS.md`

Key non-negotiable conventions:
1. **Rates as Decimals**: Store and transmit all rates/percentages (hurdle rate, WACC, IRR, MIRR, ROI, beta inputs, tax rate, inflation) as **decimals** (`0.12` = 12%, `0.15238237` = 15.238237%). Format as percentages only in presentation layers.
2. **Explicit Cash Flow Array**: Every evaluation carries explicit `Year 0 .. Year N` cash flows (`period: 0..N`), where `Year 0` represents initial investment outlay (negative cash flow unless custom inflow).
3. **IRR Safety**: Never assume a single IRR exists. Explicitly detect and report:
   - `single_root` (conventional sign change, valid unique IRR)
   - `multiple_roots` (non-conventional cash flows with >1 sign change and multiple real roots in `(-1, +inf)`)
   - `no_real_root` (e.g., all positive or all negative cash flows, or polynomial has no real root `>-1`)
   - `all_zero` (all cash flows equal `0`)
   - `negative_irr` (valid negative real root when total undiscounted inflows < outlay)
4. **INR Formatting**: Format INR values using Indian numbering (`en-IN`, lakh/crore comma grouping, e.g., `₹25,00,000` or `₹2,03,582.15`).
5. **Reproducibility**: Monte Carlo runs must accept an explicit integer `seed` (default `42`) using `numpy.random.Generator(PCG64(seed))` so identical inputs produce bit-identical percentiles.

---

## 4. Code Quality & Tooling Standards
- **Backend**: Python 3.13 (`backend/.venv`), FastAPI, Pydantic v2, SQLAlchemy 2, Alembic, Ruff (`ruff check`, `ruff format`), Pytest + Hypothesis. Keep `app/finance/` and `app/simulation/` pure and decoupled from FastAPI/ORM models.
- **Frontend**: React + TypeScript (`strict: true`), Vite, Tailwind CSS, accessible shadcn-style components, Recharts, TanStack Query, React Hook Form + Zod, Vitest + React Testing Library.
- **Truthfulness & Evidence**: Never fabricate test passes, screenshots, or financial outputs. Only report verified files, commands, and numbers observed directly in tool output.
