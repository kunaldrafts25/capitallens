import { z } from "zod";
import type { ProjectAssumptions, ProjectCreate, WaccInput } from "../types/domain";
import { decimalToPercentInput, percentInputToDecimal } from "../utils/format";

/**
 * Form schema where all rate/percentage inputs are validated in UI percentage units (e.g. 12 = 12%)
 * and explicitly converted to wire decimals (0.12) on submission.
 */
export const projectAssumptionsFormSchema = z.object({
  mode: z.enum(["mode_a_direct", "mode_b_detailed_fcf"]),
  currency: z.enum(["INR", "USD", "EUR", "GBP"]),
  horizon_years: z.number().int().min(1, "Horizon must be at least 1 year").max(30, "Max 30 years"),
  initial_outlay: z.number().min(0, "Initial outlay cannot be negative"),
  one_time_implementation_cost_y0: z.number().min(0, "Cannot be negative"),

  software_license_cost: z.number().min(0, "Cannot be negative"),
  infrastructure_cost: z.number().min(0, "Cannot be negative"),
  implementation_cost: z.number().min(0, "Cannot be negative"),
  training_cost: z.number().min(0, "Cannot be negative"),

  discount_rate_pct: z
    .number()
    .gt(-99, "Discount rate must be above -99%")
    .max(500, "Discount rate cannot exceed 500%"),
  reinvestment_rate_pct: z.number().gt(-99).max(500).nullable(),
  finance_rate_pct: z.number().gt(-99).max(500).nullable(),

  annual_gross_savings: z.number().min(0, "Cannot be negative"),
  annual_operating_cost: z.number().min(0, "Cannot be negative"),
  residual_value: z.number(),

  additional_annual_revenue: z.number().min(0, "Cannot be negative"),
  savings_realization_pct_ui: z.number().min(0, "0% min").max(200, "Max 200%"),
  implementation_delay_months: z.number().int().min(0).max(24),
  replacement_capex_year: z.number().int().min(1).max(30).nullable(),
  replacement_capex_amount: z.number().min(0),
  initial_working_capital: z.number().min(0),
  allow_negative_tax_shield: z.boolean(),
  price_basis: z.enum(["nominal", "real"]),
  inflation_rate_pct: z.number().min(-50).max(100),

  revenue_growth_rate_pct: z.number().min(-50).max(200),
  cost_inflation_rate_pct: z.number().min(-50).max(200),
  tax_rate_pct: z.number().min(0, "Tax rate min 0%").max(100, "Tax rate max 100%"),
  depreciation_method: z.enum(["straight_line", "wdv"]),
  depreciable_base: z.number().min(0).nullable(),
  useful_life_years: z.number().int().min(1).max(50).nullable(),
  wdv_rate_pct: z.number().gt(0).lt(100),
  working_capital_pct_ui: z.number().min(0).max(100),
  recover_working_capital_at_end: z.boolean(),
});

export type ProjectAssumptionsFormValues = z.infer<typeof projectAssumptionsFormSchema>;

export const projectMetaFormSchema = z.object({
  name: z.string().trim().min(2, "Project name is required").max(140),
  code: z.string().trim().max(40).optional().nullable(),
  category: z.string().trim().min(2, "Category is required").max(80),
  description: z.string().trim().min(5, "Description is required").max(1000),
  organization_label: z.string().trim().min(2).max(140),
  is_hypothetical: z.boolean(),
  tags_text: z.string().max(240),
});

export type ProjectMetaFormValues = z.infer<typeof projectMetaFormSchema>;

