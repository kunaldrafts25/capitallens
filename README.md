# CapitalLens

**Intelligent Capital Budgeting and Investment Decision Support**

CapitalLens is a full-stack financial feasibility, capital budgeting, risk simulation, and investment decision-support platform built for **MAHE MBA Finance (Sem 4, MBO649 Capstone Project — Track 2B)** by **Sweta Kumari**.

> **Case Study Disclaimer**: The default benchmark case (*Financial Feasibility and Investment Evaluation of Pricing Operations Automation Using NPV and IRR*) models a **hypothetical financial services organization** and does not represent real-world proprietary corporate data.

---

## Canonical Simplified Benchmark (INR)
- **Initial Outlay (Year 0)**: `₹25,00,000`
- **Horizon**: `5` years (`₹9,00,000/yr` gross savings, `₹1,50,000/yr` opex, `₹7,50,000/yr` net cash flow, `₹0` residual)
- **Hurdle Rate**: `12%` (`0.12`)
- **Verified Outputs**:
  - **NPV**: `₹2,03,582.15`
  - **IRR**: `15.238237%`
  - **Simple Payback**: `3.33` years (`3.333333` yrs)
  - **Profitability Index (PI)**: `1.0814` (`1.08143286`)
  - **Break-Even Gross Savings**: `₹8,43,524.33`
- **Scenarios**: Pessimistic (`-₹6,97,611.90`), Base (`₹2,03,582.15`), Optimistic (`₹11,04,776.20`)

---

## Repository Structure
- `backend/` — FastAPI + SQLAlchemy 2 + Alembic + NumPy/SciPy/OpenPyXL/ReportLab capital budgeting backend
- `frontend/` — React + strict TypeScript + Vite + Tailwind CSS + Recharts 14-page interactive frontend
- `research/` — Reproducible datasets, assumptions, verification scripts, figures, and Jupyter notebook
- `documentation/` — Architecture/API contracts, technical docs, user guide, and MAHE Annexure 6 academic report
- `artifacts/` — Formula-driven Excel model, generated PDF/CSV/JSON reports, Playwright screenshots, and test summaries
- `e2e/` — End-to-end Playwright verification tests
- `scripts/` — Automation, seeding, verification, and packaging utilities

---

## Quickstart (Local Development)

### Backend
```powershell
cd backend
.\.venv\Scripts\Activate.ps1
uvicorn app.main:app --reload --port 8000
```

### Frontend
```powershell
cd frontend
npm run dev
```

### Key Documentation
- [Implementation Plan](IMPLEMENTATION_PLAN.md)
- [Agent Guidelines](AGENTS.md)
- [Project Status](PROJECT_STATUS.md)
- [API & Domain Contracts](documentation/architecture/API_AND_DOMAIN_CONTRACTS.md)
