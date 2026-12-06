import { describe, expect, it } from "vitest";
import {
  assumptionsToFormValues,
  decisionPreferencesSchema,
  defaultBenchmarkAssumptions,
  formValuesToAssumptions,
  projectAssumptionsFormSchema,
  projectMetaFormSchema,
  waccFormSchema,
  waccFormToInput,
  waccInputToForm,
} from "../src/schemas/forms";

describe("Zod Form Validation & Rate Round-Trip Conversions", () => {
  it("converts ProjectAssumptions decimals <-> UI percentages cleanly", () => {
    const formValues = assumptionsToFormValues(defaultBenchmarkAssumptions);
    expect(formValues.discount_rate_pct).toBe(12);
    expect(formValues.tax_rate_pct).toBe(25);
    expect(formValues.savings_realization_pct_ui).toBe(100);

    const parsed = projectAssumptionsFormSchema.safeParse(formValues);
    expect(parsed.success).toBe(true);

    const roundTrip = formValuesToAssumptions(formValues);
    expect(roundTrip.discount_rate).toBeCloseTo(0.12, 8);
    expect(roundTrip.tax_rate).toBeCloseTo(0.25, 8);
    expect(roundTrip.savings_realization_pct).toBeCloseTo(1.0, 8);
  });

  it("rejects invalid project assumption bounds", () => {
    const invalid = {
      ...assumptionsToFormValues(defaultBenchmarkAssumptions),
      initial_outlay: -100,
      discount_rate_pct: -120,
      horizon_years: 0,
    };
    const res = projectAssumptionsFormSchema.safeParse(invalid);
    expect(res.success).toBe(false);
    if (!res.success) {
      const fields = res.error.issues.map((i) => i.path[0]);
      expect(fields).toContain("initial_outlay");
      expect(fields).toContain("discount_rate_pct");
      expect(fields).toContain("horizon_years");
    }
  });

  it("enforces WACC equity + debt weights sum to 100%", () => {
    const valid = waccInputToForm({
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
    });
    expect(waccFormSchema.safeParse(valid).success).toBe(true);
    expect(waccFormToInput(valid).equity_weight).toBeCloseTo(0.7, 6);

    const invalidWeights = { ...valid, equity_weight_pct: 60, debt_weight_pct: 30 };
    const failed = waccFormSchema.safeParse(invalidWeights);
    expect(failed.success).toBe(false);
  });

  it("validates project metadata and decision preference tolerances", () => {
    expect(
      projectMetaFormSchema.safeParse({
        name: "Pricing Automation",
        code: "PA-01",
        category: "Automation",
        description: "Hypothetical pricing operations automation case study.",
        organization_label: "Hypothetical Financial Services Organization",
        is_hypothetical: true,
        tags_text: "npv, irr",
      }).success,
    ).toBe(true);

    expect(
      projectMetaFormSchema.safeParse({
        name: "",
        category: "A",
        description: "Too",
        organization_label: "X",
        is_hypothetical: true,
        tags_text: "",
      }).success,
    ).toBe(false);

    expect(
      decisionPreferencesSchema.safeParse({
        max_payback_years: 4,
        max_negative_npv_prob_pct: 25,
        npv_breakeven_tolerance: 10000,
        min_pi: 1.0,
      }).success,
    ).toBe(true);
  });
});
