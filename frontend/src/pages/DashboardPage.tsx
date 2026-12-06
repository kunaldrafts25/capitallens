import { useQuery } from "@tanstack/react-query";
import { ArrowRight, ShieldCheck, AlertCircle, RefreshCw } from "lucide-react";
import { useMemo } from "react";
import { Link } from "react-router-dom";
import {
  AnnualCashFlowBarChart,
  CumulativeCashFlowLineChart,
  DiscountedCashFlowBarChart,
} from "../components/charts/CashFlowCharts";
import { ChartCard } from "../components/charts/ChartCard";
import { CostBreakdownChart } from "../components/charts/CostBreakdownChart";
import { NpvProfileChart } from "../components/charts/NpvProfileChart";
import { ScenarioNpvChart } from "../components/charts/ScenarioCharts";
import { HypotheticalNotice } from "../components/common/HypotheticalNotice";
import { NoProjectState } from "../components/common/NoProjectState";
import { Badge, IrrStatusBadge, VerdictBadge } from "../components/ui/Badge";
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
  useDecisionQuery,
  useLatestMonteCarloQuery,
  useProjectQuery,
  useRecalculateProjectMutation,
  useScenariosQuery,
} from "../hooks/useCapitalLensQueries";
import { api } from "../services/endpoints";
import type { ProjectAssumptions } from "../types/domain";
import {
  formatCurrency,
  formatDecimalPercent,
  formatRatio,
  formatYears,
} from "../utils/format";

