import { zodResolver } from "@hookform/resolvers/zod";
import { RotateCcw, Save, Play } from "lucide-react";
import { useEffect, useState } from "react";
import { useForm, useWatch } from "react-hook-form";
import { useParams } from "react-router-dom";
import { HypotheticalNotice } from "../components/common/HypotheticalNotice";
import { NoProjectState } from "../components/common/NoProjectState";
import { Badge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  KpiTile,
} from "../components/ui/Card";
import { ErrorBanner } from "../components/ui/ErrorBanner";
import { CheckboxField, TextInput } from "../components/ui/Input";
import { LoadingState } from "../components/ui/LoadingState";
import { SelectField } from "../components/ui/Select";
import { useProjectContext } from "../context/ProjectContext";
import {
  usePreviewValuationMutation,
  useProjectQuery,
  useUpdateProjectMutation,
} from "../hooks/useCapitalLensQueries";
import {
  assumptionsToFormValues,
  defaultBenchmarkAssumptions,
  formValuesToAssumptions,
  projectAssumptionsFormSchema,
  type ProjectAssumptionsFormValues,
} from "../schemas/forms";
import type { ValuationResult } from "../types/domain";
import {
  formatCurrency,
  formatDecimalPercent,
  formatRatio,
  formatYears,
  getCurrencySymbol,
} from "../utils/format";

