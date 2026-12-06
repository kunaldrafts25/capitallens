/**
 * CapitalLens Domain DTOs & Contracts
 * Synchronized with documentation/architecture/API_AND_DOMAIN_CONTRACTS.md (v1.1.0).
 * All rates and percentages are transmitted and stored as decimals (e.g. 0.12 = 12%).
 */

export type CurrencyCode = "INR" | "USD" | "EUR" | "GBP";
export type CashFlowMode = "mode_a_direct" | "mode_b_detailed_fcf";
export type DepreciationMethod = "straight_line" | "wdv";
export type PriceBasis = "nominal" | "real";
export type IrrStatus =
  | "single_root"
  | "multiple_roots"
  | "no_real_root"
  | "all_zero"
  | "negative_irr";
export type DistributionType = "uniform" | "triangular" | "normal" | "lognormal";
export type CorrelationMode = "independent" | "correlated";
export type DecisionVerdict =
  | "APPROVE"
  | "CONDITIONAL_APPROVE"
  | "FINANCIAL_BREAKEVEN"
  | "REJECT"
  | "DEFER_FOR_REVIEW";
export type DecisionStatusLabel =
  | "Financially Viable"
  | "Conditionally Viable with Risk Concerns"
  | "Financial Break-Even"
  | "Financially Unviable"
  | "Insufficient Information";

export interface YearOverride {
  period: number; // 0..horizon_years
  gross_benefit?: number | null;
  operating_cost?: number | null;
  capex_outflow?: number | null;
  delta_working_capital?: number | null;
  one_off_adjustment?: number | null;
  direct_net_cash_flow?: number | null;
}

export interface ProjectAssumptions {
  mode: CashFlowMode;
  currency: CurrencyCode;
  horizon_years: number;
  initial_outlay: number;
  one_time_implementation_cost_y0: number;

  // Year 0 CapEx component breakdown (informational; initial_outlay is canonical total)
  software_license_cost: number;
  infrastructure_cost: number;
  implementation_cost: number;
  training_cost: number;

  discount_rate: number;
  reinvestment_rate?: number | null;
  finance_rate?: number | null;

  // Mode A Direct & shared recurring benefit/cost parameters
  annual_gross_savings: number;
  annual_operating_cost: number;
  residual_value: number;

  // Mode B Detailed FCF parameters
  additional_annual_revenue: number;
  savings_realization_pct: number;
  implementation_delay_months: number;
  replacement_capex_year?: number | null;
  replacement_capex_amount: number;
  initial_working_capital: number;
  allow_negative_tax_shield: boolean;
  price_basis: PriceBasis;
  inflation_rate: number;

  revenue_growth_rate: number;
  cost_inflation_rate: number;
  tax_rate: number;
  depreciation_method: DepreciationMethod;
  depreciable_base?: number | null;
  useful_life_years?: number | null;
  wdv_rate: number;
  working_capital_pct_of_savings: number;
  recover_working_capital_at_end: boolean;
  annual_overrides: YearOverride[];
}

export interface ProjectCreate {
  name: string;
  code?: string | null;
  category: string;
  description: string;
  organization_label: string;
  is_hypothetical: boolean;
  is_benchmark: boolean;
  tags: string[];
  assumptions: ProjectAssumptions;
}

export type ProjectUpdate = Partial<Omit<ProjectCreate, "assumptions">> & {
  assumptions?: Partial<ProjectAssumptions>;
};

export interface ValuationSummary {
  discount_rate: number;
  npv: number;
  irr: number | null;
  irr_status: IrrStatus;
  mirr: number | null;
  profitability_index: number | null;
  simple_payback_years: number | null;
  discounted_payback_years: number | null;
  total_roi: number | null;
  annualized_roi: number | null;
}

export interface ProjectResponse extends ProjectCreate {
  id: string;
  is_locked?: boolean;
  config_hash?: string | null;
  created_at: string;
  updated_at: string;
  latest_summary?: ValuationSummary | null;
}

export interface CashFlowPeriodRow {
  period: number;
  label: string;
  gross_benefit: number;
  operating_cost: number;
  ebitda: number;
  depreciation: number;
  ebit: number;
  tax: number;
  nopat: number;
  capex_outflow: number;
  delta_working_capital: number;
  terminal_value: number;
  net_cash_flow: number;
  discount_factor: number;
  present_value: number;
  cumulative_cash_flow: number;
  cumulative_present_value: number;
  notes?: string | null;
}

