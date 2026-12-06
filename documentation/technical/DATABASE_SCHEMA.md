# Database Schema — CapitalLens

**Engine**: SQLAlchemy 2 (`2.1.10`) + Alembic (`1.20.1`)  
**Migration Revision**: `0001_initial_schema` (`backend/migrations/versions/0001_initial_schema.py`)  
**Default Database**: SQLite (`sqlite:///./capitallens.db`) with `PRAGMA foreign_keys=ON` and `PRAGMA busy_timeout=5000`; compatible with PostgreSQL via `DATABASE_URL`.

---

## 1. Schema Design Overview

CapitalLens separates normalized editable project inputs (`projects`, `project_assumptions`, `wacc_configs`, `scenarios`) from immutable hash-keyed analytical snapshots (`valuation_snapshots`, `simulation_runs`, `decision_snapshots`) and append-only `audit_logs`. All child foreign keys referencing `projects.id` enforce `ON DELETE CASCADE`.

---

## 2. Table Specifications (8 Tables)

### 2.1 `projects`
Primary capital investment proposal registry.

| Column | SQL Type | Constraints / Default | Purpose |
|---|---|---|---|
| `id` | `VARCHAR(36)` | `PRIMARY KEY` (UUIDv4) | Unique project identifier |
| `name` | `VARCHAR(200)` | `NOT NULL` | Display title |
| `code` | `VARCHAR(64)` | `NULL`, `INDEX (ix_projects_code)` | Canonical/user code (e.g., `BENCH-SIMPLIFIED`) |
| `category` | `VARCHAR(120)` | `NOT NULL` | Domain category (`Operations Automation`, `SaaS Modernization`, etc.) |
| `description` | `TEXT` | `NOT NULL`, `""` | Business case description |
| `organization_label` | `VARCHAR(255)` | `NOT NULL` | Defaults to `"Hypothetical Financial Services Organization"` |
| `is_hypothetical` | `BOOLEAN` | `NOT NULL`, `True` | Explicit hypothetical case indicator |
| `is_benchmark` | `BOOLEAN` | `NOT NULL`, `False` | Marks canonical benchmark/reference projects |
| `is_locked` | `BOOLEAN` | `NOT NULL`, `False` | Prevents deletion via API (`BENCH-SIMPLIFIED` is `True`) |
| `tags_json` | `JSON` | `NOT NULL`, `[]` | Array of searchable tags |
| `config_hash` | `VARCHAR(64)` | `NOT NULL`, `""` | SHA-256 digest of current `ProjectAssumptions` |
| `created_at` | `DATETIME (TZ)` | `NOT NULL`, UTC | Creation timestamp |
| `updated_at` | `DATETIME (TZ)` | `NOT NULL`, UTC `onupdate` | Last modification timestamp |

### 2.2 `project_assumptions` (1:1 with `projects`)
Stores all Mode A Direct and Mode B Detailed FCF modeling parameters.

| Column Group | Columns & Types | Notes |
|---|---|---|
| Identity & FK | `id VARCHAR(36) PK`, `project_id VARCHAR(36) UNIQUE FK -> projects.id (CASCADE)` | Indexed (`ix_project_assumptions_project_id`) |
| Core Scope | `mode VARCHAR(32)`, `currency VARCHAR(8)`, `horizon_years INTEGER` | Defaults: `mode_a_direct`, `INR`, `5` |
| Year 0 CapEx | `initial_outlay FLOAT`, `one_time_implementation_cost_y0 FLOAT`, `software_license_cost FLOAT`, `infrastructure_cost FLOAT`, `implementation_cost FLOAT`, `training_cost FLOAT` | Breakdown fields are informational; `initial_outlay` is canonical Y0 CapEx |
| Rates | `discount_rate FLOAT`, `reinvestment_rate FLOAT NULL`, `finance_rate FLOAT NULL` | Stored as decimals (`0.12` = 12%) |
| Recurring Cash Flows | `annual_gross_savings FLOAT`, `annual_operating_cost FLOAT`, `residual_value FLOAT` | Shared by Mode A and Mode B |
| Mode B Operating & Timing | `additional_annual_revenue FLOAT`, `savings_realization_pct FLOAT`, `implementation_delay_months INTEGER`, `replacement_capex_year INTEGER NULL`, `replacement_capex_amount FLOAT` | Ramp, revenue capture, mid-cycle CapEx |
| Mode B Price & Tax | `price_basis VARCHAR(16)`, `inflation_rate FLOAT`, `revenue_growth_rate FLOAT`, `cost_inflation_rate FLOAT`, `tax_rate FLOAT`, `allow_negative_tax_shield BOOLEAN` | Supports nominal escalation and Fisher real discounting |
| Mode B Depreciation & NWC | `depreciation_method VARCHAR(32)`, `depreciable_base FLOAT NULL`, `useful_life_years INTEGER NULL`, `wdv_rate FLOAT`, `initial_working_capital FLOAT`, `working_capital_pct_of_savings FLOAT`, `recover_working_capital_at_end BOOLEAN` | Straight-line or WDV + NWC build/release |
| Overrides & Audit | `annual_overrides_json JSON`, `updated_at DATETIME(TZ)` | Array of `YearOverride` objects (`period 0..N`) |

### 2.3 `wacc_configs` (1:1 with `projects`)
Stores CAPM & WACC inputs (`risk_free_rate`, `beta`, `equity_risk_premium`, `size_or_specific_premium`, `pre_tax_cost_of_debt`, `tax_rate`, `equity_weight`, `debt_weight`, `market_value_equity`, `market_value_debt`, `project_risk_adjustment`), `apply_to_project BOOLEAN`, `result_json JSON`, and `updated_at`.

### 2.4 `scenarios` (N:1 with `projects`)
Stores scenario overrides (`name`, `sort_order`, `probability`, `annual_gross_savings`, `annual_operating_cost`, `initial_outlay`, `discount_rate`, `residual_value`, `horizon_years`, `savings_realization_pct`, `implementation_delay_months`, `revenue_growth_rate`, `notes`), cached `valuation_summary_json`, and `config_hash` to auto-recompute if base project assumptions change.

### 2.5 `valuation_snapshots` (N:1 with `projects`)
Stores indexed KPI columns (`npv`, `irr`, `irr_status`, `mirr`, `profitability_index`, `simple_payback_years`, `discounted_payback_years`, `total_roi`, `annualized_roi`), `config_hash` (`ix_valuation_snapshots_config_hash`), `summary_json`, full `result_json` (including `cash_flows` and `npv_profile`), and `created_at`.

### 2.6 `simulation_runs` (N:1 with `projects`)
Stores Monte Carlo run metadata (`config_hash`, `iterations`, `seed`, `bins`, `correlation_mode`), scalar KPIs (`prob_npv_positive`, `prob_irr_above_hurdle`, `mean_npv`, `var_5_pct`, `cvar_5_pct`), `request_json`, `result_json` (percentiles, histogram, CDF), and `created_at`.

### 2.7 `decision_snapshots` (N:1 with `projects`)
Stores explainable decision evaluations (`config_hash`, `simulation_run_id`, `verdict`, `status_label`, `confidence_score`, `preferences_json`, `result_json`, `created_at`).

### 2.8 `audit_logs` (N:1 optional with `projects`)
Immutable audit trail recording `id`, `project_id` (`NULL` permitted on system-level or post-delete events), `action` (`ix_audit_logs_action`), `entity_type`, `entity_id`, `details_json`, and `created_at`.
