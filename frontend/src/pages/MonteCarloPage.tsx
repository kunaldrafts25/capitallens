import { Dice5, Play, ShieldAlert } from "lucide-react";
import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { ChartCard } from "../components/charts/ChartCard";
import {
  MonteCarloCdfChart,
  MonteCarloHistogramChart,
} from "../components/charts/MonteCarloCharts";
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
import { useSettings } from "../context/SettingsContext";
import {
  useLatestMonteCarloQuery,
  useProjectQuery,
  useRunMonteCarloMutation,
} from "../hooks/useCapitalLensQueries";
import type {
  DistributionSpec,
  DistributionType,
  MonteCarloVariableKey,
} from "../types/domain";
import { formatCurrency, formatDecimalPercent } from "../utils/format";

interface DistRowState {
  key: MonteCarloVariableKey;
  label: string;
  enabled: boolean;
  distribution: DistributionType;
  isRate: boolean;
  p1: string; // min or mean (in % if isRate)
  p2: string; // mode or std (in % if isRate)
  p3: string; // max (in % if isRate)
}

function buildInitialRows(
  savings: number,
  opex: number,
  outlay: number,
  rate: number,
): DistRowState[] {
  return [
    {
      key: "annual_gross_savings",
      label: "Annual Gross Savings",
      enabled: true,
      distribution: "triangular",
      isRate: false,
      p1: String(Math.round(savings * 0.72)),
      p2: String(Math.round(savings)),
      p3: String(Math.round(savings * 1.28)),
    },
    {
      key: "annual_operating_cost",
      label: "Annual Operating Cost",
      enabled: true,
      distribution: "triangular",
      isRate: false,
      p1: String(Math.round(opex * 0.85)),
      p2: String(Math.round(opex)),
      p3: String(Math.round(opex * 1.25)),
    },
    {
      key: "initial_outlay",
      label: "Initial Investment Outlay",
      enabled: true,
      distribution: "triangular",
      isRate: false,
      p1: String(Math.round(outlay * 0.9)),
      p2: String(Math.round(outlay)),
      p3: String(Math.round(outlay * 1.2)),
    },
    {
      key: "discount_rate",
      label: "Discount / Hurdle Rate (%)",
      enabled: false,
      distribution: "normal",
      isRate: true,
      p1: String((rate * 100).toFixed(2)),
      p2: "1.5",
      p3: "",
    },
  ];
}

