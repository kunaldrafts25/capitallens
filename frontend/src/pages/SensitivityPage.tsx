import { Play } from "lucide-react";
import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { ChartCard } from "../components/charts/ChartCard";
import { TornadoChart } from "../components/charts/TornadoChart";
import { HypotheticalNotice } from "../components/common/HypotheticalNotice";
import { NoProjectState } from "../components/common/NoProjectState";
import { Badge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "../components/ui/Card";
import { ErrorBanner } from "../components/ui/ErrorBanner";
import { LoadingState } from "../components/ui/LoadingState";
import { SelectField } from "../components/ui/Select";
import { useProjectContext } from "../context/ProjectContext";
import { useSettings } from "../context/SettingsContext";
import {
  useBreakEvenQuery,
  useProjectQuery,
  useTornadoQuery,
  useTwoWaySensitivityMutation,
} from "../hooks/useCapitalLensQueries";
import type { SensitivityVariableKey, TwoWaySensitivityResponse } from "../types/domain";
import { formatCurrency, formatDecimalPercent } from "../utils/format";

const VARIABLE_OPTIONS: { value: SensitivityVariableKey; label: string }[] = [
  { value: "annual_gross_savings", label: "Annual Gross Savings" },
  { value: "discount_rate", label: "Discount / Hurdle Rate" },
  { value: "initial_outlay", label: "Initial Outlay" },
  { value: "annual_operating_cost", label: "Annual Operating Cost" },
  { value: "savings_realization_pct", label: "Savings Realization (%)" },
];

function buildGridValues(
  variable: SensitivityVariableKey,
  base: number,
  steps = 5,
): number[] {
  if (variable === "discount_rate") {
    const start = Math.max(0.02, base - 0.04);
    return Array.from({ length: steps }, (_, i) =>
      Number((start + i * 0.02).toFixed(4)),
    );
  }
  if (variable === "savings_realization_pct") {
    return [0.7, 0.85, 1.0, 1.1, 1.2];
  }
  const safeBase = base > 0 ? base : 100000;
  const factors = [0.7, 0.85, 1.0, 1.15, 1.3];
  return factors.map((f) => Math.round(safeBase * f));
}

export function SensitivityPage() {
  const { id } = useParams<{ id: string }>();
  const { activeProjectId } = useProjectContext();
  const { settings, resolveDisplayCurrency } = useSettings();
  const projectId = id ?? activeProjectId ?? undefined;

  const [variationPctUi, setVariationPctUi] = useState<number>(20);
  const [xVar, setXVar] = useState<SensitivityVariableKey>("annual_gross_savings");
  const [yVar, setYVar] = useState<SensitivityVariableKey>("discount_rate");
  const [twoWayResult, setTwoWayResult] = useState<TwoWaySensitivityResponse | null>(
    null,
  );

  const projectQuery = useProjectQuery(projectId);
  const tornadoQuery = useTornadoQuery(projectId, variationPctUi / 100);
  const breakevenQuery = useBreakEvenQuery(projectId);
  const twoWayMutation = useTwoWaySensitivityMutation(projectId ?? "");

  const project = projectQuery.data;

  const getBaseForVar = (v: SensitivityVariableKey): number => {
    if (!project) return 0;
    const a = project.assumptions;
    switch (v) {
      case "annual_gross_savings":
        return a.annual_gross_savings;
      case "annual_operating_cost":
        return a.annual_operating_cost;
      case "initial_outlay":
        return a.initial_outlay;
      case "discount_rate":
        return a.discount_rate;
      case "savings_realization_pct":
        return a.savings_realization_pct;
      case "residual_value":
        return a.residual_value;
      case "horizon_years":
        return a.horizon_years;
      case "revenue_growth_rate":
        return a.revenue_growth_rate;
      case "implementation_delay_months":
        return a.implementation_delay_months;
    }
  };

  const runTwoWay = async (
    nextX: SensitivityVariableKey = xVar,
    nextY: SensitivityVariableKey = yVar,
  ) => {
    if (!projectId || !project) return;
    const xValues = buildGridValues(nextX, getBaseForVar(nextX), 5);
    const yValues = buildGridValues(nextY, getBaseForVar(nextY), 5);
    const res = await twoWayMutation.mutateAsync({
      x_variable: nextX,
      y_variable: nextY,
      x_values: xValues,
      y_values: yValues,
    });
    setTwoWayResult(res);
  };

  useEffect(() => {
    if (projectId && project && !twoWayResult && !twoWayMutation.isPending) {
      void runTwoWay("annual_gross_savings", "discount_rate");
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [projectId, project?.id]);

  if (!projectId) return <NoProjectState />;
  if (projectQuery.isLoading) {
    return <LoadingState label="Loading Sensitivity & Break-Even Analysis..." />;
  }
  if (projectQuery.error || !projectQuery.data) {
    return (
      <ErrorBanner
        error={projectQuery.error ?? "Project not found"}
        onRetry={() => void projectQuery.refetch()}
      />
    );
  }

  const currency = resolveDisplayCurrency(projectQuery.data.assumptions.currency);
  const cDigits = settings.currencyFractionDigits;

  const formatDriverValue = (key: SensitivityVariableKey, val: number | null) => {
    if (val === null) return "N/A";
    if (
      key === "discount_rate" ||
      key === "savings_realization_pct" ||
      key === "revenue_growth_rate"
    ) {
      return formatDecimalPercent(val, 2);
    }
    if (key === "horizon_years") return `${val.toFixed(1)} yrs`;
    if (key === "implementation_delay_months") return `${val.toFixed(0)} mo`;
    return formatCurrency(val, currency, cDigits);
  };

  const getHeatmapCellClasses = (npv: number) => {
    if (Math.abs(npv) <= 25000) {
      return "bg-amber-100/80 text-amber-950 dark:bg-amber-900/40 dark:text-amber-200";
    }
    if (npv > 0) {
      return "bg-emerald-100/80 text-emerald-950 dark:bg-emerald-900/40 dark:text-emerald-200";
    }
    return "bg-rose-100/80 text-rose-950 dark:bg-rose-900/40 dark:text-rose-200";
  };

  const tornadoItems = tornadoQuery.data?.items ?? [];
  const breakevenItems = breakevenQuery.data?.items ?? [];

  return (
    <div className="space-y-5">
      <HypotheticalNotice project={projectQuery.data} />

      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
            Sensitivity &amp; Break-Even Analysis
          </h1>
          <p className="mt-1 text-sm text-slate-600 dark:text-slate-400">
            1-variable Tornado ranking, 2-variable NPV heatmap, and exact root-solved NPV = 0 break-even thresholds for <strong>{projectQuery.data.name}</strong>.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <span className="text-xs font-medium text-slate-500 dark:text-slate-400">
            Tornado Swing:
          </span>
          {[10, 15, 20, 30].map((pct) => (
            <Button
              key={pct}
              size="sm"
              variant={variationPctUi === pct ? "primary" : "outline"}
              onClick={() => setVariationPctUi(pct)}
            >
              ±{pct}%
            </Button>
          ))}
        </div>
      </div>

      {tornadoQuery.error && <ErrorBanner error={tornadoQuery.error} />}
      {breakevenQuery.error && <ErrorBanner error={breakevenQuery.error} />}
      {twoWayMutation.error && <ErrorBanner error={twoWayMutation.error} />}

      {/* Tornado Chart */}
      <ChartCard
        title={`1-Variable Tornado Sensitivity (±${variationPctUi}%)`}
        description="Drivers ranked descending by absolute NPV swing magnitude"
        heightClass="h-80"
      >
        {tornadoQuery.isLoading ? (
          <div className="flex h-full items-center justify-center text-xs text-slate-500">
            Running Tornado sweeps...
          </div>
        ) : (
          <TornadoChart items={tornadoItems} currency={currency} />
        )}
      </ChartCard>

      {/* Two-Way Heatmap */}
      <Card>
        <CardHeader>
          <div>
            <CardTitle>2-Variable Sensitivity Heatmap (NPV Matrix)</CardTitle>
            <CardDescription>
              Emerald = positive NPV, Amber = near break-even (±₹25k), Rose = negative NPV
            </CardDescription>
          </div>
          <div className="flex flex-wrap items-end gap-2">
            <div className="w-44">
              <SelectField
                label="Columns (X-Axis)"
                value={xVar}
                onChange={(e) => setXVar(e.target.value as SensitivityVariableKey)}
                options={VARIABLE_OPTIONS}
              />
            </div>
            <div className="w-44">
              <SelectField
                label="Rows (Y-Axis)"
                value={yVar}
                onChange={(e) => setYVar(e.target.value as SensitivityVariableKey)}
                options={VARIABLE_OPTIONS}
              />
            </div>
            <Button
              size="sm"
              loading={twoWayMutation.isPending}
              disabled={xVar === yVar}
              onClick={() => void runTwoWay(xVar, yVar)}
            >
              <Play className="h-3.5 w-3.5" aria-hidden="true" />
              Compute Grid
            </Button>
          </div>
        </CardHeader>
        <CardContent>
          {xVar === yVar && (
            <p className="mb-3 text-xs text-amber-700 dark:text-amber-400">
              Select two distinct drivers for the X and Y axes.
            </p>
          )}
          {twoWayResult ? (
            <div className="overflow-x-auto rounded-lg border border-slate-200 dark:border-slate-800">
              <table className="min-w-full divide-y divide-slate-200 text-xs dark:divide-slate-800">
                <thead className="bg-slate-50 dark:bg-slate-900">
                  <tr>
                    <th className="px-3 py-2 text-left font-semibold">
                      {VARIABLE_OPTIONS.find((v) => v.value === twoWayResult.y_variable)
                        ?.label ?? twoWayResult.y_variable}{" "}
                      \{" "}
                      {VARIABLE_OPTIONS.find((v) => v.value === twoWayResult.x_variable)
                        ?.label ?? twoWayResult.x_variable}
                    </th>
                    {twoWayResult.x_values.map((xv, xi) => (
                      <th key={xi} className="px-3 py-2 text-right font-semibold tabular-nums">
                        {formatDriverValue(twoWayResult.x_variable, xv)}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                  {twoWayResult.y_values.map((yv, yi) => (
                    <tr key={yi}>
                      <th
                        scope="row"
                        className="bg-slate-50 px-3 py-2 text-left font-semibold whitespace-nowrap tabular-nums dark:bg-slate-900"
                      >
                        {formatDriverValue(twoWayResult.y_variable, yv)}
                      </th>
                      {twoWayResult.npv_matrix[yi]?.map((npvVal, xi) => (
                        <td
                          key={xi}
                          className={`px-3 py-2 text-right font-medium tabular-nums ${getHeatmapCellClasses(npvVal)}`}
                        >
                          {formatCurrency(npvVal, currency, 0)}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <p className="text-xs text-slate-500">Click Compute Grid to generate the 2-way NPV matrix.</p>
          )}
        </CardContent>
      </Card>

      {/* Break-Even Table (All 5 Drivers) */}
      <Card>
        <CardHeader>
          <div>
            <CardTitle>Exact Root-Solved Break-Even Analysis (NPV = 0)</CardTitle>
            <CardDescription>
              Solver thresholds where each single assumption forces Net Present Value to exactly zero
            </CardDescription>
          </div>
        </CardHeader>
        <CardContent>
          <div className="overflow-x-auto rounded-lg border border-slate-200 dark:border-slate-800">
            <table className="min-w-full divide-y divide-slate-200 text-xs dark:divide-slate-800">
              <thead className="bg-slate-50 dark:bg-slate-900">
                <tr>
                  <th className="px-3 py-2.5 text-left font-semibold uppercase">Driver</th>
                  <th className="px-3 py-2.5 text-right font-semibold uppercase">Base Value</th>
                  <th className="px-3 py-2.5 text-right font-semibold uppercase">
                    Break-Even (NPV=0)
                  </th>
                  <th className="px-3 py-2.5 text-right font-semibold uppercase">
                    Margin of Safety
                  </th>
                  <th className="px-3 py-2.5 text-center font-semibold uppercase">Status</th>
                  <th className="px-3 py-2.5 text-left font-semibold uppercase">Interpretation</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 bg-white dark:divide-slate-800 dark:bg-[#0F172A]">
                {breakevenItems.map((item) => (
                  <tr key={item.variable_key}>
                    <td className="px-3 py-2.5 font-semibold">{item.variable_label}</td>
                    <td className="px-3 py-2.5 text-right tabular-nums">
                      {formatDriverValue(item.variable_key, item.base_value)}
                    </td>
                    <td className="px-3 py-2.5 text-right font-semibold text-[#0F766E] tabular-nums dark:text-teal-400">
                      {formatDriverValue(item.variable_key, item.break_even_value)}
                    </td>
                    <td className="px-3 py-2.5 text-right tabular-nums">
                      {item.margin_of_safety_pct !== null
                        ? formatDecimalPercent(item.margin_of_safety_pct, 2)
                        : "N/A"}
                    </td>
                    <td className="px-3 py-2.5 text-center">
                      <Badge variant={item.achieved ? "success" : "warning"}>
                        {item.achieved ? "Root Solved" : "Unbounded"}
                      </Badge>
                    </td>
                    <td className="px-3 py-2.5 text-slate-600 dark:text-slate-300">
                      {item.interpretation}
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