export interface NpvProfilePoint {
  rate: number;
  npv: number;
}

export interface ValuationResult extends ValuationSummary {
  pv_of_inflows: number;
  pv_of_outflows: number;
  irr_roots: number[];
  sign_changes_count: number;
  irr_warning: string | null;
  mirr_finance_rate: number;
  mirr_reinvestment_rate: number;
  npv_profile: NpvProfilePoint[];
  cash_flows: CashFlowPeriodRow[];
  warnings?: string[];
}

export interface ProjectDetailResponse extends ProjectResponse {
  valuation?: ValuationResult | null;
}

export interface ImportCashflowsResponse {
  project_id: string;
  imported_rows: number;
  sanitized_cells: number;
  warnings: string[];
  annual_overrides: YearOverride[];
  valuation: ValuationResult;
  project: ProjectDetailResponse;
}

export interface WaccInput {
  risk_free_rate: number;
  beta: number;
  equity_risk_premium: number;
  size_or_specific_premium: number;
  pre_tax_cost_of_debt: number;
  tax_rate: number;
  equity_weight: number;
  debt_weight: number;
  market_value_equity?: number | null;
  market_value_debt?: number | null;
  project_risk_adjustment: number;
}

export interface WaccResult extends WaccInput {
  cost_of_equity: number;
  after_tax_cost_of_debt: number;
  wacc: number;
  recommended_hurdle_rate: number;
  warnings?: string[];
}

export interface WaccSaveRequest extends WaccInput {
  apply_as_hurdle_rate?: boolean;
}

export interface ScenarioItemInput {
  name: string;
  probability: number;
  annual_gross_savings?: number | null;
  annual_operating_cost?: number | null;
  initial_outlay?: number | null;
  discount_rate?: number | null;
  residual_value?: number | null;
  horizon_years?: number | null;
  savings_realization_pct?: number | null;
  implementation_delay_months?: number | null;
  revenue_growth_rate?: number | null;
  notes?: string | null;
}

export interface ScenarioItemResult extends ScenarioItemInput {
  id: string;
  valuation: ValuationSummary;
}

export interface ScenarioAnalysisResponse {
  project_id: string;
  scenarios: ScenarioItemResult[];
  expected_npv: number;
  npv_std_dev: number;
  npv_coefficient_of_variation: number | null;
  probability_sum: number;
}

export type SensitivityVariableKey =
  | "annual_gross_savings"
  | "annual_operating_cost"
  | "initial_outlay"
  | "discount_rate"
  | "residual_value"
  | "horizon_years"
  | "savings_realization_pct"
  | "revenue_growth_rate"
  | "implementation_delay_months";

export interface TornadoRequest {
  variation_pct?: number;
  variables?: SensitivityVariableKey[];
}

export interface TornadoItem {
  variable_key: SensitivityVariableKey;
  variable_label: string;
  base_input: number;
  low_input: number;
  high_input: number;
  low_npv: number;
  high_npv: number;
  base_npv: number;
  swing_abs: number;
}

export interface TornadoResponse {
  project_id?: string;
  base_npv?: number;
  variation_pct?: number;
  items: TornadoItem[];
}

export interface TwoWaySensitivityRequest {
  x_variable: SensitivityVariableKey;
  y_variable: SensitivityVariableKey;
  x_values: number[];
  y_values: number[];
}

export interface TwoWaySensitivityResponse {
  x_variable: SensitivityVariableKey;
  y_variable: SensitivityVariableKey;
  x_values: number[];
  y_values: number[];
  npv_matrix: number[][];
  irr_matrix: (number | null)[][];
}

export interface BreakEvenItem {
  variable_key: SensitivityVariableKey;
  variable_label: string;
  base_value: number;
  break_even_value: number | null;
  margin_of_safety_pct: number | null;
  achieved: boolean;
  interpretation: string;
}

export interface BreakEvenResponse {
  project_id?: string;
  items: BreakEvenItem[];
}

export type MonteCarloVariableKey =
  | "annual_gross_savings"
  | "annual_operating_cost"
  | "initial_outlay"
  | "discount_rate"
  | "residual_value"
  | "revenue_growth_rate"
  | "implementation_delay_months";

export interface DistributionSpec {
  variable_key: MonteCarloVariableKey;
  distribution: DistributionType;
  params: {
    min?: number;
    mode?: number;
    max?: number;
    mean?: number;
    std?: number;
  };
}

