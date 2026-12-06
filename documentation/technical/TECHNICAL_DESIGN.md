# Technical Design Document — CapitalLens

**Version**: `0.1.0`  
**Architecture Style**: Layered Modular Monolith (Decoupled Pure Domain Engine + FastAPI Service Layer + SQLAlchemy 2 Repository + React SPA)

---

## 1. Architectural Principles

1. **Pure Domain Isolation**: `backend/app/finance/` and `backend/app/simulation/` have **zero imports** from FastAPI, Pydantic, or SQLAlchemy. Every financial rule uses pure Python dataclasses, NumPy, SciPy, and standard library modules, enabling independent CLI research execution (`scripts/run_research_pipeline.py`) and property-based testing (`Hypothesis`).
2. **Contract-First Synchronization**: Pydantic v2 schemas (`backend/app/schemas/`), TypeScript domain types (`frontend/src/types/domain.ts`), and Zod form schemas (`frontend/src/schemas/forms.ts`) share the v1.1.0 specification in `documentation/architecture/API_AND_DOMAIN_CONTRACTS.md`.
3. **Hash-Verified Snapshot Consistency**: `compute_config_hash(assumptions)` (`app/core/hashing.py`, SHA-256 over canonical JSON) links `projects.config_hash` to `valuation_snapshots`, `scenarios`, `simulation_runs`, and `decision_snapshots`. Any assumption mutation invalidates stale snapshots and triggers fresh recomputation.
4. **Finite JSON Invariant**: `FiniteFloat` validators (`app/schemas/common.py`) and `CapitalLensModel(ser_json_inf_nan="null")` + `ensure_finite_structure()` ensure `NaN` and `Infinity` are never emitted over HTTP or exported to JSON.

---

## 2. Backend Module Layout (`backend/app/`)

| Layer | Directory / Files | Responsibility |
|---|---|---|
| Entrypoint | `main.py` | FastAPI factory, CORS middleware, exception handler registration, startup lifespan (`run_alembic_upgrade` + `ensure_seeded_if_empty`) |
| Core Infrastructure | `core/config.py`, `database.py`, `exceptions.py`, `hashing.py`, `migrations.py`, `security.py` | Pydantic `Settings`, SQLite `PRAGMA foreign_keys=ON` & PostgreSQL engine cache, unified `ErrorEnvelope`, SHA-256 config hashing, Alembic upgrade runner, upload/export security |
| Pure Financial Domain | `finance/{types,cash_flows,irr,valuation,wacc,scenarios,sensitivity,irr_lab,decision}.py` | Mode A & Mode B schedules, exhaustive IRR root detection, MIRR/payback/PI/ROI, CAPM+WACC, scenarios, tornado/2-way/break-even, 7 IRR Lab cases, explainable decision scorecard |
| Stochastic Simulation | `simulation/monte_carlo.py` | Vectorized `PCG64(seed)` simulation, 4 distribution families, Cholesky/eigen Gaussian copula correlation, VaR/CVaR, histogram & empirical CDF |
| ORM Persistence | `models/{project,analysis,audit}.py`, `migrations/versions/0001_initial_schema.py` | 8 normalized relational tables with cascade deletes and JSON snapshot columns |
| Repositories | `repositories/{project_repo,analysis_repo,audit_repo}.py` | Transactional CRUD, snapshot lookup by `config_hash`, scenario replacement, audit logging |
| Application Services | `services/{project_service,analysis_service,research_service,mappers,seed_data}.py` | Schema↔Domain mappers, transaction boundaries, stale snapshot detection, canonical 3-project seeding, research artifact reader |
| Reporting & Exports | `reporting/{bundle,formatting,json_exporter,csv_exporter,excel_exporter,pdf_exporter}.py` | Report bundle assembly, `en-IN` currency formatters, finite JSON dossier, formula-safe CSV/templates, formula-driven OpenPyXL `.xlsx`, ReportLab executive PDF with embedded Matplotlib charts |
| REST Transport | `api/v1/{router,deps,health,projects,analysis,exports}.py` | 33 REST endpoints under `/api/v1` |

---

## 3. Frontend Architecture (`frontend/src/`)

