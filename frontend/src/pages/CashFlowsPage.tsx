import { Download, RotateCcw, Save } from "lucide-react";
import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import {
  AnnualCashFlowBarChart,
  CumulativeCashFlowLineChart,
} from "../components/charts/CashFlowCharts";
import { ChartCard } from "../components/charts/ChartCard";
import { HypotheticalNotice } from "../components/common/HypotheticalNotice";
import { NoProjectState } from "../components/common/NoProjectState";
import { Badge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "../components/ui/Card";
import { ErrorBanner } from "../components/ui/ErrorBanner";
import { LoadingState } from "../components/ui/LoadingState";
import { useProjectContext } from "../context/ProjectContext";
import { useSettings } from "../context/SettingsContext";
import {
  useProjectQuery,
  useUpdateProjectMutation,
} from "../hooks/useCapitalLensQueries";
import type { YearOverride } from "../types/domain";
import { downloadTextFile, sanitizeCsvCell } from "../utils/csv";
import { formatCurrency, formatNumber } from "../utils/format";

export function CashFlowsPage() {
  const { id } = useParams<{ id: string }>();
  const { activeProjectId } = useProjectContext();
  const { settings, resolveDisplayCurrency } = useSettings();
  const projectId = id ?? activeProjectId ?? undefined;

  const projectQuery = useProjectQuery(projectId);
  const updateMutation = useUpdateProjectMutation(projectId ?? "");

  const [directOverrides, setDirectOverrides] = useState<Record<number, string>>({});
  const [statusMsg, setStatusMsg] = useState<string | null>(null);

  useEffect(() => {
    const project = projectQuery.data;
    if (!project) return;
    const map: Record<number, string> = {};
    project.assumptions.annual_overrides.forEach((ov) => {
      if (ov.direct_net_cash_flow !== null && ov.direct_net_cash_flow !== undefined) {
        map[ov.period] = String(ov.direct_net_cash_flow);
      }
    });
    setDirectOverrides(map);
  }, [projectQuery.data]);

  if (!projectId) return <NoProjectState />;
  if (projectQuery.isLoading) return <LoadingState label="Loading Cash Flow Schedule..." />;
  if (projectQuery.error || !projectQuery.data) {
    return (
      <ErrorBanner
        error={projectQuery.error ?? "Project not found"}
        onRetry={() => void projectQuery.refetch()}
      />
    );
  }

  const project = projectQuery.data;
  const valuation = project.valuation;
  const rows = valuation?.cash_flows ?? [];
  const isModeA = project.assumptions.mode === "mode_a_direct";
  const currency = resolveDisplayCurrency(project.assumptions.currency);
  const digits = settings.currencyFractionDigits;

  const handleSaveOverrides = async () => {
    setStatusMsg(null);
    const overrides: YearOverride[] = [];
    for (let p = 0; p <= project.assumptions.horizon_years; p++) {
      const existing = project.assumptions.annual_overrides.find((o) => o.period === p);
      const rawStr = directOverrides[p]?.trim() ?? "";
      const parsedVal = rawStr === "" ? null : Number(rawStr);
      if (rawStr !== "" && !Number.isFinite(parsedVal)) {
        return;
      }
      if (
        parsedVal !== null ||
        (existing &&
          (existing.gross_benefit != null ||
            existing.operating_cost != null ||
            existing.capex_outflow != null ||
            existing.delta_working_capital != null ||
            existing.one_off_adjustment != null))
      ) {
        overrides.push({
          ...existing,
          period: p,
          direct_net_cash_flow: parsedVal,
        });
      }
    }

    await updateMutation.mutateAsync({
      assumptions: {
        ...project.assumptions,
        annual_overrides: overrides,
      },
    });
    setStatusMsg("Cash flow overrides saved and schedule recalculated.");
  };

  const handleClearOverrides = async () => {
    setStatusMsg(null);
    setDirectOverrides({});
    await updateMutation.mutateAsync({
      assumptions: {
        ...project.assumptions,
        annual_overrides: [],
      },
    });
    setStatusMsg("All year-level cash flow overrides cleared.");
  };

  const handleExportCsv = () => {
    const headers = [
      "Period",
      "Label",
      "Gross Benefit",
      "Operating Cost",
      "EBITDA",
      "Depreciation",
      "EBIT",
      "Tax",
      "NOPAT",
      "CapEx Outflow",
      "Delta WC",
      "Terminal Value",
      "Net Cash Flow",
      "Discount Factor",
      "Present Value",
      "Cumulative CF",
      "Cumulative PV",
    ];
    const lines = [
      headers.map(sanitizeCsvCell).join(","),
      ...rows.map((r) =>
        [
          r.period,
          r.label,
          r.gross_benefit,
          r.operating_cost,
          r.ebitda,
          r.depreciation,
          r.ebit,
          r.tax,
          r.nopat,
          r.capex_outflow,
          r.delta_working_capital,
          r.terminal_value,
          r.net_cash_flow,
          r.discount_factor,
          r.present_value,
          r.cumulative_cash_flow,
          r.cumulative_present_value,
        ]
          .map(sanitizeCsvCell)
          .join(","),
      ),
    ];
    const slug = project.name.toLowerCase().replace(/[^a-z0-9]+/g, "_");
    downloadTextFile(`${slug}_cash_flow_schedule.csv`, lines.join("\n"));
  };

  return (
    <div className="space-y-5">
      <HypotheticalNotice project={project} />

      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
              Cash Flow Model (Year 0–{project.assumptions.horizon_years})
            </h1>
            <Badge variant={isModeA ? "navy" : "teal"}>
              {isModeA ? "Mode A: Direct Schedule" : "Mode B: Unlevered FCF Waterfall"}
            </Badge>
          </div>
          <p className="mt-1 text-sm text-slate-600 dark:text-slate-400">
            {isModeA
              ? "Inspect Year 0..N cash flows or enter explicit direct net cash flow overrides (positive, negative, zero, or multi-sign) per period."
              : "Full unlevered Free Cash Flow waterfall: Gross Benefit → EBITDA → EBIT → NOPAT + Dep − CapEx − ΔWC + Terminal Value."}
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          <Button variant="outline" size="sm" onClick={handleExportCsv}>
            <Download className="h-3.5 w-3.5" aria-hidden="true" />
            Export Schedule CSV
          </Button>
          {isModeA && (
            <>
              <Button
                variant="outline"
                size="sm"
                loading={updateMutation.isPending}
                onClick={() => void handleClearOverrides()}
              >
                <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
                Clear Overrides
              </Button>
              <Button
                size="sm"
                loading={updateMutation.isPending}
                onClick={() => void handleSaveOverrides()}
              >
                <Save className="h-3.5 w-3.5" aria-hidden="true" />
                Save Overrides
              </Button>
            </>
          )}
        </div>
      </div>

      {updateMutation.error && <ErrorBanner error={updateMutation.error} />}
      {statusMsg && (
        <div
          role="status"
          className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-xs font-medium text-emerald-900 dark:border-emerald-900/70 dark:bg-emerald-950/40 dark:text-emerald-200"
        >
          {statusMsg}
        </div>
      )}

      {/* Charts */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        <ChartCard
          title="Net Cash Flow by Period"
          description="Teal bars show positive net inflows; rose bars show outflows"
        >
          <AnnualCashFlowBarChart rows={rows} currency={currency} />
        </ChartCard>
        <ChartCard
          title="Cumulative Nominal vs. Present Value"
          description="Tracks investment recovery across the project horizon"
        >
          <CumulativeCashFlowLineChart rows={rows} currency={currency} />
        </ChartCard>
      </div>

      {/* Waterfall Table */}
      <Card>
        <CardHeader>
          <div>
            <CardTitle>Year 0..N Cash Flow Schedule</CardTitle>
            <CardDescription>
              All figures displayed in {currency} with tabular-nums alignment
            </CardDescription>
          </div>
        </CardHeader>
        <CardContent>
          <div className="overflow-x-auto rounded-lg border border-slate-200 dark:border-slate-800">
            <table className="min-w-full divide-y divide-slate-200 text-xs dark:divide-slate-800">
              <thead className="bg-slate-50 dark:bg-slate-900">
                <tr>
                  <th className="px-3 py-2.5 text-left font-semibold text-slate-600 uppercase dark:text-slate-300">
                    Period
                  </th>
                  <th className="px-3 py-2.5 text-right font-semibold text-slate-600 uppercase dark:text-slate-300">
                    Gross Benefit
                  </th>
                  <th className="px-3 py-2.5 text-right font-semibold text-slate-600 uppercase dark:text-slate-300">
                    Opex
                  </th>
                  {!isModeA && (
                    <>
                      <th className="px-3 py-2.5 text-right font-semibold text-slate-600 uppercase dark:text-slate-300">
                        EBITDA
                      </th>
                      <th className="px-3 py-2.5 text-right font-semibold text-slate-600 uppercase dark:text-slate-300">
                        Dep
                      </th>
                      <th className="px-3 py-2.5 text-right font-semibold text-slate-600 uppercase dark:text-slate-300">
                        EBIT
                      </th>
                      <th className="px-3 py-2.5 text-right font-semibold text-slate-600 uppercase dark:text-slate-300">
                        Tax
                      </th>
                      <th className="px-3 py-2.5 text-right font-semibold text-slate-600 uppercase dark:text-slate-300">
                        NOPAT
                      </th>
                    </>
                  )}
                  <th className="px-3 py-2.5 text-right font-semibold text-slate-600 uppercase dark:text-slate-300">
                    CapEx
                  </th>
                  {!isModeA && (
                    <th className="px-3 py-2.5 text-right font-semibold text-slate-600 uppercase dark:text-slate-300">
                      ΔWC
                    </th>
                  )}
                  <th className="px-3 py-2.5 text-right font-semibold text-slate-600 uppercase dark:text-slate-300">
                    Terminal
                  </th>
                  {isModeA && (
                    <th className="px-3 py-2.5 text-right font-semibold text-slate-600 uppercase dark:text-slate-300">
                      Direct CF Override
                    </th>
                  )}
                  <th className="px-3 py-2.5 text-right font-semibold text-slate-600 uppercase dark:text-slate-300">
                    Net CF
                  </th>
                  <th className="px-3 py-2.5 text-right font-semibold text-slate-600 uppercase dark:text-slate-300">
                    DF
                  </th>
                  <th className="px-3 py-2.5 text-right font-semibold text-slate-600 uppercase dark:text-slate-300">
                    PV
                  </th>
                  <th className="px-3 py-2.5 text-right font-semibold text-slate-600 uppercase dark:text-slate-300">
                    Cum CF
                  </th>
                  <th className="px-3 py-2.5 text-right font-semibold text-slate-600 uppercase dark:text-slate-300">
                    Cum PV
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 bg-white dark:divide-slate-800/80 dark:bg-[#0F172A]">
                {rows.map((r) => (
                  <tr
                    key={r.period}
                    className="hover:bg-slate-50/70 dark:hover:bg-slate-800/40"
                  >
                    <td className="px-3 py-2 font-semibold whitespace-nowrap">{r.label}</td>
                    <td className="px-3 py-2 text-right tabular-nums">
                      {formatCurrency(r.gross_benefit, currency, digits)}
                    </td>
                    <td className="px-3 py-2 text-right tabular-nums">
                      {formatCurrency(r.operating_cost, currency, digits)}
                    </td>
                    {!isModeA && (
                      <>
                        <td className="px-3 py-2 text-right tabular-nums">
                          {formatCurrency(r.ebitda, currency, digits)}
                        </td>
                        <td className="px-3 py-2 text-right tabular-nums">
                          {formatCurrency(r.depreciation, currency, digits)}
                        </td>
                        <td className="px-3 py-2 text-right tabular-nums">
                          {formatCurrency(r.ebit, currency, digits)}
                        </td>
                        <td className="px-3 py-2 text-right tabular-nums">
                          {formatCurrency(r.tax, currency, digits)}
                        </td>
                        <td className="px-3 py-2 text-right tabular-nums">
                          {formatCurrency(r.nopat, currency, digits)}
                        </td>
                      </>
                    )}
                    <td className="px-3 py-2 text-right tabular-nums">
                      {formatCurrency(r.capex_outflow, currency, digits)}
                    </td>
                    {!isModeA && (
                      <td className="px-3 py-2 text-right tabular-nums">
                        {formatCurrency(r.delta_working_capital, currency, digits)}
                      </td>
                    )}
                    <td className="px-3 py-2 text-right tabular-nums">
                      {formatCurrency(r.terminal_value, currency, digits)}
                    </td>
                    {isModeA && (
                      <td className="px-3 py-1.5 text-right">
                        <input
                          type="number"
                          step="0.01"
                          aria-label={`Direct net cash flow override for ${r.label}`}
                          placeholder="Auto"
                          value={directOverrides[r.period] ?? ""}
                          onChange={(e) =>
                            setDirectOverrides((prev) => ({
                              ...prev,
                              [r.period]: e.target.value,
                            }))
                          }
                          className="h-7 w-28 rounded border border-slate-300 bg-white px-2 text-right text-xs tabular-nums focus:border-[#0F766E] focus:outline-none dark:border-slate-700 dark:bg-slate-900"
                        />
                      </td>
                    )}
                    <td
                      className={`px-3 py-2 text-right font-semibold tabular-nums ${
                        r.net_cash_flow >= 0
                          ? "text-emerald-700 dark:text-emerald-400"
                          : "text-rose-700 dark:text-rose-400"
                      }`}
                    >
                      {formatCurrency(r.net_cash_flow, currency, digits)}
                    </td>
                    <td className="px-3 py-2 text-right text-slate-500 tabular-nums dark:text-slate-400">
                      {formatNumber(r.discount_factor, 4)}
                    </td>
                    <td className="px-3 py-2 text-right tabular-nums">
                      {formatCurrency(r.present_value, currency, digits)}
                    </td>
                    <td className="px-3 py-2 text-right tabular-nums">
                      {formatCurrency(r.cumulative_cash_flow, currency, digits)}
                    </td>
                    <td
                      className={`px-3 py-2 text-right font-medium tabular-nums ${
                        r.cumulative_present_value >= 0
                          ? "text-emerald-700 dark:text-emerald-400"
                          : "text-rose-700 dark:text-rose-400"
                      }`}
                    >
                      {formatCurrency(r.cumulative_present_value, currency, digits)}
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
