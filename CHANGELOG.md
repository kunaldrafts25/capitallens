# Changelog

All notable changes to **CapitalLens** will be documented in this file.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to Semantic Versioning.

## [0.1.0] - 2026-12-06 (Phase 1 Scaffold & v1.1.0 Domain Contracts)
### Added
- Initialized CapitalLens repository structure (`frontend/`, `backend/`, `research/`, `documentation/`, `artifacts/`, `scripts/`, `e2e/`, `.github/workflows/`).
- Added root governance and engineering files (`README.md`, `AGENTS.md`, `IMPLEMENTATION_PLAN.md`, `PROJECT_STATUS.md`, `.env.example`, `.gitignore`, `docker-compose.yml`).
- Configured pinned backend Python dependency stack (`backend/requirements.txt`, `backend/pyproject.toml`) and isolated `backend/.venv` (Python 3.13.0).
- Initialized strict TypeScript React + Vite + Tailwind CSS + Recharts + TanStack Query + Vitest frontend scaffold (`frontend/`) and Playwright E2E baseline (`e2e/`).
- Defined canonical unit, financial schema, and REST API contracts in `documentation/architecture/API_AND_DOMAIN_CONTRACTS.md` (updated to `v1.1.0` covering Year 0 CapEx breakdowns, Mode B FCF fields, `direct_net_cash_flow`, CSV/XLSX import & templates, 5 break-even drivers, correlated Monte Carlo, 7 IRR Lab cases with incremental analysis, and Decision Engine `FINANCIAL_BREAKEVEN` / `DecisionPreferences`).
