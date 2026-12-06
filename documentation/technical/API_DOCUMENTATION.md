# API Documentation — CapitalLens (`/api/v1`)

**Base URL**: `http://127.0.0.1:8000/api/v1` (proxied via Vite `/api` in development)  
**OpenAPI Docs**: `/docs` (Swagger UI) and `/openapi.json`  
**Contract Version**: `1.1.0`

---

## 1. Global Wire Conventions

1. **Rates & Percentages**: All rates (`discount_rate`, `irr`, `mirr`, `tax_rate`, `risk_free_rate`, `probability`, `prob_npv_positive`, `savings_realization_pct`, etc.) are transmitted as **decimals** (`0.12` = 12%, `0.15238237` = 15.238237%).
2. **Monetary Amounts**: Transmitted in unscaled base currency units (`2500000.0` = `₹25,00,000`). Input `initial_outlay` is a positive magnitude converted to negative Year 0 cash flow (`-2500000.0`).
3. **Non-Finite Floats**: `NaN`, `+Inf`, and `-Inf` are rejected on input (`422`) and never emitted on output (undefined metrics such as multi-root `irr` serialize as JSON `null`).
4. **Standard Error Envelope (`4xx` / `5xx`)**:
```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Input should be greater than -1",
    "details": [
      { "field": "assumptions.discount_rate", "reason": "Input should be greater than -1" }
    ]
  }
}
```
Common error codes: `NOT_FOUND` (`404`), `CONFLICT` / `PROJECT_LOCKED` (`409`), `VALIDATION_ERROR` / `FORMULA_INJECTION_DETECTED` / `EMPTY_FILE` / `UNSAFE_WORKBOOK` (`422`), `PAYLOAD_TOO_LARGE` (`413`), `UNSUPPORTED_FILE_TYPE` (`415`), `DATABASE_UNAVAILABLE` (`503`), `INTERNAL_SERVER_ERROR` (`500`).

---

## 2. Complete Endpoint Inventory (33 Endpoints)

### 2.1 Health (`app/api/v1/health.py`)

| Method | Path | Response Model | Purpose |
|---|---|---|---|
| `GET` | `/api/v1/health` | `HealthResponse` | Executes `SELECT 1` on configured DB (`sqlite` or `postgresql`) and returns service status (`"ok"` or `"degraded"`), version, and DB connectivity flag. |

---

### 2.2 Projects, Comparison & Cash Flow Imports (`app/api/v1/projects.py`)

| Method | Path | Query / Body | Response (`Status`) | Purpose |
|---|---|---|---|---|
| `GET` | `/api/v1/projects` | `skip=0`, `limit=100` (`1..500`), `search?`, `category?` | `list[ProjectResponse]` (`200`) | Lists projects with guaranteed non-stale `latest_summary`. |
| `POST` | `/api/v1/projects` | `ProjectCreate` | `ProjectDetailResponse` (`201`) | Creates project, computes initial `Year 0..N` valuation snapshot, logs `PROJECT_CREATED`. |
| `GET` | `/api/v1/projects/{project_id}` | — | `ProjectDetailResponse` (`200`) | Returns project metadata, assumptions, and non-stale `valuation`. |
| `PATCH` | `/api/v1/projects/{project_id}` | `ProjectUpdate` | `ProjectDetailResponse` (`200`) | Updates metadata and/or patches `assumptions`, recalculates `config_hash` & valuation. |
| `DELETE` | `/api/v1/projects/{project_id}` | — | Empty (`204`) | Deletes project unless `is_locked = true` (canonical `BENCH-SIMPLIFIED` returns `409 PROJECT_LOCKED`). |
| `POST` | `/api/v1/projects/{project_id}/clone` | — | `ProjectDetailResponse` (`201`) | Clones project (`is_locked=false`, `is_benchmark=false`) along with WACC config and scenarios. |
| `POST` | `/api/v1/projects/seed-benchmark` | — | `list[ProjectResponse]` (`200`) | Idempotently upserts/restores the 3 canonical hypothetical projects (`BENCH-SIMPLIFIED`, `BENCH-MODE-B`, `BENCH-ALT-CLOUD`) without removing user projects. |
| `POST` | `/api/v1/projects/compare` | `CompareProjectsRequest` (`project_ids`: `1..20`) | `CompareProjectsResponse` (`200`) | Returns side-by-side valuations, `best_npv_project_id`, `best_irr_project_id`, `ranking_conflict_detected`, and pairwise `incremental_comparisons` ($\text{Challenger} - \text{Base}$) with crossover rates. |
| `GET` | `/api/v1/projects/templates/cashflows.csv` | `horizon_years=5` (`1..50`) | `text/csv` attachment (`200`) | Downloads clean CSV cash flow override template. |
| `GET` | `/api/v1/projects/templates/cashflows.xlsx` | `horizon_years=5` (`1..50`) | `.xlsx` attachment (`200`) | Downloads clean Excel cash flow override template. |
| `POST` | `/api/v1/projects/{project_id}/import-cashflows` | Multipart `file` (`.csv`/`.xlsx`, $\le 2\text{ MB}$) | `ImportCashflowsResponse` (`200`) | Parses/sanitizes cash flow overrides, replaces `annual_overrides`, recomputes `config_hash` & valuation, and returns sanitization stats. |

---

### 2.3 Valuation, WACC, Scenarios, Sensitivity, Monte Carlo, IRR Lab, Decision & Research (`app/api/v1/analysis.py`)

