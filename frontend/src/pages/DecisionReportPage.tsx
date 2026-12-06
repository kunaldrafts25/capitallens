import { zodResolver } from "@hookform/resolvers/zod";
import {
  AlertTriangle,
  CheckCircle2,
  Download,
  FileSpreadsheet,
  FileText,
  FileJson,
  ShieldCheck,
  SlidersHorizontal,
  XCircle,
} from "lucide-react";
import { useEffect, useState } from "react";
import { useForm } from "react-hook-form";
import { useParams } from "react-router-dom";
import { HypotheticalNotice } from "../components/common/HypotheticalNotice";
import { NoProjectState } from "../components/common/NoProjectState";
import { Badge, VerdictBadge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle, KpiTile } from "../components/ui/Card";
import { ErrorBanner } from "../components/ui/ErrorBanner";
import { TextInput } from "../components/ui/Input";
import { LoadingState } from "../components/ui/LoadingState";
import { useProjectContext } from "../context/ProjectContext";
import { useSettings } from "../context/SettingsContext";
import {
  useDecisionQuery,
  useEvaluateDecisionMutation,
  useProjectQuery,
} from "../hooks/useCapitalLensQueries";
import {
  decisionPreferencesSchema,
  type DecisionPreferencesFormValues,
} from "../schemas/forms";
import { api } from "../services/endpoints";
import { downloadBlob } from "../utils/csv";
import { decimalToPercentInput, percentInputToDecimal } from "../utils/format";

