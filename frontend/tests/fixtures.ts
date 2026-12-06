import { defaultBenchmarkAssumptions } from "../src/schemas/forms";
import type {
  BreakEvenResponse,
  DecisionRecommendation,
  IrrLabCaseResult,
  MonteCarloResponse,
  ProjectDetailResponse,
  ProjectResponse,
  ResearchSummaryResponse,
  ScenarioAnalysisResponse,
  TornadoResponse,
  TwoWaySensitivityResponse,
  ValuationResult,
  WaccResult,
} from "../src/types/domain";

export const BENCHMARK_ID = "11111111-1111-1111-1111-111111111111";
export const ALT_ID = "22222222-2222-2222-2222-222222222222";

export const benchmarkValuation: ValuationResult = {
  discount_rate: 0.12,
  npv: 203582.151759,
  irr: 0.15238237,
  irr_status: "single_root",
  mirr: 0.1376,
  profitability_index: 1.08143286,
  simple_payback_years: 3.33333333,
  discounted_payback_years: 4.49,
  total_roi: 0.5,
  annualized_roi: 0.1,
  pv_of_inflows: 2703582.151759,
  pv_of_outflows: 2500000,
  irr_roots: [0.15238237],
  sign_changes_count: 1,
  irr_warning: null,
  mirr_finance_rate: 0.12,
  mirr_reinvestment_rate: 0.12,
  npv_profile: [
    { rate: 0.0, npv: 1250000 },
    { rate: 0.06, npv: 659272.84 },
    { rate: 0.12, npv: 203582.151759 },
    { rate: 0.15238237, npv: 0 },
    { rate: 0.2, npv: -257039.61 },
  ],
  cash_flows: [
    {
      period: 0,
      label: "Year 0",
      gross_benefit: 0,
      operating_cost: 0,
      ebitda: 0,
      depreciation: 0,
      ebit: 0,
      tax: 0,
      nopat: 0,
      capex_outflow: 2500000,
      delta_working_capital: 0,
      terminal_value: 0,
      net_cash_flow: -2500000,
      discount_factor: 1,
      present_value: -2500000,
      cumulative_cash_flow: -2500000,
      cumulative_present_value: -2500000,
    },
    ...Array.from({ length: 5 }, (_, i) => {
      const period = i + 1;
      const df = 1 / Math.pow(1.12, period);
      const pv = 750000 * df;
      return {
        period,
        label: `Year ${period}`,
        gross_benefit: 900000,
        operating_cost: 150000,
        ebitda: 750000,
        depreciation: 0,
        ebit: 750000,
        tax: 0,
        nopat: 750000,
        capex_outflow: 0,
        delta_working_capital: 0,
        terminal_value: 0,
        net_cash_flow: 750000,
        discount_factor: df,
        present_value: pv,
        cumulative_cash_flow: -2500000 + 750000 * period,
        cumulative_present_value: -2500000 + pv * period,
      };
    }),
  ],
};

export const pessimisticValuation: ValuationResult = {
  ...benchmarkValuation,
  npv: -697611.898827,
  irr: 0.0,
  irr_status: "single_root",
  profitability_index: 0.720955,
  simple_payback_years: 5.0,
  discounted_payback_years: null,
};

export const benchmarkProject: ProjectDetailResponse = {
  id: BENCHMARK_ID,
  name: "Pricing Operations Automation (Simplified Benchmark)",
  code: "BENCH-MODE-A",
  category: "Operations Automation",
  description:
    "Canonical hypothetical financial services pricing automation benchmark.",
  organization_label: "Hypothetical Financial Services Organization",
  is_hypothetical: true,
  is_benchmark: true,
  tags: ["benchmark", "hypothetical", "npv", "irr"],
  assumptions: defaultBenchmarkAssumptions,
  created_at: "2026-12-06T12:00:00Z",
  updated_at: "2026-12-06T12:00:00Z",
  latest_summary: benchmarkValuation,
  valuation: benchmarkValuation,
};

export const altProject: ProjectResponse = {
  ...benchmarkProject,
  id: ALT_ID,
  name: "Pricing Automation (Mode B Detailed FCF)",
  code: "BENCH-MODE-B",
  is_benchmark: false,
  assumptions: {
    ...defaultBenchmarkAssumptions,
    mode: "mode_b_detailed_fcf",
  },
};