export function DashboardPage() {
  const {
    activeProjectId,
    activeProject,
    isLoadingProjects,
    projectsError,
    refetchProjects,
    activeScenario,
    activeScenarioName,
    setActiveScenarioName,
  } = useProjectContext();
  const { settings, resolveDisplayCurrency } = useSettings();

  const projectQuery = useProjectQuery(activeProjectId ?? undefined);
  const scenariosQuery = useScenariosQuery(activeProjectId ?? undefined);
  const mcQuery = useLatestMonteCarloQuery(activeProjectId ?? undefined);
  const decisionQuery = useDecisionQuery(activeProjectId ?? undefined);
  const recalcMutation = useRecalculateProjectMutation(activeProjectId ?? "");

  const project = projectQuery.data ?? activeProject;

  // Merge scenario overrides if user selected a non-Base scenario in the global selector
  const isCustomScenarioView = Boolean(
    activeScenario && activeScenario.name.toLowerCase() !== "base",
  );

  const scenarioAssumptions: ProjectAssumptions | null = useMemo(() => {
    if (!project) return null;
    if (!isCustomScenarioView || !activeScenario) return project.assumptions;
    return {
      ...project.assumptions,
      annual_gross_savings:
        activeScenario.annual_gross_savings ?? project.assumptions.annual_gross_savings,
      annual_operating_cost:
        activeScenario.annual_operating_cost ?? project.assumptions.annual_operating_cost,
      initial_outlay:
        activeScenario.initial_outlay ?? project.assumptions.initial_outlay,
      discount_rate: activeScenario.discount_rate ?? project.assumptions.discount_rate,
      residual_value:
        activeScenario.residual_value ?? project.assumptions.residual_value,
      horizon_years: activeScenario.horizon_years ?? project.assumptions.horizon_years,
      savings_realization_pct:
        activeScenario.savings_realization_pct ??
        project.assumptions.savings_realization_pct,
      implementation_delay_months:
        activeScenario.implementation_delay_months ??
        project.assumptions.implementation_delay_months,
      revenue_growth_rate:
        activeScenario.revenue_growth_rate ?? project.assumptions.revenue_growth_rate,
    };
  }, [project, isCustomScenarioView, activeScenario]);

  const scenarioPreviewQuery = useQuery({
    queryKey: ["scenarioPreview", activeProjectId, activeScenarioName, scenarioAssumptions],
    queryFn: () => api.evaluateAssumptions(scenarioAssumptions!),
    enabled: Boolean(isCustomScenarioView && scenarioAssumptions),
  });

  if (isLoadingProjects || (activeProjectId && projectQuery.isLoading)) {
    return <LoadingState label="Loading Executive Dashboard..." cards={6} />;
  }

  if (projectsError) {
    return (
      <ErrorBanner
        error={projectsError}
        title="Unable to connect to CapitalLens backend"
        onRetry={() => refetchProjects()}
      />
    );
  }

  if (!project) {
    return <NoProjectState />;
  }

  if (projectQuery.error) {
    return (
      <ErrorBanner
        error={projectQuery.error}
        title="Failed to load project valuation"
        onRetry={() => void projectQuery.refetch()}
      />
    );
  }

  const valuation =
    isCustomScenarioView && scenarioPreviewQuery.data
      ? scenarioPreviewQuery.data
      : projectQuery.data?.valuation ?? null;

  const currency = resolveDisplayCurrency(project.assumptions.currency);
  const cDigits = settings.currencyFractionDigits;
  const rDigits = settings.rateFractionDigits;

  const totalNetCf = valuation
    ? valuation.cash_flows.reduce((sum, r) => sum + r.net_cash_flow, 0)
    : 0;
  const mcData = mcQuery.data;
  const probNegativeNpv =
    mcData !== undefined ? Math.max(0, 1 - mcData.prob_npv_positive) : null;
  const decision = decisionQuery.data;
  const scenarios = scenariosQuery.data?.scenarios ?? [];

  return (
    <div className="space-y-5">
      <HypotheticalNotice project={project} />

      {/* Header */}
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
              {project.name}
            </h1>
            <Badge variant="navy">
              {project.assumptions.mode === "mode_a_direct"
                ? "Mode A: Direct CF"
                : "Mode B: Detailed FCF"}
            </Badge>
            {isCustomScenarioView && activeScenario && (
              <Badge variant="warning">
                Viewing Scenario: {activeScenario.name}
              </Badge>
            )}
          </div>
          <p className="mt-1 max-w-3xl text-sm text-slate-600 dark:text-slate-400">
            {project.description}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {isCustomScenarioView && (
            <Button
              variant="outline"
              size="sm"
              onClick={() => setActiveScenarioName("Base")}
            >
              Reset to Base Scenario
            </Button>
          )}
          <Button
            variant="outline"
            size="sm"
            loading={recalcMutation.isPending}
            onClick={() => recalcMutation.mutate()}
          >
            <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            Recalculate
          </Button>
          <Link to={`/projects/${project.id}/assumptions`}>
            <Button size="sm">
              Edit Assumptions
              <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
            </Button>
          </Link>
        </div>
      </div>

      {/* KPI Strip */}
      {valuation ? (
        <div className="grid grid-cols-1 gap-3.5 sm:grid-cols-2 md:grid-cols-3 xl:grid-cols-6">
          <KpiTile
            label="Initial Investment (Y0)"
            value={formatCurrency(
              Math.abs(valuation.cash_flows[0]?.net_cash_flow ?? project.assumptions.initial_outlay),
              currency,
              0,
            )}
            subtext={`Horizon: ${project.assumptions.horizon_years} years`}
          />
          <KpiTile
            label="Net Present Value (NPV)"
            value={formatCurrency(valuation.npv, currency, cDigits)}
            tone={valuation.npv > 0 ? "positive" : valuation.npv < 0 ? "negative" : "default"}
            subtext={`Hurdle rate: ${formatDecimalPercent(valuation.discount_rate, rDigits)}`}
          />
          <KpiTile
            label="Internal Rate of Return"
            value={
              valuation.irr !== null
                ? formatDecimalPercent(valuation.irr, rDigits)
                : valuation.irr_status === "multiple_roots"
                  ? "Multiple Roots"
                  : "No Unique IRR"
            }
            tone={
              valuation.irr !== null && valuation.irr >= valuation.discount_rate
                ? "positive"
                : "warning"
            }
            badge={<IrrStatusBadge status={valuation.irr_status} />}
            subtext={
              valuation.irr_roots.length > 1
                ? `${valuation.irr_roots.length} roots found`
                : `MIRR: ${formatDecimalPercent(valuation.mirr, rDigits)}`
            }
          />
          <KpiTile
            label="Profitability Index (PI)"
            value={formatRatio(valuation.profitability_index, 4)}
            tone={
              (valuation.profitability_index ?? 0) >= 1 ? "teal" : "negative"
            }
            subtext={`Simple Payback: ${formatYears(valuation.simple_payback_years)}`}
          />
          <KpiTile
            label="Total Net Cash Flow"
            value={formatCurrency(totalNetCf, currency, 0)}
            tone={totalNetCf >= 0 ? "positive" : "negative"}
            subtext={`Disc. Payback: ${formatYears(valuation.discounted_payback_years)}`}
          />
          <KpiTile
            label="Decision & Downside Risk"
            value={
              probNegativeNpv !== null
                ? `P(NPV<0): ${formatDecimalPercent(probNegativeNpv, 1)}`
                : decision?.status_label ?? "Pending Review"
            }
            tone={
              probNegativeNpv !== null
                ? probNegativeNpv <= 0.25
                  ? "positive"
                  : "warning"
                : "default"
            }
            badge={
              decision ? (
                <VerdictBadge verdict={decision.verdict} label={decision.verdict} />
              ) : undefined
            }
            subtext={
              decision
                ? `Score: ${decision.confidence_score.toFixed(0)}/100`
                : "Run Monte Carlo for P(NPV<0)"
            }
          />
        </div>
      ) : (
        <ErrorBanner
          error="No valuation snapshot available for this project yet."
          title="Valuation missing"
          onRetry={() => recalcMutation.mutate()}
        />
      )}

      {/* Charts Grid */}
      {valuation && (
        <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
          <ChartCard
            title="Annual Net Cash Flow Profile"
            description={`Year 0 to Year ${project.assumptions.horizon_years} undiscounted net cash flows`}
          >
            <AnnualCashFlowBarChart rows={valuation.cash_flows} currency={currency} />
          </ChartCard>

          <ChartCard
            title="Nominal vs. Discounted Present Value"
            description="Annual cash flows discounted at the active hurdle rate"
          >
            <DiscountedCashFlowBarChart rows={valuation.cash_flows} currency={currency} />
          </ChartCard>

          <ChartCard
            title="Cumulative Cash Flow & Payback Trajectory"
            description="Crossing the zero-axis marks Simple and Discounted Payback recovery"
          >
            <CumulativeCashFlowLineChart rows={valuation.cash_flows} currency={currency} />
          </ChartCard>

          <ChartCard
            title="NPV Sensitivity to Discount Rate (NPV Profile)"
            description="Vertical marker indicates hurdle rate; green dots mark real IRR roots"
          >
            <NpvProfileChart
              profile={valuation.npv_profile}
              hurdleRate={valuation.discount_rate}
              irrRoots={valuation.irr_roots}
              currency={currency}
            />
          </ChartCard>

          <ChartCard
            title="Year 0 Capital Outlay Breakdown"
            description="Component view of initial CapEx allocation"
          >
            <CostBreakdownChart assumptions={project.assumptions} currency={currency} />
          </ChartCard>

          <ChartCard
            title="Scenario NPV Comparison"
            description={
              scenariosQuery.data
                ? `Expected E[NPV]: ${formatCurrency(scenariosQuery.data.expected_npv, currency, cDigits)}`
                : "Scenario sensitivity snapshot"
            }
            actions={
              <Link
                to={`/projects/${project.id}/scenarios`}
                className="text-xs font-medium text-[#0F766E] hover:underline dark:text-teal-400"
              >
                Manage Scenarios
              </Link>
            }
          >
            <ScenarioNpvChart scenarios={scenarios} currency={currency} />
          </ChartCard>
        </div>
      )}

      {/* Decision Summary & Risk Highlights */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader>
            <div className="flex items-center gap-2">
              <ShieldCheck className="h-4 w-4 text-[#0F766E] dark:text-teal-400" aria-hidden="true" />
              <div>
                <CardTitle>Executive Recommendation Summary</CardTitle>
                <CardDescription>
                  Explainable deterministic investment appraisal
                </CardDescription>
              </div>
            </div>
            {decision && (
              <VerdictBadge verdict={decision.verdict} label={decision.status_label} />
            )}
          </CardHeader>
          <CardContent className="space-y-3">
            {decision ? (
              <>
                <p className="text-sm font-semibold text-slate-900 dark:text-slate-100">
                  {decision.headline}
                </p>
                <p className="text-xs leading-relaxed text-slate-600 dark:text-slate-300">
                  {decision.executive_rationale}
                </p>
                {decision.key_risks.length > 0 && (
                  <div className="rounded-lg border border-amber-200/80 bg-amber-50/70 p-3 dark:border-amber-900/60 dark:bg-amber-950/30">
                    <p className="text-xs font-semibold text-amber-900 dark:text-amber-300">
                      Key Risks Flagged
                    </p>
                    <ul className="mt-1 list-disc space-y-0.5 pl-4 text-xs text-amber-800 dark:text-amber-200">
                      {decision.key_risks.slice(0, 3).map((risk, idx) => (
                        <li key={idx}>{risk}</li>
                      ))}
                    </ul>
                  </div>
                )}
                <div className="pt-1">
                  <Link
                    to={`/projects/${project.id}/report`}
                    className="inline-flex items-center gap-1.5 text-xs font-semibold text-[#0F766E] hover:underline dark:text-teal-400"
                  >
                    Open Full Decision Report &amp; Export PDF / Excel
                    <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                  </Link>
                </div>
              </>
            ) : (
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Evaluate the decision scorecard to inspect criteria weights and executive recommendations.
              </p>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <div className="flex items-center gap-2">
              <AlertCircle className="h-4 w-4 text-amber-600 dark:text-amber-400" aria-hidden="true" />
              <div>
                <CardTitle>Risk &amp; Probabilistic Signals</CardTitle>
                <CardDescription>Monte Carlo &amp; IRR diagnostic status</CardDescription>
              </div>
            </div>
          </CardHeader>
          <CardContent className="space-y-3 text-xs">
            {mcData ? (
              <dl className="space-y-2">
                <div className="flex justify-between">
                  <dt className="text-slate-500 dark:text-slate-400">Iterations / Seed</dt>
                  <dd className="font-medium tabular-nums">
                    {mcData.iterations.toLocaleString("en-IN")} (seed {mcData.seed})
                  </dd>
                </div>
                <div className="flex justify-between">
                  <dt className="text-slate-500 dark:text-slate-400">Mean Simulated NPV</dt>
                  <dd className="font-medium tabular-nums">
                    {formatCurrency(mcData.mean_npv, currency, cDigits)}
                  </dd>
                </div>
                <div className="flex justify-between">
                  <dt className="text-slate-500 dark:text-slate-400">P(NPV &gt; 0)</dt>
                  <dd className="font-semibold text-emerald-700 tabular-nums dark:text-emerald-400">
                    {formatDecimalPercent(mcData.prob_npv_positive, 1)}
                  </dd>
                </div>
                <div className="flex justify-between">
                  <dt className="text-slate-500 dark:text-slate-400">Value at Risk (5%)</dt>
                  <dd className="font-medium text-rose-700 tabular-nums dark:text-rose-400">
                    {formatCurrency(mcData.var_5_pct, currency, cDigits)}
                  </dd>
                </div>
              </dl>
            ) : (
              <p className="text-slate-500 dark:text-slate-400">
                No Monte Carlo simulation cached yet for this project. Run 1,000–10,000 trials in the Monte Carlo Risk Laboratory to compute P(NPV &lt; 0) and VaR.
              </p>
            )}
            <div className="flex flex-wrap gap-2 pt-2">
              <Link to={`/projects/${project.id}/monte-carlo`}>
                <Button variant="outline" size="sm">
                  Monte Carlo Lab
                </Button>
              </Link>
              <Link to={`/projects/${project.id}/sensitivity`}>
                <Button variant="outline" size="sm">
                  Tornado &amp; Break-Even
                </Button>
              </Link>
            </div>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
