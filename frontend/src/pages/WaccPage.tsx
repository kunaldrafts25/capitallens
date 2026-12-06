import { zodResolver } from "@hookform/resolvers/zod";
import { AlertTriangle, CheckCircle2, Percent, Calculator } from "lucide-react";
import { useEffect, useState } from "react";
import { useForm, useWatch } from "react-hook-form";
import { useParams } from "react-router-dom";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { ChartCard, ChartResponsiveBox } from "../components/charts/ChartCard";
import { HypotheticalNotice } from "../components/common/HypotheticalNotice";
import { NoProjectState } from "../components/common/NoProjectState";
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
import { TextInput } from "../components/ui/Input";
import { LoadingState } from "../components/ui/LoadingState";
import { useProjectContext } from "../context/ProjectContext";
import { useTheme } from "../context/ThemeContext";
import {
  useCalculateWaccMutation,
  useProjectQuery,
  useProjectWaccQuery,
  useSaveWaccMutation,
} from "../hooks/useCapitalLensQueries";
import {
  waccFormSchema,
  waccFormToInput,
  waccInputToForm,
  type WaccFormValues,
} from "../schemas/forms";
import type { WaccInput, WaccResult } from "../types/domain";
import { getChartPalette } from "../utils/chartHelpers";
import { formatDecimalPercent } from "../utils/format";

const DEFAULT_WACC: WaccInput = {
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
  project_risk_adjustment: 0.0,
};

