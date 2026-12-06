import { AlertTriangle, FlaskConical, Play } from "lucide-react";
import { useState } from "react";
import { ChartCard } from "../components/charts/ChartCard";
import { CompareNpvProfilesChart } from "../components/charts/CompareCharts";
import { HypotheticalNotice } from "../components/common/HypotheticalNotice";
import { Badge, IrrStatusBadge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "../components/ui/Card";
import { ErrorBanner } from "../components/ui/ErrorBanner";
import { TextInput } from "../components/ui/Input";
import { LoadingState } from "../components/ui/LoadingState";
import { Tabs } from "../components/ui/Tabs";
import { useIrrLabCasesQuery, useIrrLabCustomMutation } from "../hooks/useCapitalLensQueries";
import type { IrrLabCaseId, IrrLabCaseResult, IrrLabOptionResult } from "../types/domain";
import {
  formatCurrency,
  formatDecimalPercent,
  formatRatio,
  percentInputToDecimal,
} from "../utils/format";

function isCaseResult(
  data: IrrLabOptionResult | IrrLabCaseResult,
): data is IrrLabCaseResult {
  return "options" in data;
}

export function IrrLabPage() {
  const casesQuery = useIrrLabCasesQuery();
  const customMutation = useIrrLabCustomMutation();

  const [selectedCaseId, setSelectedCaseId] = useState<IrrLabCaseId | "custom">(
    "multiple_roots",
  );
  const [customStreamA, setCustomStreamA] = useState("-100, 230, -132");
  const [customStreamB, setCustomStreamB] = useState("");
  const [customRatePct, setCustomRatePct] = useState("12");
  const [parseError, setParseError] = useState<string | null>(null);

  if (casesQuery.isLoading) {
    return <LoadingState label="Loading IRR Limitations Laboratory..." />;
  }

  if (casesQuery.error) {
    return (
      <ErrorBanner
        error={casesQuery.error}
        onRetry={() => void casesQuery.refetch()}
      />
    );
  }

  const cases = casesQuery.data ?? [];
  const activeCase = cases.find((c) => c.case_id === selectedCaseId) ?? cases[0];

  const handleRunCustom = async () => {
    setParseError(null);
    const parseNums = (raw: string) =>
      raw
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean)
        .map(Number);

    const streamA = parseNums(customStreamA);
    if (streamA.length < 2 || streamA.some((n) => !Number.isFinite(n))) {
      setParseError("Enter at least two comma-separated numeric cash flows (Year 0, Year 1, ...).");
      return;
    }

    let streamB: number[] | null = null;
    if (customStreamB.trim()) {
      streamB = parseNums(customStreamB);
      if (streamB.length !== streamA.length || streamB.some((n) => !Number.isFinite(n))) {
        setParseError(
          "Comparison stream must contain only numbers and match the length of Stream A.",
        );
        return;
      }
    }

    await customMutation.mutateAsync({
      label: "Custom Stream A",
      cash_flows: streamA,
      discount_rate: percentInputToDecimal(Number(customRatePct) || 12),
      comparison_cash_flows: streamB,
      comparison_label: streamB ? "Custom Stream B" : null,
    });
  };

  const tabItems = [
    ...cases.map((c) => ({
      id: c.case_id as IrrLabCaseId | "custom",
      label: c.title,
    })),
    { id: "custom" as const, label: "Custom Cash Flow Tester" },
  ];

  const customResult = customMutation.data;
  const customOptions: IrrLabOptionResult[] = customResult
    ? isCaseResult(customResult)
      ? customResult.options
      : [customResult]
    : [];

  return (
    <div className="space-y-5">
      <HypotheticalNotice />

      <div>
        <div className="flex items-center gap-2">
          <FlaskConical className="h-5 w-5 text-[#0F766E] dark:text-teal-400" aria-hidden="true" />
          <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
            IRR Limitations Laboratory
          </h1>
        </div>
        <p className="mt-1 text-sm text-slate-600 dark:text-slate-400">
          Interactive proof and numerical exploration of the 7 canonical scenarios where naive Internal Rate of Return misleads capital allocation and NPV / MIRR / incremental analysis governs.
        </p>
      </div>

      <Tabs
        tabs={tabItems}
        activeTab={selectedCaseId}
        onChange={setSelectedCaseId}
        ariaLabel="IRR Limitation Cases"
      />

      {selectedCaseId === "custom" ? (
        <div className="space-y-5">
          <Card>
            <CardHeader>
              <div>
                <CardTitle>Custom Cash Flow &amp; Multi-Root Tester</CardTitle>
                <CardDescription>
                  Enter arbitrary Year 0..N cash flows (e.g. non-conventional signs, all-positive, borrowing profile, or two competing options) to test exhaustive root discovery.
                </CardDescription>
              </div>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
                <TextInput
                  label="Cash Flow Stream A (comma-separated)"
                  value={customStreamA}
                  onChange={(e) => setCustomStreamA(e.target.value)}
                  hint="Example: -100, 230, -132 (yields 10% and 20%)"
                />
                <TextInput
                  label="Optional Comparison Stream B"
                  value={customStreamB}
                  onChange={(e) => setCustomStreamB(e.target.value)}
                  placeholder="Optional e.g. -1000, 600, 700"
                />
                <TextInput
                  type="number"
                  step="0.5"
                  label="Hurdle Rate (%)"
                  suffix="%"
                  value={customRatePct}
                  onChange={(e) => setCustomRatePct(e.target.value)}
                />
              </div>
              {parseError && <ErrorBanner error={parseError} title="Input error" />}
              {customMutation.error && <ErrorBanner error={customMutation.error} />}
              <Button
                loading={customMutation.isPending}
                onClick={() => void handleRunCustom()}
              >
                <Play className="h-4 w-4" aria-hidden="true" />
                Evaluate Custom Stream
              </Button>
            </CardContent>
          </Card>

          {customOptions.length > 0 && (
            <div className="space-y-4">
              <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                {customOptions.map((opt) => (
                  <Card key={opt.label}>
                    <CardHeader>
                      <div>
                        <CardTitle>{opt.label}</CardTitle>
                        <CardDescription>
                          CFs: [{opt.cash_flows.join(", ")}]
                        </CardDescription>
                      </div>
                      <IrrStatusBadge status={opt.valuation.irr_status} />
                    </CardHeader>
                    <CardContent className="space-y-2 text-xs">
                      <div className="flex justify-between">
                        <span className="text-slate-500">NPV at hurdle:</span>
                        <span className="font-semibold tabular-nums">
                          {formatCurrency(opt.valuation.npv, "INR", 2)}
                        </span>
                      </div>
                      <div className="flex justify-between">
                        <span className="text-slate-500">MIRR:</span>
                        <span className="font-semibold tabular-nums">
                          {formatDecimalPercent(opt.valuation.mirr, 4)}
                        </span>
                      </div>
                      <div className="flex flex-wrap items-center gap-1.5 pt-1">
                        <span className="text-slate-500">Detected Roots:</span>
                        {opt.valuation.irr_roots.length > 0 ? (
                          opt.valuation.irr_roots.map((r, i) => (
                            <Badge key={i} variant="teal">
                              {formatDecimalPercent(r, 4)}
                            </Badge>
                          ))
                        ) : (
                          <Badge variant="neutral">None</Badge>
                        )}
                      </div>
                      {opt.valuation.irr_warning && (
                        <p className="rounded bg-amber-50 p-2 text-amber-900 dark:bg-amber-950/30 dark:text-amber-200">
                          {opt.valuation.irr_warning}
                        </p>
                      )}
                    </CardContent>
                  </Card>
                ))}
              </div>

              <ChartCard
                title="Custom Stream NPV Profile"
                description="NPV across discount rates illustrating root crossings"
              >
                <CompareNpvProfilesChart
                  series={customOptions.map((opt, idx) => ({
                    id: `custom-${idx}`,
                    label: opt.label,
                    valuation: opt.valuation,
                  }))}
                  currency="INR"
                  hurdleRate={percentInputToDecimal(Number(customRatePct) || 12)}
                />
              </ChartCard>
            </div>
          )}
        </div>
      ) : (
        activeCase && (
          <div className="space-y-5">
            <Card>
              <CardHeader>
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <CardTitle className="text-base">{activeCase.title}</CardTitle>
                    <Badge variant="teal">{activeCase.academic_concept}</Badge>
                  </div>
                  <CardDescription>
                    Evaluated at hurdle rate{" "}
                    {formatDecimalPercent(activeCase.discount_rate, 2)}
                    {activeCase.crossover_rate !== null
                      ? ` • Fisher Crossover Rate: ${formatDecimalPercent(activeCase.crossover_rate, 2)}`
                      : ""}
                  </CardDescription>
                </div>
              </CardHeader>
              <CardContent className="space-y-4">
                <p className="text-sm leading-relaxed text-slate-700 dark:text-slate-300">
                  {activeCase.explanation}
                </p>

                <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                  <div className="rounded-lg border border-amber-200 bg-amber-50/80 p-3 text-xs dark:border-amber-900/60 dark:bg-amber-950/30">
                    <span className="font-semibold text-amber-900 dark:text-amber-300">
                      Naive IRR Signal:
                    </span>{" "}
                    <span className="text-amber-800 dark:text-amber-200">
                      {activeCase.naive_irr_choice}
                    </span>
                  </div>
                  <div className="rounded-lg border border-emerald-200 bg-emerald-50/80 p-3 text-xs dark:border-emerald-900/60 dark:bg-emerald-950/30">
                    <span className="font-semibold text-emerald-900 dark:text-emerald-300">
                      NPV / Economic Rule Recommendation:
                    </span>{" "}
                    <span className="text-emerald-800 dark:text-emerald-200">
                      {activeCase.npv_recommended_choice}
                    </span>
                  </div>
                </div>
              </CardContent>
            </Card>

            {/* Options Table & Cards */}
            <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
              {activeCase.options.map((opt) => (
                <Card key={opt.label}>
                  <CardHeader>
                    <div>
                      <CardTitle>{opt.label}</CardTitle>
                      <CardDescription>
                        Cash Flows: [{opt.cash_flows.map((v) => v.toLocaleString("en-IN")).join(", ")}]
                      </CardDescription>
                    </div>
                    <IrrStatusBadge status={opt.valuation.irr_status} />
                  </CardHeader>
                  <CardContent className="space-y-2 text-xs">
                    <div className="flex justify-between">
                      <span className="text-slate-500">NPV:</span>
                      <span
                        className={`font-semibold tabular-nums ${
                          opt.valuation.npv >= 0
                            ? "text-emerald-700 dark:text-emerald-400"
                            : "text-rose-700 dark:text-rose-400"
                        }`}
                      >
                        {formatCurrency(opt.valuation.npv, "INR", 2)}
                      </span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-slate-500">IRR:</span>
                      <span className="font-semibold tabular-nums">
                        {opt.valuation.irr !== null
                          ? formatDecimalPercent(opt.valuation.irr, 4)
                          : opt.valuation.irr_roots.length > 1
                            ? opt.valuation.irr_roots
                                .map((r) => formatDecimalPercent(r, 2))
                                .join(" & ")
                            : "No Real Root"}
                      </span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-slate-500">MIRR:</span>
                      <span className="font-semibold tabular-nums">
                        {formatDecimalPercent(opt.valuation.mirr, 4)}
                      </span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-slate-500">Profitability Index:</span>
                      <span className="font-semibold tabular-nums">
                        {formatRatio(opt.valuation.profitability_index, 4)}
                      </span>
                    </div>
                    {opt.valuation.irr_warning && (
                      <div className="mt-2 flex items-start gap-1.5 rounded bg-amber-50 p-2 text-amber-900 dark:bg-amber-950/40 dark:text-amber-200">
                        <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                        <span>{opt.valuation.irr_warning}</span>
                      </div>
                    )}
                  </CardContent>
                </Card>
              ))}
            </div>

            {/* Incremental Cash Flow Card (Ranking Conflict) */}
            {activeCase.incremental_cash_flows && activeCase.incremental_valuation && (
              <Card>
                <CardHeader>
                  <div>
                    <CardTitle>Incremental Cash Flow Analysis (Option B − Option A)</CardTitle>
                    <CardDescription>
                      Evaluating the incremental cash flow proves whether the larger outlay earns above the hurdle rate
                    </CardDescription>
                  </div>
                  <IrrStatusBadge status={activeCase.incremental_valuation.irr_status} />
                </CardHeader>
                <CardContent className="grid grid-cols-1 gap-4 text-xs sm:grid-cols-4">
                  <div>
                    <span className="text-slate-500">Incremental Stream</span>
                    <div className="mt-1 font-mono font-semibold">
                      [{activeCase.incremental_cash_flows.join(", ")}]
                    </div>
                  </div>
                  <div>
                    <span className="text-slate-500">Incremental NPV</span>
                    <div className="mt-1 font-semibold text-emerald-700 tabular-nums dark:text-emerald-400">
                      {formatCurrency(activeCase.incremental_valuation.npv, "INR", 2)}
                    </div>
                  </div>
                  <div>
                    <span className="text-slate-500">Incremental IRR</span>
                    <div className="mt-1 font-semibold tabular-nums">
                      {formatDecimalPercent(activeCase.incremental_valuation.irr, 4)}
                    </div>
                  </div>
                  <div>
                    <span className="text-slate-500">Crossover Rate</span>
                    <div className="mt-1 font-semibold tabular-nums">
                      {formatDecimalPercent(activeCase.crossover_rate, 2)}
                    </div>
                  </div>
                </CardContent>
              </Card>
            )}

            {/* NPV Profile Chart */}
            <ChartCard
              title="NPV Profile Comparison"
              description="Crossings at NPV = 0 identify IRR roots; intersections between curves mark Fisher crossover rates"
              heightClass="h-80"
            >
              <CompareNpvProfilesChart
                series={activeCase.options.map((opt, idx) => ({
                  id: `opt-${idx}`,
                  label: opt.label,
                  valuation: opt.valuation,
                }))}
                currency="INR"
                hurdleRate={activeCase.discount_rate}
              />
            </ChartCard>
          </div>
        )
      )}
    </div>
  );
}