| Layer | Directory / Files | Responsibility |
|---|---|---|
| Bootstrap & Routing | `main.tsx`, `App.tsx` | `QueryClientProvider`, `ThemeProvider`, `SettingsProvider`, `BrowserRouter`, `ProjectProvider`, 14 routes + wildcard redirect to `/` |
| Global Contexts | `context/{ProjectContext,SettingsContext,ThemeContext}.tsx` | Active project/scenario selection across pages, Light/Dark theme persistence, currency/precision/default decision preferences |
| API & Query Layer | `services/{apiClient,endpoints}.ts`, `hooks/useCapitalLensQueries.ts`, `types/domain.ts`, `schemas/forms.ts` | Typed `fetch` wrapper parsing backend `ErrorEnvelope`, TanStack Query keys/mutations/cache invalidation, Zod validation |
| Layout & UI Primitives | `components/layout/AppShell.tsx`, `components/common/{HypotheticalNotice,NoProjectState}.tsx`, `components/ui/*` | Collapsible sidebar + top project/scenario bar, reusable `Card`, `Button`, `DataTable`, `Input`, `Modal`, `Select`, `Tabs`, `Badge`, `TooltipInfo`, `ErrorBanner`, `LoadingState`, `EmptyState` |
| Data Visualizations | `components/charts/{CashFlowCharts,NpvProfileChart,CostBreakdownChart,ScenarioCharts,TornadoChart,MonteCarloCharts,CompareCharts,ChartCard}.tsx` | Responsive Recharts visualizations (`tabular-nums`, Indian Lakh/Crore compact axis ticks, dark/light aware styling) |
| Pages | `pages/*Page.tsx` (14 pages) | End-to-end interactive workflows covering all 10 analytical modules |
| Utilities | `utils/{format,formatters,chartHelpers,csv}.ts` | `Intl.NumberFormat('en-IN')` INR currency formatting (minus before `₹`), decimal-percent converters, payback `Xy Zm` formatting |

---

## 4. Key Engineering Decisions & Trade-offs

1. **Startup Auto-Migration & Seeding**: `lifespan()` runs `run_alembic_upgrade` and `ensure_seeded_if_empty` automatically (`AUTO_MIGRATE_ON_STARTUP=true`, `AUTO_SEED_ON_STARTUP=true`) so first-time launch via `uvicorn` works out-of-the-box without manual CLI steps, while remaining toggleable via `.env`.
2. **Stale Snapshot Protection via `config_hash`**: Because Mode A/B assumptions can be patched via `PATCH /projects/{id}`, `PUT /projects/{id}/wacc`, or `POST /projects/{id}/import-cashflows`, snapshots store `config_hash`. `ensure_fresh_valuation()` automatically recomputes if `project.config_hash` lacks a matching snapshot, and `get_latest_project_monte_carlo()` checks hash alignment so users are never misled by outdated simulation outputs.
3. **Dual-Layer Validation (API + Domain)**: Pydantic v2 validates structural bounds at HTTP ingress while `app/finance/cash_flows.py` and `app/simulation/monte_carlo.py` enforce mathematical domain invariants (e.g., Fisher real discount rate $> -1.0$, PSD correlation matrix), ensuring `scripts/run_research_pipeline.py` enforces identical safety checks without HTTP.
4. **Unicode `₹` in PDF Exports**: Standard ReportLab Helvetica lacks the Indian Rupee glyph `₹` (`U+20B9`). `pdf_exporter.py` dynamically locates Matplotlib's bundled `DejaVuSans.ttf` / `DejaVuSans-Bold.ttf` (`_register_unicode_fonts()`) so `₹25,00,000.00` renders crisply across platforms without system font dependencies.
5. **Dual Excel Export Capabilities**:
   - **Per-Project Dynamic Export** (`GET /api/v1/projects/{id}/export/excel`, `app/reporting/excel_exporter.py`): Generates a live multi-sheet workbook (`Executive_Summary`, `Assumptions_Inputs`, `Cash_Flow_Schedule`, plus conditional `WACC_Cost_of_Capital`, `Scenarios_Analysis`, `Sensitivity_Tornado`, and `Monte_Carlo_Risk` sheets) for any user-created or benchmark project.
   - **Standalone Academic Reference Workbook** (`scripts/build_excel_model.py` $\rightarrow$ `artifacts/excel/CapitalLens_Financial_Model.xlsx`): 7-sheet benchmark workbook with 512 formula cells audited independently by `scripts/audit_excel_model.py`.