export function assumptionsToFormValues(a: ProjectAssumptions): ProjectAssumptionsFormValues {
  return {
    mode: a.mode,
    currency: a.currency,
    horizon_years: a.horizon_years,
    initial_outlay: a.initial_outlay,
    one_time_implementation_cost_y0: a.one_time_implementation_cost_y0,
    software_license_cost: a.software_license_cost,
    infrastructure_cost: a.infrastructure_cost,
    implementation_cost: a.implementation_cost,
    training_cost: a.training_cost,
    discount_rate_pct: decimalToPercentInput(a.discount_rate, 4),
    reinvestment_rate_pct:
      a.reinvestment_rate != null ? decimalToPercentInput(a.reinvestment_rate, 4) : null,
    finance_rate_pct:
      a.finance_rate != null ? decimalToPercentInput(a.finance_rate, 4) : null,
    annual_gross_savings: a.annual_gross_savings,
    annual_operating_cost: a.annual_operating_cost,
    residual_value: a.residual_value,
    additional_annual_revenue: a.additional_annual_revenue,
    savings_realization_pct_ui: decimalToPercentInput(a.savings_realization_pct, 2),
    implementation_delay_months: a.implementation_delay_months,
    replacement_capex_year: a.replacement_capex_year ?? null,
    replacement_capex_amount: a.replacement_capex_amount,
    initial_working_capital: a.initial_working_capital,
    allow_negative_tax_shield: a.allow_negative_tax_shield,
    price_basis: a.price_basis,
    inflation_rate_pct: decimalToPercentInput(a.inflation_rate, 2),
    revenue_growth_rate_pct: decimalToPercentInput(a.revenue_growth_rate, 2),
    cost_inflation_rate_pct: decimalToPercentInput(a.cost_inflation_rate, 2),
    tax_rate_pct: decimalToPercentInput(a.tax_rate, 2),
    depreciation_method: a.depreciation_method,
    depreciable_base: a.depreciable_base ?? null,
    useful_life_years: a.useful_life_years ?? null,
    wdv_rate_pct: decimalToPercentInput(a.wdv_rate || 0.25, 2),
    working_capital_pct_ui: decimalToPercentInput(a.working_capital_pct_of_savings, 2),
    recover_working_capital_at_end: a.recover_working_capital_at_end,
  };
}

export function formValuesToAssumptions(
  values: ProjectAssumptionsFormValues,
  existingOverrides: ProjectAssumptions["annual_overrides"] = [],
): ProjectAssumptions {
  return {
    mode: values.mode,
    currency: values.currency,
    horizon_years: values.horizon_years,
    initial_outlay: values.initial_outlay,
    one_time_implementation_cost_y0: values.one_time_implementation_cost_y0,
    software_license_cost: values.software_license_cost,
    infrastructure_cost: values.infrastructure_cost,
    implementation_cost: values.implementation_cost,
    training_cost: values.training_cost,
    discount_rate: percentInputToDecimal(values.discount_rate_pct),
    reinvestment_rate:
      values.reinvestment_rate_pct !== null
        ? percentInputToDecimal(values.reinvestment_rate_pct)
        : null,
    finance_rate:
      values.finance_rate_pct !== null ? percentInputToDecimal(values.finance_rate_pct) : null,
    annual_gross_savings: values.annual_gross_savings,
    annual_operating_cost: values.annual_operating_cost,
    residual_value: values.residual_value,
    additional_annual_revenue: values.additional_annual_revenue,
    savings_realization_pct: percentInputToDecimal(values.savings_realization_pct_ui),
    implementation_delay_months: values.implementation_delay_months,
    replacement_capex_year: values.replacement_capex_year,
    replacement_capex_amount: values.replacement_capex_amount,
    initial_working_capital: values.initial_working_capital,
    allow_negative_tax_shield: values.allow_negative_tax_shield,
    price_basis: values.price_basis,
    inflation_rate: percentInputToDecimal(values.inflation_rate_pct),
    revenue_growth_rate: percentInputToDecimal(values.revenue_growth_rate_pct),
    cost_inflation_rate: percentInputToDecimal(values.cost_inflation_rate_pct),
    tax_rate: percentInputToDecimal(values.tax_rate_pct),
    depreciation_method: values.depreciation_method,
    depreciable_base: values.depreciable_base,
    useful_life_years: values.useful_life_years,
    wdv_rate: percentInputToDecimal(values.wdv_rate_pct),
    working_capital_pct_of_savings: percentInputToDecimal(values.working_capital_pct_ui),
    recover_working_capital_at_end: values.recover_working_capital_at_end,
    annual_overrides: existingOverrides,
  };
}

export const defaultBenchmarkAssumptions: ProjectAssumptions = {
  mode: "mode_a_direct",
  currency: "INR",
  horizon_years: 5,
  initial_outlay: 2500000,
  one_time_implementation_cost_y0: 0,
  software_license_cost: 900000,
  infrastructure_cost: 500000,
  implementation_cost: 800000,
  training_cost: 300000,
  discount_rate: 0.12,
  reinvestment_rate: null,
  finance_rate: null,
  annual_gross_savings: 900000,
  annual_operating_cost: 150000,
  residual_value: 0,
  additional_annual_revenue: 0,
  savings_realization_pct: 1.0,
  implementation_delay_months: 0,
  replacement_capex_year: null,
  replacement_capex_amount: 0,
  initial_working_capital: 0,
  allow_negative_tax_shield: false,
  price_basis: "nominal",
  inflation_rate: 0,
  revenue_growth_rate: 0,
  cost_inflation_rate: 0,
  tax_rate: 0.25,
  depreciation_method: "straight_line",
  depreciable_base: null,
  useful_life_years: null,
  wdv_rate: 0.25,
  working_capital_pct_of_savings: 0,
  recover_working_capital_at_end: true,
  annual_overrides: [],
};

