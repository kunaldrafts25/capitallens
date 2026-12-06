import { AlertTriangle, BookOpen, RefreshCw } from "lucide-react";
import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { ChartCard } from "../components/charts/ChartCard";
import { NpvProfileChart } from "../components/charts/NpvProfileChart";
import { HypotheticalNotice } from "../components/common/HypotheticalNotice";
import { NoProjectState } from "../components/common/NoProjectState";
import { Badge, IrrStatusBadge } from "../components/ui/Badge";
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
import { useSettings } from "../context/SettingsContext";
import {
  usePreviewValuationMutation,
  useProjectQuery,
  useRecalculateProjectMutation,
  useUpdateProjectMutation,
} from "../hooks/useCapitalLensQueries";
import type { ValuationResult } from "../types/domain";
import {
  decimalToPercentInput,
  formatCurrency,
  formatDecimalPercent,
  formatRatio,
  formatYears,
  percentInputToDecimal,
} from "../utils/format";

export function ValuationPage() {
  const { id } = useParams<{ id: string }>();
  const { activeProjectId } = useProjectContext();
  const { settings, resolveDisplayCurrency } = useSettings();
  const projectId = id ?? activeProjectId ?? undefined;

  const projectQuery = useProjectQuery(projectId);
  const recalcMutation = useRecalculateProjectMutation(projectId ?? "");
  const previewMutation = usePreviewValuationMutation();
  const updateMutation = useUpdateProjectMutation(projectId ?? "");

  const [financeRatePct, setFinanceRatePct] = useState<string>("12");
  const [reinvestRatePct, setReinvestRatePct] = useState<string>("12");
  const [previewValuation, setPreviewValuation] = useState<ValuationResult | null>(null);
  const [savedMsg, setSavedMsg] = useState<string | null>(null);

  useEffect(() => {
    const project = projectQuery.data;
    if (!project) return;
    const fin = project.assumptions.finance_rate ?? project.assumptions.discount_rate;
    const reinv =
      project.assumptions.reinvestment_rate ?? project.assumptions.discount_rate;
    setFinanceRatePct(String(decimalToPercentInput(fin, 2)));
    setReinvestRatePct(String(decimalToPercentInput(reinv, 2)));
    setPreviewValuation(null);
  }, [projectQuery.data]);

  if (!projectId) return <NoProjectState />;
  if (projectQuery.isLoading) return <LoadingState label="Loading Valuation Engine..." />;
  if (projectQuery.error || !projectQuery.data) {
    return (
      <ErrorBanner
        error={projectQuery.error ?? "Project not found"}
        onRetry={() => void projectQuery.refetch()}
      />
    );
  }

  const project = projectQuery.data;
  const valuation = previewValuation ?? project.valuation;
  const currency = resolveDisplayCurrency(project.assumptions.currency);
  const cDigits = settings.currencyFractionDigits;
  const rDigits = settings.rateFractionDigits;

  const handlePreviewMirr = async () => {
    setSavedMsg(null);
    const fin = percentInputToDecimal(Number(financeRatePct));
    const reinv = percentInputToDecimal(Number(reinvestRatePct));
    const res = await previewMutation.mutateAsync({
      ...project.assumptions,
      finance_rate: fin,
      reinvestment_rate: reinv,
    });
    setPreviewValuation(res);
  };

  const handlePersistMirrRates = async () => {
    setSavedMsg(null);
    const fin = percentInputToDecimal(Number(financeRatePct));
    const reinv = percentInputToDecimal(Number(reinvestRatePct));
    await updateMutation.mutateAsync({
      assumptions: {
        ...project.assumptions,
        finance_rate: fin,
        reinvestment_rate: reinv,
      },
    });
    setPreviewValuation(null);
    setSavedMsg("Updated MIRR finance & reinvestment rates on project assumptions.");
  };

  return (
    <div className="space-y-5">
      <HypotheticalNotice project={project} />

      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
            Capital Budgeting Valuation
          </h1>
          <p className="mt-1 text-sm text-slate-600 dark:text-slate-400">
            Exhaustive NPV, multi-root safe IRR, MIRR, payback, profitability index, and ROI appraisal for <strong>{project.name}</strong>.
          </p>
        </div>

        <Button
          variant="outline"
          size="sm"
          loading={recalcMutation.isPending}
          onClick={() => {
            setPreviewValuation(null);
            recalcMutation.mutate();
          }}
        >
          <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
          Recalculate Snapshot
        </Button>
      </div>

      {previewMutation.error && <ErrorBanner error={previewMutation.error} />}
      {updateMutation.error && <ErrorBanner error={updateMutation.error} />}
      {savedMsg && (
        <div
          role="status"
          className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-xs font-medium text-emerald-900 dark:border-emerald-900/70 dark:bg-emerald-950/40 dark:text-emerald-200"
        >
          {savedMsg}
        </div>
      )}

      {valuation ? (
        <>
          {/* IRR Diagnostic Warning */}
          {valuation.irr_warning && (
            <div
              role="alert"
              className="flex items-start gap-2.5 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-xs text-amber-950 dark:border-amber-900/70 dark:bg-amber-950/30 dark:text-amber-200"
            >
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" aria-hidden="true" />
              <div>
                <p className="font-semibold">IRR Diagnostic Advisory ({valuation.irr_status})</p>
                <p className="mt-0.5">{valuation.irr_warning}</p>
              </div>
            </div>
          )}

          {/* Primary Metrics */}
          <div className="grid grid-cols-1 gap-3.5 sm:grid-cols-2 lg:grid-cols-4">
            <KpiTile
              label="Net Present Value (NPV)"
              value={formatCurrency(valuation.npv, currency, cDigits)}
              tone={valuation.npv > 0 ? "positive" : valuation.npv < 0 ? "negative" : "default"}
              subtext={`PV(Inflows): ${formatCurrency(valuation.pv_of_inflows, currency, 2)}`}
            />
            <KpiTile
              label="Internal Rate of Return (IRR)"
              value={
                valuation.irr !== null
                  ? formatDecimalPercent(valuation.irr, 4)
                  : valuation.irr_status === "multiple_roots"
                    ? "Multiple Roots"
                    : "Undefined"
              }
              tone={
                valuation.irr !== null && valuation.irr >= valuation.discount_rate
                  ? "positive"
                  : "warning"
              }
              badge={<IrrStatusBadge status={valuation.irr_status} />}
              subtext={`Sign changes: ${valuation.sign_changes_count}`}
            />
            <KpiTile
              label="Modified IRR (MIRR)"
              value={formatDecimalPercent(valuation.mirr, 4)}
              tone="teal"
              subtext={`Fin ${formatDecimalPercent(valuation.mirr_finance_rate, 1)} / Reinv ${formatDecimalPercent(valuation.mirr_reinvestment_rate, 1)}`}
            />
            <KpiTile
              label="Profitability Index (PI)"
              value={formatRatio(valuation.profitability_index, 4)}
              tone={(valuation.profitability_index ?? 0) >= 1 ? "positive" : "negative"}
              subtext={`PV(Outflows): ${formatCurrency(valuation.pv_of_outflows, currency, 0)}`}
            />
          </div>

          <div className="grid grid-cols-1 gap-3.5 sm:grid-cols-2 lg:grid-cols-4">
            <KpiTile
              label="Simple Payback"
              value={formatYears(valuation.simple_payback_years)}
              subtext="Undiscounted recovery"
            />
            <KpiTile
              label="Discounted Payback"
              value={formatYears(valuation.discounted_payback_years)}
              subtext={`At ${formatDecimalPercent(valuation.discount_rate, rDigits)} hurdle`}
            />
            <KpiTile
              label="Total Simple ROI"
              value={formatDecimalPercent(valuation.total_roi, 2)}
              subtext="Accounting cumulative return (ignores TVM)"
            />
            <KpiTile
              label="Annualized Simple ROI"
              value={formatDecimalPercent(valuation.annualized_roi, 2)}
              subtext="Total ROI / Horizon years"
            />
          </div>

          {/* All Detected IRR Roots */}
          <Card>
            <CardHeader>
              <div>
                <CardTitle>IRR Root Polynomial Analysis</CardTitle>
                <CardDescription>
                  Complete real root scan in (-100%, +∞) — CapitalLens never assumes a unique IRR.
                </CardDescription>
              </div>
              <IrrStatusBadge status={valuation.irr_status} />
            </CardHeader>
            <CardContent className="flex flex-wrap items-center gap-2">
              <span className="text-xs text-slate-500 dark:text-slate-400">
                Detected real roots:
              </span>
              {valuation.irr_roots.length > 0 ? (
                valuation.irr_roots.map((root, idx) => (
                  <Badge key={`${root}-${idx}`} variant="teal">
                    Root {idx + 1}: {formatDecimalPercent(root, 4)}
                  </Badge>
                ))
              ) : (
                <Badge variant="neutral">No real IRR root in (-100%, +∞)</Badge>
              )}
            </CardContent>
          </Card>

          {/* Interactive MIRR & NPV Profile */}
          <div className="grid grid-cols-1 gap-5 lg:grid-cols-3">
            <Card>
              <CardHeader>
                <div>
                  <CardTitle>MIRR Rate Controls</CardTitle>
                  <CardDescription>
                    Adjust explicit finance and reinvestment rates to eliminate IRR&apos;s unrealistic reinvestment assumption.
                  </CardDescription>
                </div>
              </CardHeader>
              <CardContent className="space-y-3.5">
                <TextInput
                  type="number"
                  step="0.1"
                  label="Finance Rate (%)"
                  suffix="%"
                  value={financeRatePct}
                  onChange={(e) => setFinanceRatePct(e.target.value)}
                />
                <TextInput
                  type="number"
                  step="0.1"
                  label="Reinvestment Rate (%)"
                  suffix="%"
                  value={reinvestRatePct}
                  onChange={(e) => setReinvestRatePct(e.target.value)}
                />
                <div className="flex flex-wrap gap-2 pt-1">
                  <Button
                    variant="outline"
                    size="sm"
                    loading={previewMutation.isPending}
                    onClick={() => void handlePreviewMirr()}
                  >
                    Preview MIRR
                  </Button>
                  <Button
                    size="sm"
                    loading={updateMutation.isPending}
                    onClick={() => void handlePersistMirrRates()}
                  >
                    Apply &amp; Save Rates
                  </Button>
                </div>
              </CardContent>
            </Card>

            <div className="lg:col-span-2">
              <ChartCard
                title="Interactive NPV Profile Curve"
                description="NPV across discount rates showing hurdle rate benchmark and IRR crossings"
              >
                <NpvProfileChart
                  profile={valuation.npv_profile}
                  hurdleRate={valuation.discount_rate}
                  irrRoots={valuation.irr_roots}
                  currency={currency}
                />
              </ChartCard>
            </div>
          </div>

          {/* Academic Formula Reference */}
          <Card>
            <CardHeader>
              <div className="flex items-center gap-2">
                <BookOpen className="h-4 w-4 text-[#0F766E] dark:text-teal-400" aria-hidden="true" />
                <div>
                  <CardTitle>Valuation Formulas &amp; Academic Interpretation</CardTitle>
                  <CardDescription>
                    Aligned with UIUC Finance &amp; IESE Corporate Finance Essentials Module 6
                  </CardDescription>
                </div>
              </div>
            </CardHeader>
            <CardContent className="grid grid-cols-1 gap-4 text-xs leading-relaxed text-slate-600 md:grid-cols-2 dark:text-slate-300">
              <div className="rounded-lg bg-slate-50 p-3 dark:bg-slate-900">
                <p className="font-semibold text-slate-900 dark:text-white">
                  Net Present Value (NPV)
                </p>
                <p className="mt-1 font-mono text-[11px]">
                  NPV = CF₀ + Σ [ CFₜ / (1 + r)ᵗ ] for t = 1..N
                </p>
                <p className="mt-1">
                  Measures absolute wealth creation above the cost of capital r. Positive NPV directly increases enterprise value.
                </p>
              </div>
              <div className="rounded-lg bg-slate-50 p-3 dark:bg-slate-900">
                <p className="font-semibold text-slate-900 dark:text-white">
                  MIRR vs. IRR &amp; ROI
                </p>
                <p className="mt-1 font-mono text-[11px]">
                  MIRR = ( FV(positive CFs @ reinv) / |PV(negative CFs @ fin)| )^(1/N) - 1
                </p>
                <p className="mt-1">
                  Unlike IRR (which assumes interim inflows reinvest at IRR itself), MIRR assumes reinvestment at realistic corporate rates. Simple ROI ignores time value of money completely.
                </p>
              </div>
            </CardContent>
          </Card>
        </>
      ) : (
        <ErrorBanner error="Valuation data unavailable." />
      )}
    </div>
  );
}
