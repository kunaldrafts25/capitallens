import { BookOpen, CheckCircle2, Download, GraduationCap } from "lucide-react";
import { HypotheticalNotice } from "../components/common/HypotheticalNotice";
import { Badge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "../components/ui/Card";
import { ErrorBanner } from "../components/ui/ErrorBanner";
import { LoadingState } from "../components/ui/LoadingState";
import { useResearchSummaryQuery } from "../hooks/useCapitalLensQueries";
import { downloadTextFile } from "../utils/csv";
import { formatDecimalPercent, formatINR, formatRatio, formatYears } from "../utils/format";

export function ResearchPage() {
  const researchQuery = useResearchSummaryQuery();

  if (researchQuery.isLoading) {
    return <LoadingState label="Loading Research & Evidence Center..." />;
  }

  const summary = researchQuery.data;
  const base = summary?.base_case_results as Record<string, unknown> | undefined;
  const detailed = summary?.detailed_case_results as Record<string, unknown> | undefined;

  const numVal = (obj: Record<string, unknown> | undefined, key: string): number | null => {
    const v = obj?.[key];
    return typeof v === "number" && Number.isFinite(v) ? v : null;
  };

  return (
    <div className="space-y-5">
      <HypotheticalNotice />

      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <BookOpen className="h-5 w-5 text-[#0F766E] dark:text-teal-400" aria-hidden="true" />
            <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
              Research &amp; Evidence Center
            </h1>
          </div>
          <p className="mt-1 text-sm text-slate-600 dark:text-slate-400">
            Reproducible research outputs, independent mathematical verification, and MAHE MBA Finance Capstone evidence.
          </p>
        </div>

        {summary && (
          <Button
            variant="outline"
            size="sm"
            onClick={() =>
              downloadTextFile(
                "capitallens_research_summary.json",
                JSON.stringify(summary, null, 2),
                "application/json;charset=utf-8",
              )
            }
          >
            <Download className="h-3.5 w-3.5" aria-hidden="true" />
            Download Research JSON Evidence
          </Button>
        )}
      </div>

      {researchQuery.error && (
        <ErrorBanner
          error={researchQuery.error}
          title="Unable to fetch /api/v1/research/summary"
          onRetry={() => void researchQuery.refetch()}
        />
      )}

      {/* Academic Identity Card */}
      <Card>
        <CardHeader>
          <div className="flex items-center gap-2">
            <GraduationCap className="h-5 w-5 text-[#0F766E] dark:text-teal-400" aria-hidden="true" />
            <div>
              <CardTitle>Academic Project Governance &amp; Course Alignment</CardTitle>
              <CardDescription>
                Submission Format: Annexure 6 • Hypothetical Financial Services Pricing Operations Automation Case
              </CardDescription>
            </div>
          </div>
          <Badge variant="navy">MAHE MBO649 Track 2B</Badge>
        </CardHeader>
        <CardContent className="grid grid-cols-1 gap-4 text-xs sm:grid-cols-2 lg:grid-cols-3">
          <div className="rounded-lg bg-slate-50 p-3 dark:bg-slate-900">
            <div className="text-slate-500 dark:text-slate-400">Institution &amp; Program</div>
            <div className="mt-1 font-semibold">
              Manipal Academy of Higher Education (MAHE) — MBA Finance, Sem 4
            </div>
          </div>
          <div className="rounded-lg bg-slate-50 p-3 dark:bg-slate-900">
            <div className="text-slate-500 dark:text-slate-400">Student &amp; Course Code</div>
            <div className="mt-1 font-semibold">
              Sweta Kumari • MBO649 Capstone Project (Track 2B)
            </div>
          </div>
          <div className="rounded-lg bg-slate-50 p-3 dark:bg-slate-900">
            <div className="text-slate-500 dark:text-slate-400">Coursera Reference Courses</div>
            <div className="mt-1 font-semibold">
              Introduction to Finance (UIUC) &amp; Corporate Finance Essentials (IESE, Module 6)
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Simplified Mode A vs Detailed Mode B Comparison */}
      <Card>
        <CardHeader>
          <div>
            <CardTitle>Simplified Mode A Benchmark vs. Detailed Mode B FCF Case</CardTitle>
            <CardDescription>
              Demonstrates how incorporating tax (25%), depreciation, realization ramp, and working capital alters capital budgeting feasibility
            </CardDescription>
          </div>
          {summary?.available ? (
            <Badge variant="success">
              <CheckCircle2 className="h-3 w-3" aria-hidden="true" />
              Verified Pipeline Results Loaded
            </Badge>
          ) : (
            <Badge variant="warning">Canonical Anchor Preview</Badge>
          )}
        </CardHeader>
        <CardContent>
          <div className="overflow-x-auto rounded-lg border border-slate-200 dark:border-slate-800">
            <table className="min-w-full divide-y divide-slate-200 text-xs dark:divide-slate-800">
              <thead className="bg-slate-50 dark:bg-slate-900">
                <tr>
                  <th className="px-3.5 py-2.5 text-left font-semibold uppercase">Metric</th>
                  <th className="px-3.5 py-2.5 text-right font-semibold uppercase">
                    Mode A Simplified Benchmark
                  </th>
                  <th className="px-3.5 py-2.5 text-right font-semibold uppercase">
                    Mode B Detailed FCF Case
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 bg-white dark:divide-slate-800 dark:bg-[#0F172A]">
                <tr>
                  <td className="px-3.5 py-2.5 font-medium">Net Present Value (NPV @ 12%)</td>
                  <td className="px-3.5 py-2.5 text-right font-semibold tabular-nums">
                    {formatINR(numVal(base, "npv") ?? 203582.15, 2)}
                  </td>
                  <td className="px-3.5 py-2.5 text-right font-semibold tabular-nums">
                    {numVal(detailed, "npv") !== null
                      ? formatINR(numVal(detailed, "npv"), 2)
                      : "Pending pipeline run"}
                  </td>
                </tr>
                <tr>
                  <td className="px-3.5 py-2.5 font-medium">Internal Rate of Return (IRR)</td>
                  <td className="px-3.5 py-2.5 text-right tabular-nums">
                    {formatDecimalPercent(numVal(base, "irr") ?? 0.15238237, 4)}
                  </td>
                  <td className="px-3.5 py-2.5 text-right tabular-nums">
                    {numVal(detailed, "irr") !== null
                      ? formatDecimalPercent(numVal(detailed, "irr"), 4)
                      : "Pending pipeline run"}
                  </td>
                </tr>
                <tr>
                  <td className="px-3.5 py-2.5 font-medium">Profitability Index (PI)</td>
                  <td className="px-3.5 py-2.5 text-right tabular-nums">
                    {formatRatio(numVal(base, "profitability_index") ?? 1.08143286, 4)}
                  </td>
                  <td className="px-3.5 py-2.5 text-right tabular-nums">
                    {numVal(detailed, "profitability_index") !== null
                      ? formatRatio(numVal(detailed, "profitability_index"), 4)
                      : "Pending pipeline run"}
                  </td>
                </tr>
                <tr>
                  <td className="px-3.5 py-2.5 font-medium">Simple Payback</td>
                  <td className="px-3.5 py-2.5 text-right tabular-nums">
                    {formatYears(numVal(base, "simple_payback_years") ?? 3.333333)}
                  </td>
                  <td className="px-3.5 py-2.5 text-right tabular-nums">
                    {numVal(detailed, "simple_payback_years") !== null
                      ? formatYears(numVal(detailed, "simple_payback_years"))
                      : "Pending pipeline run"}
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </CardContent>
      </Card>

      {/* Pipeline Verification & Artifacts */}
      <div className="grid grid-cols-1 gap-5 md:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Mathematical Cross-Reconciliation</CardTitle>
            <CardDescription>
              Independent numpy_financial &amp; analytical formula parity check
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-2 text-xs text-slate-600 dark:text-slate-300">
            {summary?.reconciliation_report ? (
              <pre className="max-h-64 overflow-auto rounded-lg bg-slate-950 p-3 font-mono text-[11px] text-emerald-300">
                {JSON.stringify(summary.reconciliation_report, null, 2)}
              </pre>
            ) : (
              <p>
                Run <code className="font-mono">python scripts/run_research_pipeline.py</code> to generate full reconciliation evidence in <code className="font-mono">research/verification/reconciliation_report.json</code>.
              </p>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Reproducible Research Artifacts</CardTitle>
            <CardDescription>
              Datasets, figures, and executed Jupyter notebook outputs
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-2 text-xs">
            <ul className="list-disc space-y-1 pl-4 text-slate-600 dark:text-slate-300">
              <li>
                <code className="font-mono">research/datasets/base_case_assumptions.csv</code> &amp;{" "}
                <code className="font-mono">detailed_case_assumptions.csv</code>
              </li>
              <li>
                <code className="font-mono">research/notebooks/CapitalLens_Research_Analysis.ipynb</code>
              </li>
              <li>
                <code className="font-mono">artifacts/excel/CapitalLens_Financial_Model.xlsx</code>
              </li>
            </ul>
            {summary?.figures && summary.figures.length > 0 && (
              <div className="pt-2">
                <p className="font-semibold text-slate-900 dark:text-white">
                  Generated Figures ({summary.figures.length}):
                </p>
                <div className="mt-1.5 flex flex-wrap gap-1.5">
                  {summary.figures.map((fig) => (
                    <Badge key={fig} variant="neutral">
                      {fig}
                    </Badge>
                  ))}
                </div>
              </div>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