export interface MonteCarloRequest {
  iterations: number;
  seed: number;
  bins: number;
  distributions: DistributionSpec[];
  correlation_matrix?: number[][] | null;
}

export interface MonteCarloResponse {
  project_id: string;
  iterations: number;
  seed: number;
  hurdle_rate: number;
  correlation_mode: CorrelationMode;
  disclaimer: string;
  mean_npv: number;
  median_npv: number;
  std_npv: number;
  min_npv: number;
  max_npv: number;
  prob_npv_positive: number;
  prob_irr_above_hurdle: number;
  var_5_pct: number;
  cvar_5_pct: number;
  percentiles: {
    p5: number;
    p10: number;
    p25: number;
    p50: number;
    p75: number;
    p90: number;
    p95: number;
  };
  histogram: {
    bin_start: number;
    bin_end: number;
    count: number;
    density: number;
  }[];
  cdf_curve: {
    value: number;
    cumulative_prob: number;
  }[];
}

export type IrrLabCaseId =
  | "multiple_roots"
  | "no_real_irr"
  | "scale_disparity"
  | "timing_crossover"
  | "reinvestment_assumption"
  | "negative_irr"
  | "npv_irr_ranking_conflict";

export interface IrrLabOptionResult {
  label: string;
  cash_flows: number[];
  valuation: ValuationResult;
}

export interface IrrLabCaseResult {
  case_id: IrrLabCaseId;
  title: string;
  academic_concept: string;
  discount_rate: number;
  options: IrrLabOptionResult[];
  crossover_rate: number | null;
  incremental_cash_flows?: number[] | null;
  incremental_valuation?: ValuationResult | null;
  naive_irr_choice: string;
  npv_recommended_choice: string;
  explanation: string;
}

export interface IrrLabCustomRequest {
  label?: string;
  cash_flows: number[];
  discount_rate: number;
  finance_rate?: number | null;
  reinvestment_rate?: number | null;
  comparison_cash_flows?: number[] | null;
  comparison_label?: string | null;
}

export interface DecisionPreferences {
  max_payback_years?: number | null;
  max_negative_npv_prob?: number | null;
  npv_breakeven_tolerance?: number | null;
  min_pi?: number | null;
}

export interface DecisionCriterion {
  key: string;
  label: string;
  actual_display: string;
  threshold_display: string;
  passed: boolean;
  weight: number;
  score: number;
  rationale: string;
}

export interface DecisionRecommendation {
  project_id: string;
  verdict: DecisionVerdict;
  status_label: DecisionStatusLabel;
  confidence_score: number;
  headline: string;
  executive_rationale: string;
  criteria: DecisionCriterion[];
  contradictory_indicators: string[];
  assumptions_impacting_decision: string[];
  key_risks: string[];
  recommended_actions: string[];
  disclaimer: string;
}

export interface CompareProjectEntry {
  project: ProjectResponse;
  valuation: ValuationResult;
}

export interface IncrementalPairComparison {
  base_project_id: string;
  challenger_project_id: string;
  base_project_name: string;
  challenger_project_name: string;
  incremental_cash_flows: number[];
  incremental_valuation: ValuationResult;
  crossover_rate: number | null;
  ranking_conflict: boolean;
  explanation: string;
}

export interface CompareProjectsResponse {
  projects: CompareProjectEntry[];
  best_npv_project_id: string | null;
  best_irr_project_id: string | null;
  ranking_conflict_detected: boolean;
  incremental_comparisons: IncrementalPairComparison[];
  notes: string[];
}

export interface ResearchSummaryResponse {
  available: boolean;
  generated_at?: string | null;
  academic_context?: Record<string, string>;
  base_case_results?: Record<string, unknown> | null;
  detailed_case_results?: Record<string, unknown> | null;
  scenario_results?: Record<string, unknown>[] | null;
  breakeven_results?: Record<string, unknown> | null;
  monte_carlo_summary?: Record<string, unknown> | null;
  irr_limitation_results?: Record<string, unknown>[] | Record<string, unknown> | null;
  final_recommendation?: Record<string, unknown> | null;
  reconciliation_report?: Record<string, unknown> | null;
  figures?: string[];
}

export interface HealthResponse {
  status: string;
  app?: string;
  version?: string;
  database?: string;
}

export interface ApiErrorDetail {
  field?: string;
  reason?: string;
}

export interface ApiErrorEnvelope {
  error: {
    code: string;
    message: string;
    details?: ApiErrorDetail[];
  };
}