export function WaccPage() {
  const { id } = useParams<{ id: string }>();
  const { activeProjectId } = useProjectContext();
  const { isDark } = useTheme();
  const palette = getChartPalette(isDark);
  const projectId = id ?? activeProjectId ?? undefined;

  const projectQuery = useProjectQuery(projectId);
  const waccQuery = useProjectWaccQuery(projectId);
  const calcMutation = useCalculateWaccMutation();
  const saveMutation = useSaveWaccMutation(projectId ?? "");

  const [previewResult, setPreviewResult] = useState<WaccResult | null>(null);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);

  const form = useForm<WaccFormValues>({
    resolver: zodResolver(waccFormSchema),
    defaultValues: waccInputToForm(DEFAULT_WACC),
  });

  useEffect(() => {
    if (waccQuery.data) {
      form.reset(waccInputToForm(waccQuery.data));
      setPreviewResult(waccQuery.data);
    }
  }, [waccQuery.data, form]);

  const mvEquity = useWatch({ control: form.control, name: "market_value_equity" });
  const mvDebt = useWatch({ control: form.control, name: "market_value_debt" });

  if (!projectId) return <NoProjectState />;
  if (projectQuery.isLoading || waccQuery.isLoading) {
    return <LoadingState label="Loading CAPM & WACC Workspace..." />;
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
  const activeResult = previewResult ?? waccQuery.data;

  const numReg = (name: keyof WaccFormValues) =>
    form.register(name, {
      setValueAs: (v) => (v === "" || v === null || v === undefined ? 0 : Number(v)),
    });

  const nullableNumReg = (name: keyof WaccFormValues) =>
    form.register(name, {
      setValueAs: (v) => (v === "" || v === null || v === undefined ? null : Number(v)),
    });

  const deriveWeightsFromMarketValues = () => {
    const e = Number(mvEquity ?? 0);
    const d = Number(mvDebt ?? 0);
    const total = e + d;
    if (total <= 0) return;
    const eqPct = Number(((e / total) * 100).toFixed(2));
    const debtPct = Number((100 - eqPct).toFixed(2));
    form.setValue("equity_weight_pct", eqPct, { shouldValidate: true });
    form.setValue("debt_weight_pct", debtPct, { shouldValidate: true });
  };

  const handleCalculatePreview = form.handleSubmit(async (values) => {
    setStatusMessage(null);
    const res = await calcMutation.mutateAsync(waccFormToInput(values));
    setPreviewResult(res);
  });

  const handleSaveWacc = (applyAsHurdle: boolean) =>
    form.handleSubmit(async (values) => {
      setStatusMessage(null);
      const input = waccFormToInput(values);
      const saved = await saveMutation.mutateAsync({
        ...input,
        apply_as_hurdle_rate: applyAsHurdle,
      });
      setPreviewResult(saved);
      setStatusMessage(
        applyAsHurdle
          ? `Saved WACC and applied recommended hurdle rate (${formatDecimalPercent(saved.recommended_hurdle_rate, 2)}) to "${project.name}".`
          : "Saved WACC configuration without changing current project hurdle rate.",
      );
    })();

  const structureData = activeResult
    ? [
        { name: "Equity Weight", weightPct: Number((activeResult.equity_weight * 100).toFixed(2)) },
        { name: "Debt Weight", weightPct: Number((activeResult.debt_weight * 100).toFixed(2)) },
      ]
    : [];

  return (
    <div className="space-y-5">
      <HypotheticalNotice project={project} />

      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
            Cost of Capital (CAPM &amp; WACC)
          </h1>
          <p className="mt-1 text-sm text-slate-600 dark:text-slate-400">
            Compute Cost of Equity via CAPM, after-tax Cost of Debt, and Weighted Average Cost of Capital for <strong>{project.name}</strong>.
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          <Button
            variant="outline"
            size="sm"
            loading={calcMutation.isPending}
            onClick={() => void handleCalculatePreview()}
          >
            <Calculator className="h-3.5 w-3.5" aria-hidden="true" />
            Calculate WACC
          </Button>
          <Button
            variant="outline"
            size="sm"
            loading={saveMutation.isPending}
            onClick={() => void handleSaveWacc(false)}
          >
            Save WACC Config
          </Button>
          <Button
            size="sm"
            loading={saveMutation.isPending}
            onClick={() => void handleSaveWacc(true)}
          >
            <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
            Apply WACC as Project Hurdle Rate
          </Button>
        </div>
      </div>

      {calcMutation.error && <ErrorBanner error={calcMutation.error} />}
      {saveMutation.error && <ErrorBanner error={saveMutation.error} />}
      {statusMessage && (
        <div
          role="status"
          className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-xs font-medium text-emerald-900 dark:border-emerald-900/70 dark:bg-emerald-950/40 dark:text-emerald-200"
        >
          {statusMessage}
        </div>
      )}

      {activeResult && (
        <div className="grid grid-cols-1 gap-3.5 sm:grid-cols-2 lg:grid-cols-4">
          <KpiTile
            label="CAPM Cost of Equity (Ke)"
            value={formatDecimalPercent(activeResult.cost_of_equity, 2)}
            subtext={`Rf + β(${activeResult.beta.toFixed(2)}) × ERP + Spec`}
          />
          <KpiTile
            label="After-Tax Cost of Debt (Kd)"
            value={formatDecimalPercent(activeResult.after_tax_cost_of_debt, 2)}
            subtext={`Pre-tax ${formatDecimalPercent(activeResult.pre_tax_cost_of_debt, 2)} × (1 - T)`}
          />
          <KpiTile
            label="Computed WACC"
            value={formatDecimalPercent(activeResult.wacc, 2)}
            tone="teal"
            subtext={`E ${(activeResult.equity_weight * 100).toFixed(0)}% / D ${(activeResult.debt_weight * 100).toFixed(0)}%`}
          />
          <KpiTile
            label="Recommended Hurdle Rate"
            value={formatDecimalPercent(activeResult.recommended_hurdle_rate, 2)}
            tone="positive"
            subtext={`Current project hurdle: ${formatDecimalPercent(project.assumptions.discount_rate, 2)}`}
          />
        </div>
      )}

      {activeResult?.warnings && activeResult.warnings.length > 0 && (
        <div
          role="alert"
          className="rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-xs text-amber-900 dark:border-amber-900/60 dark:bg-amber-950/30 dark:text-amber-200"
        >
          <div className="flex items-center gap-2 font-semibold">
            <AlertTriangle className="h-4 w-4 text-amber-600" aria-hidden="true" />
            Financing &amp; Capital Structure Advisories
          </div>
          <ul className="mt-1 list-disc pl-5">
            {activeResult.warnings.map((w, i) => (
              <li key={i}>{w}</li>
            ))}
          </ul>
        </div>
      )}

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader>
            <div className="flex items-center gap-2">
              <Percent className="h-4 w-4 text-[#0F766E] dark:text-teal-400" aria-hidden="true" />
              <div>
                <CardTitle>CAPM &amp; Capital Structure Inputs</CardTitle>
                <CardDescription>
                  Enter explicit weights (must sum to 100%) or derive them from market values of Equity and Debt.
                </CardDescription>
              </div>
            </div>
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={deriveWeightsFromMarketValues}
            >
              Derive Weights from Market Values
            </Button>
          </CardHeader>
          <CardContent className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
            <TextInput
              type="number"
              step="0.01"
              label="Risk-Free Rate Rf (%)"
              suffix="%"
              error={form.formState.errors.risk_free_rate_pct?.message}
              {...numReg("risk_free_rate_pct")}
            />
            <TextInput
              type="number"
              step="0.01"
              label="Asset / Equity Beta (β)"
              error={form.formState.errors.beta?.message}
              {...numReg("beta")}
            />
            <TextInput
              type="number"
              step="0.01"
              label="Equity Risk Premium ERP (%)"
              suffix="%"
              error={form.formState.errors.equity_risk_premium_pct?.message}
              {...numReg("equity_risk_premium_pct")}
            />
            <TextInput
              type="number"
              step="0.01"
              label="Size / Specific Risk Premium (%)"
              suffix="%"
              error={form.formState.errors.size_or_specific_premium_pct?.message}
              {...numReg("size_or_specific_premium_pct")}
            />
            <TextInput
              type="number"
              step="0.01"
              label="Pre-Tax Cost of Debt (%)"
              suffix="%"
              error={form.formState.errors.pre_tax_cost_of_debt_pct?.message}
              {...numReg("pre_tax_cost_of_debt_pct")}
            />
            <TextInput
              type="number"
              step="0.01"
              label="Marginal Corporate Tax Rate (%)"
              suffix="%"
              error={form.formState.errors.tax_rate_pct?.message}
              {...numReg("tax_rate_pct")}
            />
            <TextInput
              type="number"
              step="0.01"
              label="Equity Weight (%)"
              suffix="%"
              error={form.formState.errors.equity_weight_pct?.message}
              {...numReg("equity_weight_pct")}
            />
            <TextInput
              type="number"
              step="0.01"
              label="Debt Weight (%)"
              suffix="%"
              error={form.formState.errors.debt_weight_pct?.message}
              {...numReg("debt_weight_pct")}
            />
            <TextInput
              type="number"
              step="0.01"
              label="Project Risk Adjustment (%)"
              suffix="%"
              error={form.formState.errors.project_risk_adjustment_pct?.message}
              {...numReg("project_risk_adjustment_pct")}
            />
            <TextInput
              type="number"
              step="1"
              label="Market Value of Equity (Optional)"
              error={form.formState.errors.market_value_equity?.message}
              {...nullableNumReg("market_value_equity")}
            />
            <TextInput
              type="number"
              step="1"
              label="Market Value of Debt (Optional)"
              error={form.formState.errors.market_value_debt?.message}
              {...nullableNumReg("market_value_debt")}
            />
          </CardContent>
        </Card>

        <ChartCard
          title="Capital Structure Weights"
          description="Target market-value Equity vs. Debt mix"
        >
          <ChartResponsiveBox>
            <BarChart data={structureData} margin={{ top: 10, right: 16, left: 4, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke={palette.grid} vertical={false} />
              <XAxis dataKey="name" tick={{ fill: palette.axis, fontSize: 11 }} />
              <YAxis
                domain={[0, 100]}
                tick={{ fill: palette.axis, fontSize: 11 }}
                tickFormatter={(v) => `${v}%`}
              />
              <Tooltip
                contentStyle={{
                  backgroundColor: palette.tooltipBg,
                  borderColor: palette.tooltipBorder,
                  color: palette.tooltipText,
                  borderRadius: "8px",
                  fontSize: "12px",
                }}
                formatter={(val) => [`${Number(val ?? 0).toFixed(2)}%`, "Weight"]}
              />
              <Bar dataKey="weightPct" radius={[4, 4, 0, 0]}>
                <Cell fill={palette.teal} />
                <Cell fill={palette.navy} />
              </Bar>
            </BarChart>
          </ChartResponsiveBox>
        </ChartCard>
      </div>
    </div>
  );
}