export function createProjectTemplate(overrides?: Partial<ProjectCreate>): ProjectCreate {
  return {
    name: "New Capital Investment Proposal",
    code: null,
    category: "Operations Automation",
    description:
      "Hypothetical financial feasibility model evaluating automation investment returns.",
    organization_label: "Hypothetical Financial Services Organization",
    is_hypothetical: true,
    is_benchmark: false,
    tags: ["automation", "hypothetical"],
    assumptions: { ...defaultBenchmarkAssumptions },
    ...overrides,
  };
}

export const waccFormSchema = z
  .object({
    risk_free_rate_pct: z.number().min(0).max(50),
    beta: z.number().min(-2).max(5),
    equity_risk_premium_pct: z.number().min(0).max(40),
    size_or_specific_premium_pct: z.number().min(-10).max(40),
    pre_tax_cost_of_debt_pct: z.number().min(0).max(60),
    tax_rate_pct: z.number().min(0).max(100),
    equity_weight_pct: z.number().min(0).max(100),
    debt_weight_pct: z.number().min(0).max(100),
    market_value_equity: z.number().min(0).nullable(),
    market_value_debt: z.number().min(0).nullable(),
    project_risk_adjustment_pct: z.number().min(-20).max(40),
  })
  .refine(
    (v) => Math.abs(v.equity_weight_pct + v.debt_weight_pct - 100) <= 0.05,
    {
      message: "Equity weight + Debt weight must sum to 100%.",
      path: ["equity_weight_pct"],
    },
  );

export type WaccFormValues = z.infer<typeof waccFormSchema>;

export function waccInputToForm(w: WaccInput): WaccFormValues {
  return {
    risk_free_rate_pct: decimalToPercentInput(w.risk_free_rate, 3),
    beta: w.beta,
    equity_risk_premium_pct: decimalToPercentInput(w.equity_risk_premium, 3),
    size_or_specific_premium_pct: decimalToPercentInput(w.size_or_specific_premium, 3),
    pre_tax_cost_of_debt_pct: decimalToPercentInput(w.pre_tax_cost_of_debt, 3),
    tax_rate_pct: decimalToPercentInput(w.tax_rate, 2),
    equity_weight_pct: decimalToPercentInput(w.equity_weight, 2),
    debt_weight_pct: decimalToPercentInput(w.debt_weight, 2),
    market_value_equity: w.market_value_equity ?? null,
    market_value_debt: w.market_value_debt ?? null,
    project_risk_adjustment_pct: decimalToPercentInput(w.project_risk_adjustment, 2),
  };
}

export function waccFormToInput(v: WaccFormValues): WaccInput {
  return {
    risk_free_rate: percentInputToDecimal(v.risk_free_rate_pct),
    beta: v.beta,
    equity_risk_premium: percentInputToDecimal(v.equity_risk_premium_pct),
    size_or_specific_premium: percentInputToDecimal(v.size_or_specific_premium_pct),
    pre_tax_cost_of_debt: percentInputToDecimal(v.pre_tax_cost_of_debt_pct),
    tax_rate: percentInputToDecimal(v.tax_rate_pct),
    equity_weight: percentInputToDecimal(v.equity_weight_pct),
    debt_weight: percentInputToDecimal(v.debt_weight_pct),
    market_value_equity: v.market_value_equity,
    market_value_debt: v.market_value_debt,
    project_risk_adjustment: percentInputToDecimal(v.project_risk_adjustment_pct),
  };
}

export const decisionPreferencesSchema = z.object({
  max_payback_years: z.number().min(0.5).max(30),
  max_negative_npv_prob_pct: z.number().min(0).max(100),
  npv_breakeven_tolerance: z.number().min(0).max(10000000),
  min_pi: z.number().min(0.1).max(10),
});

export type DecisionPreferencesFormValues = z.infer<typeof decisionPreferencesSchema>;