export const mockScenarios: ScenarioAnalysisResponse = {
  project_id: BENCHMARK_ID,
  scenarios: [
    {
      id: "sc-pess",
      name: "Pessimistic",
      probability: 0.25,
      annual_gross_savings: 650000,
      valuation: {
        ...benchmarkValuation,
        npv: -697611.898827,
        irr: 0.0,
        profitability_index: 0.720955,
      },
    },
    {
      id: "sc-base",
      name: "Base",
      probability: 0.5,
      annual_gross_savings: 900000,
      valuation: benchmarkValuation,
    },
    {
      id: "sc-opt",
      name: "Optimistic",
      probability: 0.25,
      annual_gross_savings: 1150000,
      valuation: {
        ...benchmarkValuation,
        npv: 1104776.202345,
        irr: 0.2865,
        profitability_index: 1.44191,
      },
    },
  ],
  expected_npv: 203582.15,
  npv_std_dev: 637240.0,
  npv_coefficient_of_variation: 3.13,
  probability_sum: 1.0,
};

export const mockDecision: DecisionRecommendation = {
  project_id: BENCHMARK_ID,
  verdict: "APPROVE",
  status_label: "Financially Viable",
  confidence_score: 84.5,
  headline: "Recommend Approval — Positive NPV and IRR Above Hurdle Rate",
  executive_rationale:
    "NPV of ₹2,03,582.15 exceeds zero and IRR (15.24%) exceeds the 12.00% hurdle rate.",
  criteria: [
    {
      key: "npv",
      label: "Net Present Value > 0",
      actual_display: "₹2,03,582.15",
      threshold_display: "> ₹10,000.00",
      passed: true,
      weight: 0.35,
      score: 90,
      rationale: "Creates positive present wealth above 12% cost of capital.",
    },
    {
      key: "irr_spread",
      label: "IRR / MIRR Spread Over Hurdle",
      actual_display: "15.24%",
      threshold_display: "> 12.00%",
      passed: true,
      weight: 0.25,
      score: 82,
      rationale: "+324 bps spread over corporate hurdle rate.",
    },
  ],
  contradictory_indicators: [],
  assumptions_impacting_decision: ["Annual gross savings of ₹9,00,000/yr"],
  key_risks: ["Savings realization shortfall below ₹8,43,524.33 break-even threshold."],
  recommended_actions: ["Track quarterly gross savings realization against ₹9,00,000 target."],
  disclaimer:
    "Decision recommendation reflects modeled hypothetical assumptions and deterministic/probabilistic inputs.",
};

export const mockMonteCarlo: MonteCarloResponse = {
  project_id: BENCHMARK_ID,
  iterations: 5000,
  seed: 42,
  hurdle_rate: 0.12,
  correlation_mode: "independent",
  disclaimer:
    "Probabilities are conditional on assumed parametric input distributions.",
  mean_npv: 201250,
  median_npv: 203500,
  std_npv: 410000,
  min_npv: -1050000,
  max_npv: 1450000,
  prob_npv_positive: 0.72,
  prob_irr_above_hurdle: 0.72,
  var_5_pct: -450000,
  cvar_5_pct: -620000,
  percentiles: {
    p5: -450000,
    p10: -310000,
    p25: -75000,
    p50: 203500,
    p75: 480000,
    p90: 740000,
    p95: 890000,
  },
  histogram: [
    { bin_start: -500000, bin_end: 0, count: 1400, density: 0.28 },
    { bin_start: 0, bin_end: 500000, count: 2600, density: 0.52 },
    { bin_start: 500000, bin_end: 1000000, count: 1000, density: 0.2 },
  ],
  cdf_curve: [
    { value: -450000, cumulative_prob: 0.05 },
    { value: 0, cumulative_prob: 0.28 },
    { value: 203500, cumulative_prob: 0.5 },
    { value: 890000, cumulative_prob: 0.95 },
  ],
};