export function AssumptionsPage() {
  const { id } = useParams<{ id: string }>();
  const { activeProjectId } = useProjectContext();
  const projectId = id ?? activeProjectId ?? undefined;

  const projectQuery = useProjectQuery(projectId);
  const updateMutation = useUpdateProjectMutation(projectId ?? "");
  const previewMutation = usePreviewValuationMutation();

  const [previewResult, setPreviewResult] = useState<ValuationResult | null>(null);
  const [saveMessage, setSaveMessage] = useState<string | null>(null);

  const form = useForm<ProjectAssumptionsFormValues>({
    resolver: zodResolver(projectAssumptionsFormSchema),
    defaultValues: assumptionsToFormValues(defaultBenchmarkAssumptions),
  });

  useEffect(() => {
    if (projectQuery.data) {
      form.reset(assumptionsToFormValues(projectQuery.data.assumptions));
      setPreviewResult(projectQuery.data.valuation ?? null);
    }
  }, [projectQuery.data, form]);

  const mode = useWatch({ control: form.control, name: "mode" });
  const currency = useWatch({ control: form.control, name: "currency" });
  const depMethod = useWatch({ control: form.control, name: "depreciation_method" });
  const priceBasis = useWatch({ control: form.control, name: "price_basis" });

  const software = useWatch({ control: form.control, name: "software_license_cost" }) || 0;
  const infra = useWatch({ control: form.control, name: "infrastructure_cost" }) || 0;
  const impl = useWatch({ control: form.control, name: "implementation_cost" }) || 0;
  const training = useWatch({ control: form.control, name: "training_cost" }) || 0;
  const breakdownSum = software + infra + impl + training;

  if (!projectId) {
    return <NoProjectState />;
  }

  if (projectQuery.isLoading) {
    return <LoadingState label="Loading Project Assumptions Workspace..." />;
  }

  if (projectQuery.error || !projectQuery.data) {
    return (
      <ErrorBanner
        error={projectQuery.error ?? "Project not found"}
        onRetry={() => void projectQuery.refetch()}
      />
    );
  }

  const project = projectQuery.data;
  const symbol = getCurrencySymbol(currency);

  const handlePreview = form.handleSubmit(async (values) => {
    setSaveMessage(null);
    const payload = formValuesToAssumptions(values, project.assumptions.annual_overrides);
    const result = await previewMutation.mutateAsync(payload);
    setPreviewResult(result);
  });

  const handleSave = form.handleSubmit(async (values) => {
    setSaveMessage(null);
    const payload = formValuesToAssumptions(values, project.assumptions.annual_overrides);
    const updated = await updateMutation.mutateAsync({ assumptions: payload });
    setPreviewResult(updated.valuation ?? null);
    setSaveMessage("Assumptions saved and capital budgeting valuation recalculated.");
  });

  const numReg = (name: keyof ProjectAssumptionsFormValues) =>
    form.register(name, {
      setValueAs: (v) => (v === "" || v === null || v === undefined ? 0 : Number(v)),
    });

  const nullableNumReg = (name: keyof ProjectAssumptionsFormValues) =>
    form.register(name, {
      setValueAs: (v) => (v === "" || v === null || v === undefined ? null : Number(v)),
    });

  return (
    <div className="space-y-5">
      <HypotheticalNotice project={project} />

      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
              Project Assumptions Workspace
            </h1>
            <Badge variant={mode === "mode_a_direct" ? "navy" : "teal"}>
              {mode === "mode_a_direct" ? "Mode A: Direct" : "Mode B: Detailed FCF"}
            </Badge>
          </div>
          <p className="mt-1 text-sm text-slate-600 dark:text-slate-400">
            Configure capital outlay breakdown, hurdle rate, recurring benefits, tax/depreciation, and working capital parameters for <strong>{project.name}</strong>.
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          <Button
            variant="outline"
            size="sm"
            onClick={() => {
              form.reset(assumptionsToFormValues(project.assumptions));
              setSaveMessage(null);
            }}
          >
            <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
            Revert Changes
          </Button>
          <Button
            variant="outline"
            size="sm"
            loading={previewMutation.isPending}
            onClick={() => void handlePreview()}
          >
            <Play className="h-3.5 w-3.5" aria-hidden="true" />
            Preview Valuation
          </Button>
          <Button
            size="sm"
            loading={updateMutation.isPending}
            onClick={() => void handleSave()}
          >
            <Save className="h-3.5 w-3.5" aria-hidden="true" />
            Save &amp; Recalculate
          </Button>
        </div>
      </div>

      {updateMutation.error && <ErrorBanner error={updateMutation.error} />}
      {previewMutation.error && <ErrorBanner error={previewMutation.error} />}
      {saveMessage && (
        <div
          role="status"
          className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-xs font-medium text-emerald-900 dark:border-emerald-900/70 dark:bg-emerald-950/40 dark:text-emerald-200"
        >
          {saveMessage}
        </div>
      )}

      {/* Live Preview Strip */}
      {previewResult && (
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-5">
          <KpiTile
            label="Preview NPV"
            value={formatCurrency(previewResult.npv, currency, 2)}
            tone={previewResult.npv >= 0 ? "positive" : "negative"}
          />
          <KpiTile
            label="Preview IRR"
            value={formatDecimalPercent(previewResult.irr, 4)}
            tone={
              previewResult.irr !== null &&
              previewResult.irr >= previewResult.discount_rate
                ? "positive"
                : "warning"
            }
          />
          <KpiTile
            label="Preview MIRR"
            value={formatDecimalPercent(previewResult.mirr, 2)}
          />
          <KpiTile
            label="Profitability Index"
            value={formatRatio(previewResult.profitability_index, 4)}
          />
          <KpiTile
            label="Simple Payback"
            value={formatYears(previewResult.simple_payback_years)}
          />
        </div>
      )}

      <form className="space-y-5" onSubmit={(e) => e.preventDefault()}>
        {/* Section 1: Core Parameters */}
        <Card>
          <CardHeader>
            <div>
              <CardTitle>Core Modeling &amp; Hurdle Rate Parameters</CardTitle>
              <CardDescription>
                Rates are entered as percentages (e.g. 12 = 12%) and transmitted to the financial engine as decimals (0.12).
              </CardDescription>
            </div>
          </CardHeader>
          <CardContent className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <SelectField
              label="Cash Flow Engine Mode"
              options={[
                { value: "mode_a_direct", label: "Mode A — Direct Cash Flows" },
                { value: "mode_b_detailed_fcf", label: "Mode B — Detailed Unlevered FCF" },
              ]}
              {...form.register("mode")}
            />
            <SelectField
              label="Currency"
              options={[
                { value: "INR", label: "INR (₹)" },
                { value: "USD", label: "USD ($)" },
                { value: "EUR", label: "EUR (€)" },
                { value: "GBP", label: "GBP (£)" },
              ]}
              {...form.register("currency")}
            />
            <TextInput
              type="number"
              step={1}
              label="Horizon (Years)"
              error={form.formState.errors.horizon_years?.message}
              {...numReg("horizon_years")}
            />
            <TextInput
              type="number"
              step="0.01"
              label="Discount / Hurdle Rate (%)"
              suffix="%"
              error={form.formState.errors.discount_rate_pct?.message}
              {...numReg("discount_rate_pct")}
            />
            <TextInput
              type="number"
              step="0.01"
              label="MIRR Finance Rate (% optional)"
              suffix="%"
              placeholder="Defaults to hurdle"
              error={form.formState.errors.finance_rate_pct?.message}
              {...nullableNumReg("finance_rate_pct")}
            />
            <TextInput
              type="number"
              step="0.01"
              label="MIRR Reinvestment Rate (% optional)"
              suffix="%"
              placeholder="Defaults to hurdle"
              error={form.formState.errors.reinvestment_rate_pct?.message}
              {...nullableNumReg("reinvestment_rate_pct")}
            />
            <TextInput
              type="number"
              step="0.01"
              label="Residual / Salvage Value"
              prefix={symbol}
              error={form.formState.errors.residual_value?.message}
              {...numReg("residual_value")}
            />
            <TextInput
              type="number"
              step="0.01"
              label="One-Time Implementation Cost (Y0)"
              prefix={symbol}
              error={form.formState.errors.one_time_implementation_cost_y0?.message}
              {...numReg("one_time_implementation_cost_y0")}
            />
          </CardContent>
        </Card>

        {/* Section 2: Year 0 CapEx & Component Breakdown */}
        <Card>
          <CardHeader>
            <div>
              <CardTitle>Year 0 Capital Outlay &amp; Component Breakdown</CardTitle>
              <CardDescription>
                Initial Outlay is the canonical Year 0 CapEx total; component fields document how CapEx is allocated without double-counting.
              </CardDescription>
            </div>
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() => form.setValue("initial_outlay", breakdownSum, { shouldDirty: true })}
            >
              Sync Outlay to Sum ({formatCurrency(breakdownSum, currency, 0)})
            </Button>
          </CardHeader>
          <CardContent className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-5">
            <TextInput
              type="number"
              step="0.01"
              label="Initial Outlay (Canonical Y0)"
              prefix={symbol}
              error={form.formState.errors.initial_outlay?.message}
              {...numReg("initial_outlay")}
            />
            <TextInput
              type="number"
              step="0.01"
              label="Software Licenses"
              prefix={symbol}
              error={form.formState.errors.software_license_cost?.message}
              {...numReg("software_license_cost")}
            />
            <TextInput
              type="number"
              step="0.01"
              label="Infrastructure"
              prefix={symbol}
              error={form.formState.errors.infrastructure_cost?.message}
              {...numReg("infrastructure_cost")}
            />
            <TextInput
              type="number"
              step="0.01"
              label="Integration / Implementation"
              prefix={symbol}
              error={form.formState.errors.implementation_cost?.message}
              {...numReg("implementation_cost")}
            />
            <TextInput
              type="number"
              step="0.01"
              label="Training & Change Mgmt"
              prefix={symbol}
              error={form.formState.errors.training_cost?.message}
              {...numReg("training_cost")}
            />
          </CardContent>
        </Card>

        {/* Section 3: Recurring Cash Flow Drivers */}
        <Card>
          <CardHeader>
            <div>
              <CardTitle>Recurring Operating Savings, Revenue &amp; Opex</CardTitle>
              <CardDescription>
                Annual gross savings and ongoing operating costs before Year-specific overrides.
              </CardDescription>
            </div>
          </CardHeader>
          <CardContent className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
            <TextInput
              type="number"
              step="0.01"
              label="Annual Gross Savings"
              prefix={symbol}
              error={form.formState.errors.annual_gross_savings?.message}
              {...numReg("annual_gross_savings")}
            />
            <TextInput
              type="number"
              step="0.01"
              label="Annual Operating Cost (Opex)"
              prefix={symbol}
              error={form.formState.errors.annual_operating_cost?.message}
              {...numReg("annual_operating_cost")}
            />
            {mode === "mode_b_detailed_fcf" && (
              <TextInput
                type="number"
                step="0.01"
                label="Additional Annual Revenue"
                prefix={symbol}
                error={form.formState.errors.additional_annual_revenue?.message}
                {...numReg("additional_annual_revenue")}
              />
            )}
          </CardContent>
        </Card>

        {/* Section 4: Mode B Detailed FCF Controls */}
        {mode === "mode_b_detailed_fcf" && (
          <Card>
            <CardHeader>
              <div>
                <CardTitle>Mode B Detailed Unlevered Free Cash Flow Controls</CardTitle>
                <CardDescription>
                  Tax shield, depreciation schedule, realization ramp, working capital, inflation price basis, and replacement CapEx.
                </CardDescription>
              </div>
            </CardHeader>
            <CardContent className="space-y-5">
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
                <TextInput
                  type="number"
                  step="0.1"
                  label="Savings Realization (%)"
                  suffix="%"
                  error={form.formState.errors.savings_realization_pct_ui?.message}
                  {...numReg("savings_realization_pct_ui")}
                />
                <TextInput
                  type="number"
                  step={1}
                  label="Implementation Delay (Months)"
                  hint="0 to 24 months"
                  error={form.formState.errors.implementation_delay_months?.message}
                  {...numReg("implementation_delay_months")}
                />
                <TextInput
                  type="number"
                  step="0.1"
                  label="Revenue / Benefit Growth (%)"
                  suffix="%"
                  error={form.formState.errors.revenue_growth_rate_pct?.message}
                  {...numReg("revenue_growth_rate_pct")}
                />
                <TextInput
                  type="number"
                  step="0.1"
                  label="Opex Escalation (%)"
                  suffix="%"
                  error={form.formState.errors.cost_inflation_rate_pct?.message}
                  {...numReg("cost_inflation_rate_pct")}
                />
                <SelectField
                  label="Price Basis"
                  options={[
                    { value: "nominal", label: "Nominal Cash Flows & Rate" },
                    { value: "real", label: "Real Constant Terms (Fisher Rate)" },
                  ]}
                  {...form.register("price_basis")}
                />
                {priceBasis === "real" && (
                  <TextInput
                    type="number"
                    step="0.1"
                    label="General Inflation Rate (%)"
                    suffix="%"
                    error={form.formState.errors.inflation_rate_pct?.message}
                    {...numReg("inflation_rate_pct")}
                  />
                )}
                <TextInput
                  type="number"
                  step="0.1"
                  label="Corporate Tax Rate (%)"
                  suffix="%"
                  error={form.formState.errors.tax_rate_pct?.message}
                  {...numReg("tax_rate_pct")}
                />
                <SelectField
                  label="Depreciation Method"
                  options={[
                    { value: "straight_line", label: "Straight-Line (SLM)" },
                    { value: "wdv", label: "Written-Down Value (WDV)" },
                  ]}
                  {...form.register("depreciation_method")}
                />
                <TextInput
                  type="number"
                  step="0.01"
                  label="Depreciable Base (Optional)"
                  prefix={symbol}
                  placeholder="Defaults to initial outlay"
                  error={form.formState.errors.depreciable_base?.message}
                  {...nullableNumReg("depreciable_base")}
                />
                <TextInput
                  type="number"
                  step={1}
                  label="Useful Life (Years, Optional)"
                  placeholder="Defaults to horizon"
                  error={form.formState.errors.useful_life_years?.message}
                  {...nullableNumReg("useful_life_years")}
                />
                {depMethod === "wdv" && (
                  <TextInput
                    type="number"
                    step="0.1"
                    label="WDV Rate (%)"
                    suffix="%"
                    error={form.formState.errors.wdv_rate_pct?.message}
                    {...numReg("wdv_rate_pct")}
                  />
                )}
                <TextInput
                  type="number"
                  step="0.01"
                  label="Initial Working Capital (Y0)"
                  prefix={symbol}
                  error={form.formState.errors.initial_working_capital?.message}
                  {...numReg("initial_working_capital")}
                />
                <TextInput
                  type="number"
                  step="0.1"
                  label="Working Capital % of Savings"
                  suffix="%"
                  error={form.formState.errors.working_capital_pct_ui?.message}
                  {...numReg("working_capital_pct_ui")}
                />
                <TextInput
                  type="number"
                  step={1}
                  label="Replacement CapEx Year (Optional)"
                  placeholder="e.g. 3"
                  error={form.formState.errors.replacement_capex_year?.message}
                  {...nullableNumReg("replacement_capex_year")}
                />
                <TextInput
                  type="number"
                  step="0.01"
                  label="Replacement CapEx Amount"
                  prefix={symbol}
                  error={form.formState.errors.replacement_capex_amount?.message}
                  {...numReg("replacement_capex_amount")}
                />
              </div>

              <div className="grid grid-cols-1 gap-4 border-t border-slate-100 pt-4 sm:grid-cols-2 dark:border-slate-800">
                <CheckboxField
                  label="Recover Working Capital at End of Horizon"
                  description="Releases cumulative NWC back as a positive inflow in the final year."
                  {...form.register("recover_working_capital_at_end")}
                />
                <CheckboxField
                  label="Allow Negative Tax Shield on Operating Losses"
                  description="If unchecked, tax = max(0, EBIT * tax_rate) so operating losses do not auto-create cash tax refunds."
                  {...form.register("allow_negative_tax_shield")}
                />
              </div>
            </CardContent>
          </Card>
        )}
      </form>
    </div>
  );
}
