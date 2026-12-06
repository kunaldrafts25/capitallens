import { AlertTriangle, GitCompare } from "lucide-react";
import { useEffect, useState } from "react";
import { ChartCard } from "../components/charts/ChartCard";
import { CompareNpvProfilesChart } from "../components/charts/CompareCharts";
import { HypotheticalNotice } from "../components/common/HypotheticalNotice";
import { NoProjectState } from "../components/common/NoProjectState";
import { Badge, IrrStatusBadge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "../components/ui/Card";
import { ErrorBanner } from "../components/ui/ErrorBanner";
import { LoadingState } from "../components/ui/LoadingState";
import { useProjectContext } from "../context/ProjectContext";
import { useSettings } from "../context/SettingsContext";
import { useCompareProjectsMutation } from "../hooks/useCapitalLensQueries";
import { formatCurrency, formatDecimalPercent, formatRatio, formatYears } from "../utils/format";

export function ComparePage() {
  const { projects, isLoadingProjects, projectsError } = useProjectContext();
  const { settings, resolveDisplayCurrency } = useSettings();
  const compareMutation = useCompareProjectsMutation();

  const [selectedIds, setSelectedIds] = useState<string[]>([]);

  useEffect(() => {
    if (projects.length >= 2 && selectedIds.length === 0) {
      const initial = projects.slice(0, Math.min(3, projects.length)).map((p) => p.id);
      setSelectedIds(initial);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [projects]);

  useEffect(() => {
    if (selectedIds.length >= 2) {
      compareMutation.mutate(selectedIds);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedIds.join(",")]);

  if (isLoadingProjects) {
    return <LoadingState label="Loading Investment Comparison..." />;
  }

  if (projectsError) {
    return <ErrorBanner error={projectsError} />;
  }

  if (projects.length === 0) {
    return <NoProjectState />;
  }

  const toggleProject = (id: string) => {
    setSelectedIds((prev) =>
      prev.includes(id) ? prev.filter((item) => item !== id) : [...prev, id],
    );
  };

  const result = compareMutation.data;
  const cDigits = settings.currencyFractionDigits;
  const rDigits = settings.rateFractionDigits;
  const displayCurrency = resolveDisplayCurrency("INR");

  return (
    <div className="space-y-5">
      <HypotheticalNotice />

      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <GitCompare className="h-5 w-5 text-[#0F766E] dark:text-teal-400" aria-hidden="true" />
            <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
              Investment Comparison
            </h1>
          </div>
          <p className="mt-1 text-sm text-slate-600 dark:text-slate-400">
            Select two or more projects to inspect side-by-side KPI matrices, overlaid NPV profiles, ranking conflicts, and incremental cash flow deltas.
          </p>
        </div>

        <Button
          size="sm"
          disabled={selectedIds.length < 2}
          loading={compareMutation.isPending}
          onClick={() => compareMutation.mutate(selectedIds)}
        >
          Refresh Comparison
        </Button>
      </div>

      {compareMutation.error && <ErrorBanner error={compareMutation.error} />}

      {/* Multi-Project Checkboxes */}
      <Card>
        <CardHeader>
          <div>
            <CardTitle>Select Projects to Compare</CardTitle>
            <CardDescription>Choose at least 2 projects</CardDescription>
          </div>
        </CardHeader>
        <CardContent className="flex flex-wrap gap-3">
          {projects.map((p) => {
            const checked = selectedIds.includes(p.id);
            return (
              <label
                key={p.id}
                className={`flex cursor-pointer items-center gap-2 rounded-lg border px-3 py-2 text-xs font-medium transition-colors ${
                  checked
                    ? "border-[#0F766E] bg-teal-50/70 text-teal-950 dark:border-emerald-500 dark:bg-emerald-950/30 dark:text-emerald-200"
                    : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300"
                }`}
              >
                <input
                  type="checkbox"
                  checked={checked}
                  onChange={() => toggleProject(p.id)}
                />
                <span>{p.name}</span>
              </label>
            );
          })}
        </CardContent>
      </Card>

      {selectedIds.length < 2 ? (
        <Card>
          <CardContent className="py-8 text-center text-sm text-slate-500">
            Select at least two projects above to run multi-project capital budgeting comparison.
          </CardContent>
        </Card>
      ) : (
        result && (
          <>
            {result.ranking_conflict_detected && (
              <div
                role="alert"
                className="flex items-start gap-2.5 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-xs text-amber-950 dark:border-amber-900/70 dark:bg-amber-950/30 dark:text-amber-200"
              >
                <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" aria-hidden="true" />
                <div>
                  <p className="font-semibold">NPV vs. IRR Ranking Conflict Detected</p>
                  <p className="mt-0.5">
                    The project with the highest IRR differs from the project maximizing NPV. For mutually exclusive alternatives, NPV maximizes enterprise wealth and incremental cash flow evaluation resolves the conflict.
                  </p>
                </div>
              </div>
            )}

            {/* KPI Comparison Matrix */}
            <Card>
              <CardHeader>
                <div>
                  <CardTitle>Side-by-Side KPI Matrix</CardTitle>
                  <CardDescription>
                    Best NPV and Best IRR leaders highlighted
                  </CardDescription>
                </div>
              </CardHeader>
              <CardContent>
                <div className="overflow-x-auto rounded-lg border border-slate-200 dark:border-slate-800">
                  <table className="min-w-full divide-y divide-slate-200 text-xs dark:divide-slate-800">
                    <thead className="bg-slate-50 dark:bg-slate-900">
                      <tr>
                        <th className="px-3 py-2.5 text-left font-semibold uppercase">Project</th>
                        <th className="px-3 py-2.5 text-right font-semibold uppercase">Outlay</th>
                        <th className="px-3 py-2.5 text-right font-semibold uppercase">Hurdle</th>
                        <th className="px-3 py-2.5 text-right font-semibold uppercase">NPV</th>
                        <th className="px-3 py-2.5 text-right font-semibold uppercase">IRR</th>
                        <th className="px-3 py-2.5 text-right font-semibold uppercase">MIRR</th>
                        <th className="px-3 py-2.5 text-right font-semibold uppercase">PI</th>
                        <th className="px-3 py-2.5 text-right font-semibold uppercase">Simple Payback</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100 bg-white dark:divide-slate-800 dark:bg-[#0F172A]">
                      {result.projects.map(({ project, valuation }) => {
                        const isBestNpv = result.best_npv_project_id === project.id;
                        const isBestIrr = result.best_irr_project_id === project.id;
                        const cur = resolveDisplayCurrency(project.assumptions.currency);
                        return (
                          <tr key={project.id}>
                            <td className="px-3 py-2.5 font-semibold">
                              <div className="flex flex-wrap items-center gap-1.5">
                                <span>{project.name}</span>
                                {isBestNpv && <Badge variant="success">Top NPV</Badge>}
                                {isBestIrr && <Badge variant="teal">Top IRR</Badge>}
                              </div>
                            </td>
                            <td className="px-3 py-2.5 text-right tabular-nums">
                              {formatCurrency(project.assumptions.initial_outlay, cur, 0)}
                            </td>
                            <td className="px-3 py-2.5 text-right tabular-nums">
                              {formatDecimalPercent(valuation.discount_rate, rDigits)}
                            </td>
                            <td
                              className={`px-3 py-2.5 text-right font-semibold tabular-nums ${
                                valuation.npv >= 0
                                  ? "text-emerald-700 dark:text-emerald-400"
                                  : "text-rose-700 dark:text-rose-400"
                              }`}
                            >
                              {formatCurrency(valuation.npv, cur, cDigits)}
                            </td>
                            <td className="px-3 py-2.5 text-right tabular-nums">
                              <div className="inline-flex items-center gap-1.5">
                                <span>{formatDecimalPercent(valuation.irr, rDigits)}</span>
                                <IrrStatusBadge status={valuation.irr_status} />
                              </div>
                            </td>
                            <td className="px-3 py-2.5 text-right tabular-nums">
                              {formatDecimalPercent(valuation.mirr, rDigits)}
                            </td>
                            <td className="px-3 py-2.5 text-right tabular-nums">
                              {formatRatio(valuation.profitability_index, 4)}
                            </td>
                            <td className="px-3 py-2.5 text-right tabular-nums">
                              {formatYears(valuation.simple_payback_years)}
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              </CardContent>
            </Card>

            {/* Overlaid NPV Profiles */}
            <ChartCard
              title="Overlaid NPV Profiles"
              description="Compare sensitivity to discount rate across selected projects"
              heightClass="h-80"
            >
              <CompareNpvProfilesChart
                series={result.projects.map(({ project, valuation }) => ({
                  id: project.id,
                  label: project.name,
                  valuation,
                }))}
                currency={displayCurrency}
              />
            </ChartCard>

            {/* Incremental Cash Flow Analysis */}
            {result.incremental_comparisons.length > 0 && (
              <Card>
                <CardHeader>
                  <div>
                    <CardTitle>Pairwise Incremental Cash Flow Analysis</CardTitle>
                    <CardDescription>
                      Evaluates whether the incremental outlay between alternatives generates positive incremental NPV
                    </CardDescription>
                  </div>
                </CardHeader>
                <CardContent className="space-y-4">
                  {result.incremental_comparisons.map((pair, idx) => (
                    <div
                      key={idx}
                      className="rounded-lg border border-slate-200 bg-slate-50/70 p-4 text-xs dark:border-slate-800 dark:bg-slate-900"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="font-semibold text-slate-900 dark:text-white">
                          {pair.challenger_project_name} − {pair.base_project_name}
                        </span>
                        {pair.ranking_conflict && (
                          <Badge variant="warning">Ranking Conflict</Badge>
                        )}
                      </div>
                      <p className="mt-1.5 text-slate-600 dark:text-slate-300">
                        {pair.explanation}
                      </p>
                      <div className="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-3">
                        <div>
                          <span className="text-slate-500">Incremental NPV: </span>
                          <span className="font-semibold tabular-nums">
                            {formatCurrency(pair.incremental_valuation.npv, displayCurrency, cDigits)}
                          </span>
                        </div>
                        <div>
                          <span className="text-slate-500">Incremental IRR: </span>
                          <span className="font-semibold tabular-nums">
                            {formatDecimalPercent(pair.incremental_valuation.irr, 2)}
                          </span>
                        </div>
                        <div>
                          <span className="text-slate-500">Crossover Rate: </span>
                          <span className="font-semibold tabular-nums">
                            {formatDecimalPercent(pair.crossover_rate, 2)}
                          </span>
                        </div>
                      </div>
                    </div>
                  ))}
                </CardContent>
              </Card>
            )}
          </>
        )
      )}
    </div>
  );
}