export const mockWacc: WaccResult = {
  risk_free_rate: 0.07,
  beta: 1.1,
  equity_risk_premium: 0.065,
  size_or_specific_premium: 0.01,
  pre_tax_cost_of_debt: 0.09,
  tax_rate: 0.25,
  equity_weight: 0.7,
  debt_weight: 0.3,
  market_value_equity: null,
  market_value_debt: null,
  project_risk_adjustment: 0,
  cost_of_equity: 0.1515,
  after_tax_cost_of_debt: 0.0675,
  wacc: 0.1263,
  recommended_hurdle_rate: 0.1263,
  warnings: [],
};

export const mockTornado: TornadoResponse = {
  items: [
    {
      variable_key: "annual_gross_savings",
      variable_label: "Annual Gross Savings",
      base_input: 900000,
      low_input: 720000,
      high_input: 1080000,
      low_npv: -445277.6,
      high_npv: 852441.9,
      base_npv: 203582.15,
      swing_abs: 1297719.5,
    },
  ],
};

export const mockTwoWay: TwoWaySensitivityResponse = {
  x_variable: "annual_gross_savings",
  y_variable: "discount_rate",
  x_values: [750000, 900000, 1050000],
  y_values: [0.1, 0.12, 0.14],
  npv_matrix: [
    [-225000, 343589, 912178],
    [-337000, 203582, 744000],
    [-440000, 74811, 589000],
  ],
  irr_matrix: [
    [0.07, 0.1524, 0.22],
    [0.07, 0.1524, 0.22],
    [0.07, 0.1524, 0.22],
  ],
};

export const mockBreakEven: BreakEvenResponse = {
  items: [
    {
      variable_key: "annual_gross_savings",
      variable_label: "Annual Gross Savings",
      base_value: 900000,
      break_even_value: 843524.33,
      margin_of_safety_pct: 0.06275,
      achieved: true,
      interpretation: "Gross savings may fall 6.28% before NPV reaches zero.",
    },
  ],
};

export const mockIrrCases: IrrLabCaseResult[] = [
  {
    case_id: "multiple_roots",
    title: "Multiple Real IRRs",
    academic_concept: "Descartes' Rule of Signs on Non-Conventional Cash Flows",
    discount_rate: 0.12,
    options: [
      {
        label: "Non-Conventional Project [-100, +230, -132]",
        cash_flows: [-100, 230, -132],
        valuation: {
          ...benchmarkValuation,
          npv: 0.13,
          irr: null,
          irr_status: "multiple_roots",
          irr_roots: [0.1, 0.2],
          sign_changes_count: 2,
          irr_warning: "Multiple real IRRs detected (10.00%, 20.00%).",
        },
      },
    ],
    crossover_rate: null,
    naive_irr_choice: "Ambiguous (both 10% and 20% satisfy NPV=0)",
    npv_recommended_choice: "Evaluate NPV directly at 12% hurdle (+0.13)",
    explanation: "Two sign changes yield two real roots at 10% and 20%.",
  },
  {
    case_id: "no_real_irr",
    title: "No Real IRR",
    academic_concept: "Strict Positive/Negative Polynomial Bounds",
    discount_rate: 0.12,
    options: [
      {
        label: "All-Positive Stream",
        cash_flows: [100, 200, 300],
        valuation: {
          ...benchmarkValuation,
          npv: 517.7,
          irr: null,
          irr_status: "no_real_root",
          irr_roots: [],
          sign_changes_count: 0,
          irr_warning: "No real IRR exists.",
        },
      },
    ],
    crossover_rate: null,
    naive_irr_choice: "Undefined",
    npv_recommended_choice: "Accept based on positive NPV",
    explanation: "Zero sign changes means NPV never crosses zero.",
  },
];

export const mockResearchSummary: ResearchSummaryResponse = {
  available: true,
  generated_at: "2026-12-06T12:00:00Z",
  academic_context: {
    institution: "Manipal Academy of Higher Education (MAHE)",
    course: "MBO649 — Track 2B",
    student: "Sweta Kumari",
  },
  base_case_results: {
    npv: 203582.15,
    irr: 0.15238237,
    profitability_index: 1.08143286,
    simple_payback_years: 3.333333,
  },
  detailed_case_results: {
    npv: 145210.42,
    irr: 0.1412,
    profitability_index: 1.058,
    simple_payback_years: 3.65,
  },
  figures: ["cash_flow_profile.png", "tornado_sensitivity.png"],
};