export function DecisionReportPage() {
  const { id } = useParams<{ id: string }>();
  const { activeProjectId } = useProjectContext();
  const { settings } = useSettings();
  const projectId = id ?? activeProjectId ?? undefined;

  const projectQuery = useProjectQuery(projectId);
  const decisionQuery = useDecisionQuery(projectId);
  const evalMutation = useEvaluateDecisionMutation(projectId ?? "");

  const [exportingFormat, setExportingFormat] = useState<string | null>(null);
  const [exportError, setExportError] = useState<unknown>(null);

  const form = useForm<DecisionPreferencesFormValues>({
    resolver: zodResolver(decisionPreferencesSchema),
    defaultValues: {
      max_payback_years: settings.defaultDecisionPreferences.max_payback_years,
      max_negative_npv_prob_pct: decimalToPercentInput(
        settings.defaultDecisionPreferences.max_negative_npv_prob,
        1,
      ),
      npv_breakeven_tolerance: settings.defaultDecisionPreferences.npv_breakeven_tolerance,
      min_pi: settings.defaultDecisionPreferences.min_pi,
    },
  });

  useEffect(() => {
    form.reset({
      max_payback_years: settings.defaultDecisionPreferences.max_payback_years,
      max_negative_npv_prob_pct: decimalToPercentInput(
        settings.defaultDecisionPreferences.max_negative_npv_prob,
        1,
      ),
      npv_breakeven_tolerance: settings.defaultDecisionPreferences.npv_breakeven_tolerance,
      min_pi: settings.defaultDecisionPreferences.min_pi,
    });
  }, [settings.defaultDecisionPreferences, form]);

  if (!projectId) return <NoProjectState />;
  if (projectQuery.isLoading || decisionQuery.isLoading) {
    return <LoadingState label="Generating Explainable Decision Report..." />;
  }
  if (projectQuery.error || decisionQuery.error || !projectQuery.data) {
    return (
      <ErrorBanner
        error={projectQuery.error ?? decisionQuery.error ?? "Failed to load decision report"}
        onRetry={() => {
          void projectQuery.refetch();
          void decisionQuery.refetch();
        }}
      />
    );
  }

  const project = projectQuery.data;
  const decision = evalMutation.data ?? decisionQuery.data;

  const handleApplyPreferences = form.handleSubmit(async (values) => {
    await evalMutation.mutateAsync({
      max_payback_years: values.max_payback_years,
      max_negative_npv_prob: percentInputToDecimal(values.max_negative_npv_prob_pct),
      npv_breakeven_tolerance: values.npv_breakeven_tolerance,
      min_pi: values.min_pi,
    });
  });

  const handleDownload = async (format: "pdf" | "excel" | "csv" | "json") => {
    setExportError(null);
    setExportingFormat(format);
    const slug = project.name.toLowerCase().replace(/[^a-z0-9]+/g, "_");
    try {
      const result =
        format === "pdf"
          ? await api.exportPdf(project.id, slug)
          : format === "excel"
            ? await api.exportExcel(project.id, slug)
            : format === "csv"
              ? await api.exportCsv(project.id, slug)
              : await api.exportJson(project.id, slug);
      downloadBlob(result.filename, result.blob);
    } catch (err) {
      setExportError(err);
    } finally {
      setExportingFormat(null);
    }
  };

  const numReg = (name: keyof DecisionPreferencesFormValues) =>
    form.register(name, {
      setValueAs: (v) => (v === "" ? 0 : Number(v)),
    });

  return (
    <div className="space-y-5">
      <HypotheticalNotice project={project} />

      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
            Executive Decision Report
          </h1>
          <p className="mt-1 text-sm text-slate-600 dark:text-slate-400">
            Explainable investment appraisal scorecard, risk tolerances, and audit-grade exports for <strong>{project.name}</strong>.
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          <Button
            variant="outline"
            size="sm"
            loading={exportingFormat === "json"}
            onClick={() => void handleDownload("json")}
          >
            <FileJson className="h-3.5 w-3.5" aria-hidden="true" />
            Export JSON
          </Button>
          <Button
            variant="outline"
            size="sm"
            loading={exportingFormat === "csv"}
            onClick={() => void handleDownload("csv")}
          >
            <Download className="h-3.5 w-3.5" aria-hidden="true" />
            Export CSV
          </Button>
          <Button
            variant="outline"
            size="sm"
            loading={exportingFormat === "excel"}
            onClick={() => void handleDownload("excel")}
          >
            <FileSpreadsheet className="h-3.5 w-3.5" aria-hidden="true" />
            Export Excel (.xlsx)
          </Button>
          <Button
            size="sm"
            loading={exportingFormat === "pdf"}
            onClick={() => void handleDownload("pdf")}
          >
            <FileText className="h-3.5 w-3.5" aria-hidden="true" />
            Download PDF Brief
          </Button>
        </div>
      </div>

      {Boolean(exportError) && <ErrorBanner error={exportError} title="Export failed" />}
      {Boolean(evalMutation.error) && <ErrorBanner error={evalMutation.error} />}

      {/* Risk Tolerance Form */}
      <Card>
        <CardHeader>
          <div className="flex items-center gap-2">
            <SlidersHorizontal className="h-4 w-4 text-[#0F766E] dark:text-teal-400" aria-hidden="true" />
            <div>
              <CardTitle>Decision Policy &amp; Risk Tolerance Thresholds</CardTitle>
              <CardDescription>
                Customize governance thresholds to re-evaluate the investment recommendation
              </CardDescription>
            </div>
          </div>
          <Button
            size="sm"
            loading={evalMutation.isPending}
            onClick={() => void handleApplyPreferences()}
          >
            Re-Evaluate Verdict
          </Button>
        </CardHeader>
        <CardContent className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <TextInput
            type="number"
            step="0.5"
            label="Max Payback Period (Years)"
            error={form.formState.errors.max_payback_years?.message}
            {...numReg("max_payback_years")}
          />
          <TextInput
            type="number"
            step="1"
            label="Max P(NPV < 0) Tolerance (%)"
            suffix="%"
            error={form.formState.errors.max_negative_npv_prob_pct?.message}
            {...numReg("max_negative_npv_prob_pct")}
          />
          <TextInput
            type="number"
            step="1000"
            label="NPV Break-Even Band (±INR)"
            error={form.formState.errors.npv_breakeven_tolerance?.message}
            {...numReg("npv_breakeven_tolerance")}
          />
          <TextInput
            type="number"
            step="0.05"
            label="Minimum Profitability Index"
            error={form.formState.errors.min_pi?.message}
            {...numReg("min_pi")}
          />
        </CardContent>
      </Card>

      {decision && (
        <>
          {/* Verdict Banner */}
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
            <Card className="lg:col-span-2">
              <CardHeader>
                <div className="flex items-center gap-2">
                  <ShieldCheck className="h-5 w-5 text-[#0F766E] dark:text-teal-400" aria-hidden="true" />
                  <CardTitle className="text-base">{decision.headline}</CardTitle>
                </div>
                <VerdictBadge verdict={decision.verdict} label={decision.status_label} />
              </CardHeader>
              <CardContent className="space-y-3">
                <p className="text-sm leading-relaxed text-slate-700 dark:text-slate-300">
                  {decision.executive_rationale}
                </p>
                <p className="rounded-lg bg-slate-50 px-3 py-2 text-xs text-slate-500 dark:bg-slate-900 dark:text-slate-400">
                  {decision.disclaimer}
                </p>
              </CardContent>
            </Card>

            <div className="grid grid-cols-1 gap-3.5">
              <KpiTile
                label="Decision Confidence Score"
                value={`${decision.confidence_score.toFixed(1)} / 100`}
                tone={
                  decision.confidence_score >= 70
                    ? "positive"
                    : decision.confidence_score >= 45
                      ? "warning"
                      : "negative"
                }
                badge={<VerdictBadge verdict={decision.verdict} />}
                subtext={`Status: ${decision.status_label}`}
              />
              <KpiTile
                label="Criteria Passed"
                value={`${decision.criteria.filter((c) => c.passed).length} of ${decision.criteria.length}`}
                tone="teal"
                subtext="Weighted multi-metric decision scorecard"
              />
            </div>
          </div>

          {/* Weighted Criteria Table */}
          <Card>
            <CardHeader>
              <div>
                <CardTitle>Weighted Decision Criteria Scorecard</CardTitle>
                <CardDescription>
                  Transparent rule-by-rule evaluation against capital budgeting thresholds
                </CardDescription>
              </div>
            </CardHeader>
            <CardContent>
              <div className="overflow-x-auto rounded-lg border border-slate-200 dark:border-slate-800">
                <table className="min-w-full divide-y divide-slate-200 text-xs dark:divide-slate-800">
                  <thead className="bg-slate-50 dark:bg-slate-900">
                    <tr>
                      <th className="px-3 py-2.5 text-left font-semibold uppercase">Criterion</th>
                      <th className="px-3 py-2.5 text-right font-semibold uppercase">Actual</th>
                      <th className="px-3 py-2.5 text-right font-semibold uppercase">Threshold</th>
                      <th className="px-3 py-2.5 text-center font-semibold uppercase">Status</th>
                      <th className="px-3 py-2.5 text-right font-semibold uppercase">Weight</th>
                      <th className="px-3 py-2.5 text-right font-semibold uppercase">Score</th>
                      <th className="px-3 py-2.5 text-left font-semibold uppercase">Rationale</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 bg-white dark:divide-slate-800 dark:bg-[#0F172A]">
                    {decision.criteria.map((c) => (
                      <tr key={c.key}>
                        <td className="px-3 py-2.5 font-semibold">{c.label}</td>
                        <td className="px-3 py-2.5 text-right font-medium tabular-nums">
                          {c.actual_display}
                        </td>
                        <td className="px-3 py-2.5 text-right text-slate-500 tabular-nums dark:text-slate-400">
                          {c.threshold_display}
                        </td>
                        <td className="px-3 py-2.5 text-center">
                          {c.passed ? (
                            <Badge variant="success">
                              <CheckCircle2 className="h-3 w-3" aria-hidden="true" />
                              Pass
                            </Badge>
                          ) : (
                            <Badge variant="danger">
                              <XCircle className="h-3 w-3" aria-hidden="true" />
                              Flag
                            </Badge>
                          )}
                        </td>
                        <td className="px-3 py-2.5 text-right tabular-nums">
                          {(c.weight * 100).toFixed(0)}%
                        </td>
                        <td className="px-3 py-2.5 text-right font-semibold tabular-nums">
                          {c.score.toFixed(1)}
                        </td>
                        <td className="px-3 py-2.5 text-slate-600 dark:text-slate-300">
                          {c.rationale}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </CardContent>
          </Card>

          {/* Contradictions, Assumptions, Risks & Actions */}
          <div className="grid grid-cols-1 gap-5 md:grid-cols-2">
            <Card>
              <CardHeader>
                <div className="flex items-center gap-2">
                  <AlertTriangle className="h-4 w-4 text-amber-600" aria-hidden="true" />
                  <CardTitle>Contradictory Indicators &amp; Key Risks</CardTitle>
                </div>
              </CardHeader>
              <CardContent className="space-y-4 text-xs">
                <div>
                  <h3 className="font-semibold text-slate-900 dark:text-white">
                    Contradictory Signals
                  </h3>
                  {decision.contradictory_indicators.length > 0 ? (
                    <ul className="mt-1.5 list-disc space-y-1 pl-4 text-amber-800 dark:text-amber-300">
                      {decision.contradictory_indicators.map((item, i) => (
                        <li key={i}>{item}</li>
                      ))}
                    </ul>
                  ) : (
                    <p className="mt-1 text-slate-500">
                      No contradictory valuation indicators detected across NPV, IRR, MIRR, and Payback.
                    </p>
                  )}
                </div>
                <div>
                  <h3 className="font-semibold text-slate-900 dark:text-white">
                    Identified Key Risks
                  </h3>
                  <ul className="mt-1.5 list-disc space-y-1 pl-4 text-slate-600 dark:text-slate-300">
                    {decision.key_risks.map((r, i) => (
                      <li key={i}>{r}</li>
                    ))}
                  </ul>
                </div>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Key Drivers &amp; Management Actions</CardTitle>
              </CardHeader>
              <CardContent className="space-y-4 text-xs">
                <div>
                  <h3 className="font-semibold text-slate-900 dark:text-white">
                    Assumptions Impacting Decision
                  </h3>
                  <ul className="mt-1.5 list-disc space-y-1 pl-4 text-slate-600 dark:text-slate-300">
                    {decision.assumptions_impacting_decision.map((a, i) => (
                      <li key={i}>{a}</li>
                    ))}
                  </ul>
                </div>
                <div>
                  <h3 className="font-semibold text-slate-900 dark:text-white">
                    Recommended Management Actions
                  </h3>
                  <ul className="mt-1.5 list-disc space-y-1 pl-4 text-emerald-800 dark:text-emerald-300">
                    {decision.recommended_actions.map((act, i) => (
                      <li key={i}>{act}</li>
                    ))}
                  </ul>
                </div>
              </CardContent>
            </Card>
          </div>
        </>
      )}
    </div>
  );
}