| Method | Path | Request Body | Response (`Status`) | Purpose |
|---|---|---|---|---|
| `POST` | `/api/v1/valuation/evaluate` | `ProjectAssumptions` | `ValuationResult` (`200`) | Stateless valuation preview without database persistence. |
| `POST` | `/api/v1/projects/{project_id}/evaluate` | — | `ValuationResult` (`200`) | Forces fresh valuation recomputation & persists new snapshot. |
| `POST` | `/api/v1/wacc/calculate` | `WaccInput` | `WaccResult` (`200`) | Stateless CAPM Cost of Equity, after-tax Debt, WACC & hurdle calculation. |
| `GET` | `/api/v1/projects/{project_id}/wacc` | — | `WaccResult` (`200`) | Returns persisted WACC config or default WACC using project tax rate. |
| `PUT` | `/api/v1/projects/{project_id}/wacc` | `WaccSaveRequest` | `WaccResult` (`200`) | Saves WACC config; when `apply_as_hurdle_rate: true`, updates project `discount_rate` and recomputes valuation. |
| `GET` | `/api/v1/projects/{project_id}/scenarios` | — | `ScenarioAnalysisResponse` (`200`) | Evaluates & returns persisted scenarios (auto-creates Pessimistic/Base/Optimistic if missing, auto-syncs on hash mismatch). |
| `PUT` | `/api/v1/projects/{project_id}/scenarios` | `ScenarioPutRequest` (`scenarios`: `1..20`) | `ScenarioAnalysisResponse` (`200`) | Replaces project scenarios (`0 < sum(probability) <= 1.0001`), computes `expected_npv`, `npv_std_dev`, and `npv_coefficient_of_variation`. |
| `POST` | `/api/v1/projects/{project_id}/sensitivity/tornado` | Optional `TornadoRequest` (`variation_pct=0.20`, `variables?`) | `TornadoResponse` (`200`) | Computes 1-variable sensitivity ranked descending by `swing_abs`. |
| `POST` | `/api/v1/projects/{project_id}/sensitivity/two-way` | `TwoWaySensitivityRequest` (`2..25` values per axis) | `TwoWaySensitivityResponse` (`200`) | Computes 2D `npv_matrix` and `irr_matrix` for distinct `x_variable` and `y_variable`. |
| `POST` | `/api/v1/projects/{project_id}/breakeven` | — | `BreakEvenResponse` (`200`) | Solves exact $\text{NPV}=0$ break-even values across all 5 drivers (`annual_gross_savings`, `initial_outlay`, `annual_operating_cost`, `discount_rate`, `savings_realization_pct`). |
| `POST` | `/api/v1/projects/{project_id}/monte-carlo` | `MonteCarloRequest` (`iterations: 100..50000`, `seed=42`, `bins=30`, `distributions`, `correlation_matrix?`) | `MonteCarloResponse` (`200`) | Runs `PCG64(seed)` simulation (independent or Gaussian copula), persists `SimulationRunModel`, returns percentiles, VaR/CVaR, histogram, CDF, and disclaimer. |
| `GET` | `/api/v1/projects/{project_id}/monte-carlo/latest` | — | `MonteCarloResponse` (`200`) | Returns latest Monte Carlo run matching current `config_hash` (returns `404` if none or stale). |
| `GET` | `/api/v1/irr-lab/cases` | — | `list[IrrLabCaseResult]` (`200`) | Evaluates all 7 canonical IRR failure modes (`multiple_roots`, `no_real_irr`, `scale_disparity`, `timing_crossover`, `reinvestment_assumption`, `negative_irr`, `npv_irr_ranking_conflict`). |
| `POST` | `/api/v1/irr-lab/evaluate` | `IrrLabCustomRequest` | `IrrLabCaseResult` (`200`) | Evaluates custom cash flow stream and optional comparison stream with incremental analysis. |
| `GET` | `/api/v1/projects/{project_id}/decision` | — | `DecisionRecommendation` (`200`) | Evaluates explainable decision scorecard using default governance preferences. |
| `POST` | `/api/v1/projects/{project_id}/decision` | Optional `DecisionPreferences` | `DecisionRecommendation` (`200`) | Evaluates explainable decision scorecard with custom risk tolerances and persists `DecisionSnapshotModel`. |
| `GET` | `/api/v1/research/summary` | — | `ResearchSummaryResponse` (`200`) | Reads verified outputs from `research/results/`, `research/verification/reconciliation_report.json`, and `research/figures/`. |

---

### 2.4 Exports (`app/api/v1/exports.py`)

| Method | Path | Media Type | Purpose |
|---|---|---|---|
| `GET` | `/api/v1/projects/{project_id}/export/json` | `application/json` | Full structured finite-safe JSON dossier (`{slug}_dossier.json`). |
| `GET` | `/api/v1/projects/{project_id}/export/csv` | `text/csv; charset=utf-8` | Formula-injection-neutralized CSV KPI, schedule, WACC, scenario, sensitivity & decision export (`{slug}_cash_flows.csv`). |
| `GET` | `/api/v1/projects/{project_id}/export/excel` | `application/vnd.openxmlformats-officedocument.spreadsheetml.sheet` | Editable formula-driven OpenPyXL workbook (`{slug}_financial_model.xlsx`). |
| `GET` | `/api/v1/projects/{project_id}/export/pdf` | `application/pdf` | Multi-page ReportLab executive decision brief with embedded Matplotlib charts (`{slug}_decision_brief.pdf`). |
