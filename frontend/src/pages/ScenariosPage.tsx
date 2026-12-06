import { Copy, Plus, Save, Trash2 } from "lucide-react";
import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { ChartCard } from "../components/charts/ChartCard";
import { ScenarioIrrChart, ScenarioNpvChart } from "../components/charts/ScenarioCharts";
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
import { LoadingState } from "../components/ui/LoadingState";
import { useProjectContext } from "../context/ProjectContext";
import { useSettings } from "../context/SettingsContext";
import {
  useProjectQuery,
  useSaveScenariosMutation,
  useScenariosQuery,
} from "../hooks/useCapitalLensQueries";
import type { ScenarioItemInput } from "../types/domain";
import {
  decimalToPercentInput,
  formatCurrency,
  formatDecimalPercent,
  formatRatio,
  formatYears,
  percentInputToDecimal,
} from "../utils/format";

interface EditableScenarioRow {
  localId: string;
  name: string;
  probabilityPct: string;
  annualGrossSavings: string;
  annualOperatingCost: string;
  initialOutlay: string;
  discountRatePct: string;
  residualValue: string;
  notes: string;
}

export function ScenariosPage() {
  const { id } = useParams<{ id: string }>();
  const { activeProjectId } = useProjectContext();
  const { settings, resolveDisplayCurrency } = useSettings();
  const projectId = id ?? activeProjectId ?? undefined;

  const projectQuery = useProjectQuery(projectId);
  const scenariosQuery = useScenariosQuery(projectId);
  const saveMutation = useSaveScenariosMutation(projectId ?? "");

  const [rows, setRows] = useState<EditableScenarioRow[]>([]);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);

  useEffect(() => {
    const data = scenariosQuery.data;
    if (!data) return;
    setRows(
      data.scenarios.map((s, idx) => ({
        localId: s.id || `sc-${idx}`,
        name: s.name,
        probabilityPct: String(decimalToPercentInput(s.probability, 2)),
        annualGrossSavings:
          s.annual_gross_savings != null ? String(s.annual_gross_savings) : "",
        annualOperatingCost:
          s.annual_operating_cost != null ? String(s.annual_operating_cost) : "",
        initialOutlay: s.initial_outlay != null ? String(s.initial_outlay) : "",
        discountRatePct:
          s.discount_rate != null ? String(decimalToPercentInput(s.discount_rate, 2)) : "",
        residualValue: s.residual_value != null ? String(s.residual_value) : "",
        notes: s.notes ?? "",
      })),
    );
  }, [scenariosQuery.data]);

  if (!projectId) return <NoProjectState />;
  if (projectQuery.isLoading || scenariosQuery.isLoading) {
    return <LoadingState label="Loading Scenario Analysis..." />;
  }
  if (projectQuery.error || scenariosQuery.error || !projectQuery.data || !scenariosQuery.data) {
    return (
      <ErrorBanner
        error={projectQuery.error ?? scenariosQuery.error ?? "Failed to load scenarios"}
        onRetry={() => {
          void projectQuery.refetch();
          void scenariosQuery.refetch();
        }}
      />
    );
  }

  const project = projectQuery.data;
  const analysis = scenariosQuery.data;
  const currency = resolveDisplayCurrency(project.assumptions.currency);
  const cDigits = settings.currencyFractionDigits;
  const rDigits = settings.rateFractionDigits;

  const probabilitySumPct = rows.reduce(
    (sum, r) => sum + (Number(r.probabilityPct) || 0),
    0,
  );
  const probValid = Math.abs(probabilitySumPct - 100) <= 0.1;

  const updateRow = (idx: number, patch: Partial<EditableScenarioRow>) => {
    setRows((prev) => prev.map((r, i) => (i === idx ? { ...r, ...patch } : r)));
  };

  const addScenario = () => {
    setRows((prev) => [
      ...prev,
      {
        localId: `custom-${Date.now()}`,
        name: `Custom Scenario ${prev.length + 1}`,
        probabilityPct: "0",
        annualGrossSavings: String(project.assumptions.annual_gross_savings),
        annualOperatingCost: String(project.assumptions.annual_operating_cost),
        initialOutlay: "",
        discountRatePct: "",
        residualValue: "",
        notes: "Custom scenario",
      },
    ]);
  };

  const duplicateRow = (idx: number) => {
    const src = rows[idx];
    if (!src) return;
    setRows((prev) => [
      ...prev,
      {
        ...src,
        localId: `dup-${Date.now()}`,
        name: `${src.name} (Copy)`,
        probabilityPct: "0",
      },
    ]);
  };

  const removeRow = (idx: number) => {
    if (rows.length <= 1) return;
    setRows((prev) => prev.filter((_, i) => i !== idx));
  };

  const handleSave = async () => {
    setStatusMsg(null);
    const payload: ScenarioItemInput[] = rows.map((r) => ({
      name: r.name.trim() || "Unnamed",
      probability: percentInputToDecimal(Number(r.probabilityPct) || 0),
      annual_gross_savings:
        r.annualGrossSavings.trim() !== "" ? Number(r.annualGrossSavings) : null,
      annual_operating_cost:
        r.annualOperatingCost.trim() !== "" ? Number(r.annualOperatingCost) : null,
      initial_outlay: r.initialOutlay.trim() !== "" ? Number(r.initialOutlay) : null,
      discount_rate:
        r.discountRatePct.trim() !== ""
          ? percentInputToDecimal(Number(r.discountRatePct))
          : null,
      residual_value: r.residualValue.trim() !== "" ? Number(r.residualValue) : null,
      notes: r.notes.trim() || null,
    }));

    await saveMutation.mutateAsync(payload);
    setStatusMsg("Scenarios saved and expected NPV / dispersion metrics recalculated.");
  };

  const describeOverrides = (s: ScenarioItemInput) => {
    const diffs: string[] = [];
    if (
      s.annual_gross_savings != null &&
      s.annual_gross_savings !== project.assumptions.annual_gross_savings
    ) {
      diffs.push(
        `Savings: ${formatCurrency(s.annual_gross_savings, currency, 0)}`,
      );
    }
    if (
      s.annual_operating_cost != null &&
      s.annual_operating_cost !== project.assumptions.annual_operating_cost
    ) {
      diffs.push(`Opex: ${formatCurrency(s.annual_operating_cost, currency, 0)}`);
    }
    if (
      s.initial_outlay != null &&
      s.initial_outlay !== project.assumptions.initial_outlay
    ) {
      diffs.push(`Outlay: ${formatCurrency(s.initial_outlay, currency, 0)}`);
    }
    if (
      s.discount_rate != null &&
      Math.abs(s.discount_rate - project.assumptions.discount_rate) > 1e-6
    ) {
      diffs.push(`Hurdle: ${formatDecimalPercent(s.discount_rate, 2)}`);
    }
    if (
      s.residual_value != null &&
      s.residual_value !== project.assumptions.residual_value
    ) {
      diffs.push(`Residual: ${formatCurrency(s.residual_value, currency, 0)}`);
    }
    return diffs.length > 0 ? diffs.join(" • ") : "Baseline project assumptions";
  };

  return (
    <div className="space-y-5">
      <HypotheticalNotice project={project} />

      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
            Scenario Analysis
          </h1>
          <p className="mt-1 text-sm text-slate-600 dark:text-slate-400">
            Compare Pessimistic, Base, Optimistic, and custom scenario cases with probability-weighted expected NPV for <strong>{project.name}</strong>.
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          <Button variant="outline" size="sm" onClick={addScenario}>
            <Plus className="h-3.5 w-3.5" aria-hidden="true" />
            Add Scenario
          </Button>
          <Button
            size="sm"
            loading={saveMutation.isPending}
            disabled={!probValid}
            onClick={() => void handleSave()}
          >
            <Save className="h-3.5 w-3.5" aria-hidden="true" />
            Save &amp; Evaluate Scenarios
          </Button>
        </div>
      </div>

      {saveMutation.error && <ErrorBanner error={saveMutation.error} />}
      {statusMsg && (
        <div
          role="status"
          className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-xs font-medium text-emerald-900 dark:border-emerald-900/70 dark:bg-emerald-950/40 dark:text-emerald-200"
        >
          {statusMsg}
        </div>
      )}

      {/* Probability Summary KPIs */}
      <div className="grid grid-cols-1 gap-3.5 sm:grid-cols-2 lg:grid-cols-4">
        <KpiTile
          label="Probability-Weighted E[NPV]"
          value={formatCurrency(analysis.expected_npv, currency, cDigits)}
          tone={analysis.expected_npv >= 0 ? "positive" : "negative"}
          subtext={`Across ${analysis.scenarios.length} scenarios`}
        />
        <KpiTile
          label="NPV Standard Deviation"
          value={formatCurrency(analysis.npv_std_dev, currency, cDigits)}
          subtext="Scenario dispersion risk"
        />
        <KpiTile
          label="Coefficient of Variation"
          value={
            analysis.npv_coefficient_of_variation !== null
              ? formatRatio(analysis.npv_coefficient_of_variation, 3)
              : "N/A"
          }
          subtext="Std Dev / |E[NPV]|"
        />
        <KpiTile
          label="Draft Probability Sum"
          value={`${probabilitySumPct.toFixed(1)}%`}
          tone={probValid ? "positive" : "warning"}
          badge={
            <Badge variant={probValid ? "success" : "warning"}>
              {probValid ? "Balanced (100%)" : "Must equal 100%"}
            </Badge>
          }
        />
      </div>

      {/* Charts */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        <ChartCard
          title="Scenario NPV Comparison"
          description="Green indicates positive NPV; rose indicates value-destroying scenario"
        >
          <ScenarioNpvChart scenarios={analysis.scenarios} currency={currency} />
        </ChartCard>
        <ChartCard
          title="Scenario IRR Comparison"
          description="Internal Rate of Return across configured scenarios"
        >
          <ScenarioIrrChart scenarios={analysis.scenarios} />
        </ChartCard>
      </div>

      {/* Side-by-side Evaluated Results Table */}
      <Card>
        <CardHeader>
          <div>
            <CardTitle>Evaluated Scenario Comparison Matrix</CardTitle>
            <CardDescription>
              Side-by-side valuation metrics and changed assumptions relative to baseline
            </CardDescription>
          </div>
        </CardHeader>
        <CardContent>
          <div className="overflow-x-auto rounded-lg border border-slate-200 dark:border-slate-800">
            <table className="min-w-full divide-y divide-slate-200 text-xs dark:divide-slate-800">
              <thead className="bg-slate-50 dark:bg-slate-900">
                <tr>
                  <th className="px-3 py-2.5 text-left font-semibold uppercase">Scenario</th>
                  <th className="px-3 py-2.5 text-right font-semibold uppercase">Prob</th>
                  <th className="px-3 py-2.5 text-right font-semibold uppercase">NPV</th>
                  <th className="px-3 py-2.5 text-right font-semibold uppercase">IRR</th>
                  <th className="px-3 py-2.5 text-right font-semibold uppercase">MIRR</th>
                  <th className="px-3 py-2.5 text-right font-semibold uppercase">PI</th>
                  <th className="px-3 py-2.5 text-right font-semibold uppercase">Payback</th>
                  <th className="px-3 py-2.5 text-left font-semibold uppercase">
                    Changed Assumptions vs. Base
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 bg-white dark:divide-slate-800 dark:bg-[#0F172A]">
                {analysis.scenarios.map((s) => (
                  <tr key={s.id}>
                    <td className="px-3 py-2.5 font-semibold">{s.name}</td>
                    <td className="px-3 py-2.5 text-right tabular-nums">
                      {formatDecimalPercent(s.probability, 1)}
                    </td>
                    <td
                      className={`px-3 py-2.5 text-right font-semibold tabular-nums ${
                        s.valuation.npv >= 0
                          ? "text-emerald-700 dark:text-emerald-400"
                          : "text-rose-700 dark:text-rose-400"
                      }`}
                    >
                      {formatCurrency(s.valuation.npv, currency, cDigits)}
                    </td>
                    <td className="px-3 py-2.5 text-right tabular-nums">
                      {formatDecimalPercent(s.valuation.irr, rDigits)}
                    </td>
                    <td className="px-3 py-2.5 text-right tabular-nums">
                      {formatDecimalPercent(s.valuation.mirr, rDigits)}
                    </td>
                    <td className="px-3 py-2.5 text-right tabular-nums">
                      {formatRatio(s.valuation.profitability_index, 4)}
                    </td>
                    <td className="px-3 py-2.5 text-right tabular-nums">
                      {formatYears(s.valuation.simple_payback_years)}
                    </td>
                    <td className="px-3 py-2.5 text-slate-600 dark:text-slate-300">
                      {describeOverrides(s)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </CardContent>
      </Card>

      {/* Editable Scenarios Form Table */}
      <Card>
        <CardHeader>
          <div>
            <CardTitle>Configure Scenario Weights &amp; Assumption Overrides</CardTitle>
            <CardDescription>
              Leave an assumption field blank to inherit the Base project setting. Probabilities must sum to 100%.
            </CardDescription>
          </div>
        </CardHeader>
        <CardContent>
          <div className="overflow-x-auto rounded-lg border border-slate-200 dark:border-slate-800">
            <table className="min-w-full divide-y divide-slate-200 text-xs dark:divide-slate-800">
              <thead className="bg-slate-50 dark:bg-slate-900">
                <tr>
                  <th className="px-2.5 py-2 text-left font-semibold uppercase">Name</th>
                  <th className="px-2.5 py-2 text-right font-semibold uppercase">Prob (%)</th>
                  <th className="px-2.5 py-2 text-right font-semibold uppercase">Gross Savings</th>
                  <th className="px-2.5 py-2 text-right font-semibold uppercase">Opex</th>
                  <th className="px-2.5 py-2 text-right font-semibold uppercase">Outlay</th>
                  <th className="px-2.5 py-2 text-right font-semibold uppercase">Hurdle (%)</th>
                  <th className="px-2.5 py-2 text-right font-semibold uppercase">Residual</th>
                  <th className="px-2.5 py-2 text-right font-semibold uppercase">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 bg-white dark:divide-slate-800 dark:bg-[#0F172A]">
                {rows.map((row, idx) => (
                  <tr key={row.localId}>
                    <td className="px-2.5 py-2">
                      <input
                        type="text"
                        aria-label={`Scenario ${idx + 1} name`}
                        value={row.name}
                        onChange={(e) => updateRow(idx, { name: e.target.value })}
                        className="h-8 w-36 rounded border border-slate-300 bg-white px-2 text-xs dark:border-slate-700 dark:bg-slate-900"
                      />
                    </td>
                    <td className="px-2.5 py-2 text-right">
                      <input
                        type="number"
                        step="1"
                        aria-label={`${row.name} probability percent`}
                        value={row.probabilityPct}
                        onChange={(e) => updateRow(idx, { probabilityPct: e.target.value })}
                        className="h-8 w-20 rounded border border-slate-300 bg-white px-2 text-right text-xs tabular-nums dark:border-slate-700 dark:bg-slate-900"
                      />
                    </td>
                    <td className="px-2.5 py-2 text-right">
                      <input
                        type="number"
                        aria-label={`${row.name} gross savings`}
                        placeholder="Base"
                        value={row.annualGrossSavings}
                        onChange={(e) =>
                          updateRow(idx, { annualGrossSavings: e.target.value })
                        }
                        className="h-8 w-28 rounded border border-slate-300 bg-white px-2 text-right text-xs tabular-nums dark:border-slate-700 dark:bg-slate-900"
                      />
                    </td>
                    <td className="px-2.5 py-2 text-right">
                      <input
                        type="number"
                        aria-label={`${row.name} operating cost`}
                        placeholder="Base"
                        value={row.annualOperatingCost}
                        onChange={(e) =>
                          updateRow(idx, { annualOperatingCost: e.target.value })
                        }
                        className="h-8 w-24 rounded border border-slate-300 bg-white px-2 text-right text-xs tabular-nums dark:border-slate-700 dark:bg-slate-900"
                      />
                    </td>
                    <td className="px-2.5 py-2 text-right">
                      <input
                        type="number"
                        aria-label={`${row.name} initial outlay`}
                        placeholder="Base"
                        value={row.initialOutlay}
                        onChange={(e) => updateRow(idx, { initialOutlay: e.target.value })}
                        className="h-8 w-28 rounded border border-slate-300 bg-white px-2 text-right text-xs tabular-nums dark:border-slate-700 dark:bg-slate-900"
                      />
                    </td>
                    <td className="px-2.5 py-2 text-right">
                      <input
                        type="number"
                        step="0.1"
                        aria-label={`${row.name} hurdle rate percent`}
                        placeholder="Base"
                        value={row.discountRatePct}
                        onChange={(e) => updateRow(idx, { discountRatePct: e.target.value })}
                        className="h-8 w-20 rounded border border-slate-300 bg-white px-2 text-right text-xs tabular-nums dark:border-slate-700 dark:bg-slate-900"
                      />
                    </td>
                    <td className="px-2.5 py-2 text-right">
                      <input
                        type="number"
                        aria-label={`${row.name} residual value`}
                        placeholder="Base"
                        value={row.residualValue}
                        onChange={(e) => updateRow(idx, { residualValue: e.target.value })}
                        className="h-8 w-24 rounded border border-slate-300 bg-white px-2 text-right text-xs tabular-nums dark:border-slate-700 dark:bg-slate-900"
                      />
                    </td>
                    <td className="px-2.5 py-2 text-right">
                      <div className="inline-flex gap-1">
                        <Button
                          size="sm"
                          variant="ghost"
                          aria-label={`Duplicate ${row.name}`}
                          onClick={() => duplicateRow(idx)}
                        >
                          <Copy className="h-3.5 w-3.5" aria-hidden="true" />
                        </Button>
                        <Button
                          size="sm"
                          variant="ghost"
                          disabled={rows.length <= 1}
                          aria-label={`Remove ${row.name}`}
                          onClick={() => removeRow(idx)}
                          className="text-rose-600"
                        >
                          <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                        </Button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