export function MonteCarloPage() {
  const { id } = useParams<{ id: string }>();
  const { activeProjectId } = useProjectContext();
  const { settings, resolveDisplayCurrency } = useSettings();
  const projectId = id ?? activeProjectId ?? undefined;

  const projectQuery = useProjectQuery(projectId);
  const latestQuery = useLatestMonteCarloQuery(projectId);
  const runMutation = useRunMonteCarloMutation(projectId ?? "");

  const [iterations, setIterations] = useState<number>(5000);
  const [seed, setSeed] = useState<number>(42);
  const [useCorrelation, setUseCorrelation] = useState<boolean>(false);
  const [rows, setRows] = useState<DistRowState[]>([]);

  useEffect(() => {
    const p = projectQuery.data;
    if (!p) return;
    setRows(
      buildInitialRows(
        p.assumptions.annual_gross_savings,
        p.assumptions.annual_operating_cost,
        p.assumptions.initial_outlay,
        p.assumptions.discount_rate,
      ),
    );
  }, [projectQuery.data]);

  if (!projectId) return <NoProjectState />;
  if (projectQuery.isLoading) {
    return <LoadingState label="Loading Monte Carlo Risk Laboratory..." />;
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
  const mc = runMutation.data ?? latestQuery.data ?? null;
  const currency = resolveDisplayCurrency(project.assumptions.currency);
  const cDigits = settings.currencyFractionDigits;

  const updateRow = (idx: number, patch: Partial<DistRowState>) => {
    setRows((prev) => prev.map((r, i) => (i === idx ? { ...r, ...patch } : r)));
  };

  const handleRunSimulation = async () => {
    const activeRows = rows.filter((r) => r.enabled);
    const distributions: DistributionSpec[] = activeRows.map((r) => {
      const scale = r.isRate ? 0.01 : 1;
      const v1 = (Number(r.p1) || 0) * scale;
      const v2 = (Number(r.p2) || 0) * scale;
      const v3 = (Number(r.p3) || 0) * scale;

      if (r.distribution === "uniform") {
        return {
          variable_key: r.key,
          distribution: "uniform",
          params: { min: v1, max: v3 || v2 },
        };
      }
      if (r.distribution === "triangular") {
        return {
          variable_key: r.key,
          distribution: "triangular",
          params: { min: v1, mode: v2, max: v3 },
        };
      }
      return {
        variable_key: r.key,
        distribution: r.distribution,
        params: { mean: v1, std: Math.max(0.0001, v2) },
      };
    });

    // Optional correlation matrix (positive correlation 0.35 between first two drivers if >=2 active)
    let correlationMatrix: number[][] | null = null;
    if (useCorrelation && distributions.length >= 2) {
      correlationMatrix = distributions.map((_, i) =>
        distributions.map((__, j) => {
          if (i === j) return 1.0;
          if ((i === 0 && j === 1) || (i === 1 && j === 0)) return 0.35;
          return 0.0;
        }),
      );
    }

    await runMutation.mutateAsync({
      iterations,
      seed,
      bins: 30,
      distributions,
      correlation_matrix: correlationMatrix,
    });
  };

  const probNegNpv = mc ? Math.max(0, 1 - mc.prob_npv_positive) : null;

  return (
    <div className="space-y-5">
      <HypotheticalNotice project={project} />

      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
            Monte Carlo Risk Laboratory
          </h1>
          <p className="mt-1 text-sm text-slate-600 dark:text-slate-400">
            Reproducible PCG64 stochastic simulation for NPV &amp; IRR probability distributions, VaR, and Expected Shortfall.
          </p>
        </div>

        <Button
          loading={runMutation.isPending}
          disabled={rows.every((r) => !r.enabled)}
          onClick={() => void handleRunSimulation()}
        >
          <Play className="h-4 w-4" aria-hidden="true" />
          Run {iterations.toLocaleString("en-IN")} Simulations
        </Button>
      </div>

      {runMutation.error && <ErrorBanner error={runMutation.error} />}

      {/* Simulation Controls */}
      <Card>
        <CardHeader>
          <div className="flex items-center gap-2">
            <Dice5 className="h-4 w-4 text-[#0F766E] dark:text-teal-400" aria-hidden="true" />
            <div>
              <CardTitle>Simulation Engine Configuration</CardTitle>
              <CardDescription>
                Choose trial count, deterministic PRNG seed, and input uncertainty distributions
              </CardDescription>
            </div>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {[1000, 5000, 10000].map((preset) => (
              <Button
                key={preset}
                size="sm"
                variant={iterations === preset ? "primary" : "outline"}
                onClick={() => setIterations(preset)}
              >
                {preset.toLocaleString("en-IN")} Runs
              </Button>
            ))}
          </div>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <TextInput
              type="number"
              step={1}
              label="PRNG Seed (Reproducibility)"
              value={seed}
              onChange={(e) => setSeed(Number(e.target.value) || 42)}
              hint="Identical seed & inputs guarantee bit-identical percentiles."
            />
            <div className="flex items-center sm:col-span-2">
              <CheckboxField
                label="Enable Correlated Gaussian Copula (ρ = +0.35 between Savings & Opex)"
                description="Models positive co-movement between operational scale savings and support costs."
                checked={useCorrelation}
                onChange={(e) => setUseCorrelation(e.target.checked)}
              />
            </div>
          </div>

          <div className="overflow-x-auto rounded-lg border border-slate-200 dark:border-slate-800">
            <table className="min-w-full divide-y divide-slate-200 text-xs dark:divide-slate-800">
              <thead className="bg-slate-50 dark:bg-slate-900">
                <tr>
                  <th className="px-3 py-2 text-left font-semibold uppercase">Active</th>
                  <th className="px-3 py-2 text-left font-semibold uppercase">Driver</th>
                  <th className="px-3 py-2 text-left font-semibold uppercase">Distribution</th>
                  <th className="px-3 py-2 text-right font-semibold uppercase">Min / Mean</th>
                  <th className="px-3 py-2 text-right font-semibold uppercase">Mode / Std</th>
                  <th className="px-3 py-2 text-right font-semibold uppercase">Max</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 bg-white dark:divide-slate-800 dark:bg-[#0F172A]">
                {rows.map((row, idx) => {
                  const isMeanStd =
                    row.distribution === "normal" || row.distribution === "lognormal";
                  return (
                    <tr key={row.key}>
                      <td className="px-3 py-2">
                        <input
                          type="checkbox"
                          aria-label={`Include ${row.label}`}
                          checked={row.enabled}
                          onChange={(e) =>
                            updateRow(idx, { enabled: e.target.checked })
                          }
                        />
                      </td>
                      <td className="px-3 py-2 font-medium">{row.label}</td>
                      <td className="px-3 py-2">
                        <SelectField
                          label=""
                          aria-label={`${row.label} distribution`}
                          value={row.distribution}
                          onChange={(e) =>
                            updateRow(idx, {
                              distribution: e.target.value as DistributionType,
                            })
                          }
                          options={[
                            { value: "triangular", label: "Triangular (Min, Mode, Max)" },
                            { value: "uniform", label: "Uniform (Min, Max)" },
                            { value: "normal", label: "Normal (Mean, Std)" },
                            { value: "lognormal", label: "Lognormal (Mean, Std)" },
                          ]}
                        />
                      </td>
                      <td className="px-3 py-2 text-right">
                        <input
                          type="number"
                          step="0.01"
                          aria-label={`${row.label} ${isMeanStd ? "mean" : "min"}`}
                          value={row.p1}
                          onChange={(e) => updateRow(idx, { p1: e.target.value })}
                          className="h-8 w-28 rounded border border-slate-300 bg-white px-2 text-right text-xs tabular-nums dark:border-slate-700 dark:bg-slate-900"
                        />
                      </td>
                      <td className="px-3 py-2 text-right">
                        <input
                          type="number"
                          step="0.01"
                          disabled={row.distribution === "uniform"}
                          aria-label={`${row.label} ${isMeanStd ? "std dev" : "mode"}`}
                          value={row.p2}
                          onChange={(e) => updateRow(idx, { p2: e.target.value })}
                          className="h-8 w-28 rounded border border-slate-300 bg-white px-2 text-right text-xs tabular-nums disabled:opacity-40 dark:border-slate-700 dark:bg-slate-900"
                        />
                      </td>
                      <td className="px-3 py-2 text-right">
                        <input
                          type="number"
                          step="0.01"
                          disabled={isMeanStd}
                          aria-label={`${row.label} max`}
                          value={row.p3}
                          onChange={(e) => updateRow(idx, { p3: e.target.value })}
                          className="h-8 w-28 rounded border border-slate-300 bg-white px-2 text-right text-xs tabular-nums disabled:opacity-40 dark:border-slate-700 dark:bg-slate-900"
                        />
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </CardContent>
      </Card>

      {/* Results Section */}
      {mc ? (
        <>
          <div className="flex items-start gap-2.5 rounded-xl border border-sky-200 bg-sky-50 px-4 py-3 text-xs text-sky-950 dark:border-sky-900/70 dark:bg-sky-950/30 dark:text-sky-200">
            <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-sky-600" aria-hidden="true" />
            <div>
              <span className="font-semibold">
                Simulation Disclaimer ({mc.correlation_mode === "correlated" ? "Correlated Copula" : "Independent Draws"}, Seed {mc.seed}):
              </span>{" "}
              {mc.disclaimer}
            </div>
          </div>

          <div className="grid grid-cols-1 gap-3.5 sm:grid-cols-2 lg:grid-cols-5">
            <KpiTile
              label="Mean Simulated NPV"
              value={formatCurrency(mc.mean_npv, currency, cDigits)}
              tone={mc.mean_npv >= 0 ? "positive" : "negative"}
              subtext={`Median: ${formatCurrency(mc.median_npv, currency, cDigits)}`}
            />
            <KpiTile
              label="P(NPV > 0) / P(NPV < 0)"
              value={`${formatDecimalPercent(mc.prob_npv_positive, 1)} / ${formatDecimalPercent(probNegNpv, 1)}`}
              tone={mc.prob_npv_positive >= 0.75 ? "positive" : "warning"}
              subtext="Probability of positive wealth"
            />
            <KpiTile
              label="P(IRR > Hurdle)"
              value={formatDecimalPercent(mc.prob_irr_above_hurdle, 1)}
              tone={mc.prob_irr_above_hurdle >= 0.75 ? "teal" : "warning"}
              subtext={`Hurdle: ${formatDecimalPercent(mc.hurdle_rate, 2)}`}
            />
            <KpiTile
              label="Value at Risk (VaR 5%)"
              value={formatCurrency(mc.var_5_pct, currency, cDigits)}
              tone={mc.var_5_pct >= 0 ? "default" : "negative"}
              subtext="5th percentile downside NPV"
            />
            <KpiTile
              label="Expected Shortfall (CVaR 5%)"
              value={formatCurrency(mc.cvar_5_pct, currency, cDigits)}
              tone={mc.cvar_5_pct >= 0 ? "default" : "negative"}
              subtext="Mean of worst 5% tail runs"
            />
          </div>

          <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
            <ChartCard
              title="Simulated NPV Distribution Histogram"
              description={`${mc.iterations.toLocaleString("en-IN")} trials (Teal ≥ 0, Rose < 0)`}
            >
              <MonteCarloHistogramChart mc={mc} currency={currency} />
            </ChartCard>
            <ChartCard
              title="Cumulative Probability S-Curve (CDF)"
              description="Vertical dashed line indicates NPV = 0 break-even boundary"
            >
              <MonteCarloCdfChart mc={mc} currency={currency} />
            </ChartCard>
          </div>

          <Card>
            <CardHeader>
              <div>
                <CardTitle>Simulated NPV Percentiles (P5 – P95)</CardTitle>
                <CardDescription>
                  Range: {formatCurrency(mc.min_npv, currency, cDigits)} to{" "}
                  {formatCurrency(mc.max_npv, currency, cDigits)} (Std Dev:{" "}
                  {formatCurrency(mc.std_npv, currency, cDigits)})
                </CardDescription>
              </div>
              <Badge variant="navy">{mc.correlation_mode}</Badge>
            </CardHeader>
            <CardContent>
              <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 lg:grid-cols-7">
                {(
                  [
                    ["P5", mc.percentiles.p5],
                    ["P10", mc.percentiles.p10],
                    ["P25", mc.percentiles.p25],
                    ["P50 (Median)", mc.percentiles.p50],
                    ["P75", mc.percentiles.p75],
                    ["P90", mc.percentiles.p90],
                    ["P95", mc.percentiles.p95],
                  ] as const
                ).map(([label, val]) => (
                  <div
                    key={label}
                    className="rounded-lg border border-slate-200 bg-slate-50 p-3 dark:border-slate-800 dark:bg-slate-900"
                  >
                    <div className="text-[11px] font-medium text-slate-500 dark:text-slate-400">
                      {label}
                    </div>
                    <div
                      className={`mt-1 text-sm font-semibold tabular-nums ${
                        val >= 0
                          ? "text-emerald-700 dark:text-emerald-400"
                          : "text-rose-700 dark:text-rose-400"
                      }`}
                    >
                      {formatCurrency(val, currency, 0)}
                    </div>
                  </div>
                ))}
              </div>
            </CardContent>
          </Card>
        </>
      ) : (
        <Card>
          <CardContent className="py-10 text-center text-sm text-slate-500 dark:text-slate-400">
            No simulation run yet for this project. Configure your uncertainty distributions above and click <strong>Run Simulations</strong>.
          </CardContent>
        </Card>
      )}
    </div>
  );
}
