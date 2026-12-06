import type {
  BreakEvenItem,
  BreakEvenResponse,
  CompareProjectsResponse,
  DecisionPreferences,
  DecisionRecommendation,
  HealthResponse,
  ImportCashflowsResponse,
  IrrLabCaseResult,
  IrrLabCustomRequest,
  IrrLabOptionResult,
  MonteCarloRequest,
  MonteCarloResponse,
  ProjectAssumptions,
  ProjectCreate,
  ProjectDetailResponse,
  ProjectResponse,
  ProjectUpdate,
  ResearchSummaryResponse,
  ScenarioAnalysisResponse,
  ScenarioItemInput,
  TornadoItem,
  TornadoRequest,
  TornadoResponse,
  TwoWaySensitivityRequest,
  TwoWaySensitivityResponse,
  ValuationResult,
  WaccInput,
  WaccResult,
  WaccSaveRequest,
} from "../types/domain";
import { apiDownload, apiRequest, apiUpload } from "./apiClient";

export const api = {
  health: () => apiRequest<HealthResponse>("/health"),

  // Projects
  listProjects: () => apiRequest<ProjectResponse[]>("/projects"),
  getProject: (projectId: string) =>
    apiRequest<ProjectDetailResponse>(`/projects/${projectId}`),
  createProject: (payload: ProjectCreate) =>
    apiRequest<ProjectDetailResponse>("/projects", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateProject: (projectId: string, payload: ProjectUpdate) =>
    apiRequest<ProjectDetailResponse>(`/projects/${projectId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  deleteProject: (projectId: string) =>
    apiRequest<void>(`/projects/${projectId}`, { method: "DELETE" }),
  cloneProject: (projectId: string) =>
    apiRequest<ProjectDetailResponse>(`/projects/${projectId}/clone`, {
      method: "POST",
    }),
  seedBenchmark: () =>
    apiRequest<ProjectResponse[]>("/projects/seed-benchmark", {
      method: "POST",
    }),

  // Cash flow import & templates
  importCashFlows: (projectId: string, file: File) =>
    apiUpload<ImportCashflowsResponse>(`/projects/${projectId}/import-cashflows`, file),
  downloadCsvTemplate: () =>
    apiDownload("/projects/templates/cashflows.csv", "capitallens_cashflows_template.csv"),
  downloadXlsxTemplate: () =>
    apiDownload("/projects/templates/cashflows.xlsx", "capitallens_cashflows_template.xlsx"),

  // Valuation
  evaluateAssumptions: (assumptions: ProjectAssumptions) =>
    apiRequest<ValuationResult>("/valuation/evaluate", {
      method: "POST",
      body: JSON.stringify(assumptions),
    }),
  recalculateProject: (projectId: string) =>
    apiRequest<ValuationResult>(`/projects/${projectId}/evaluate`, {
      method: "POST",
    }),

  // WACC & CAPM
  calculateWacc: (input: WaccInput) =>
    apiRequest<WaccResult>("/wacc/calculate", {
      method: "POST",
      body: JSON.stringify(input),
    }),
  getProjectWacc: (projectId: string) =>
    apiRequest<WaccResult>(`/projects/${projectId}/wacc`),
  saveProjectWacc: (projectId: string, payload: WaccSaveRequest) =>
    apiRequest<WaccResult>(`/projects/${projectId}/wacc`, {
      method: "PUT",
      body: JSON.stringify(payload),
    }),

  // Scenarios
  getScenarios: (projectId: string) =>
    apiRequest<ScenarioAnalysisResponse>(`/projects/${projectId}/scenarios`),
  saveScenarios: (projectId: string, scenarios: ScenarioItemInput[]) =>
    apiRequest<ScenarioAnalysisResponse>(`/projects/${projectId}/scenarios`, {
      method: "PUT",
      body: JSON.stringify({ scenarios }),
    }),

  // Sensitivity & Break-Even (normalized defensively across array or wrapped responses)
  runTornado: async (
    projectId: string,
    payload: TornadoRequest = { variation_pct: 0.2 },
  ): Promise<TornadoResponse> => {
    const res = await apiRequest<TornadoResponse | TornadoItem[]>(
      `/projects/${projectId}/sensitivity/tornado`,
      {
        method: "POST",
        body: JSON.stringify(payload),
      },
    );
    if (Array.isArray(res)) {
      return { items: res };
    }
    return res;
  },
  runTwoWaySensitivity: (
    projectId: string,
    payload: TwoWaySensitivityRequest,
  ) =>
    apiRequest<TwoWaySensitivityResponse>(
      `/projects/${projectId}/sensitivity/two-way`,
      {
        method: "POST",
        body: JSON.stringify(payload),
      },
    ),
  runBreakEven: async (projectId: string): Promise<BreakEvenResponse> => {
    const res = await apiRequest<BreakEvenResponse | BreakEvenItem[]>(
      `/projects/${projectId}/breakeven`,
      { method: "POST" },
    );
    if (Array.isArray(res)) {
      return { items: res };
    }
    return res;
  },

  // Monte Carlo
  runMonteCarlo: (projectId: string, payload: MonteCarloRequest) =>
    apiRequest<MonteCarloResponse>(`/projects/${projectId}/monte-carlo`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  getLatestMonteCarlo: (projectId: string) =>
    apiRequest<MonteCarloResponse>(`/projects/${projectId}/monte-carlo/latest`),

  // IRR Limitations Lab
  getIrrLabCases: () => apiRequest<IrrLabCaseResult[]>("/irr-lab/cases"),
  evaluateIrrLabCustom: (payload: IrrLabCustomRequest) =>
    apiRequest<IrrLabOptionResult | IrrLabCaseResult>("/irr-lab/evaluate", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  // Multi-project compare
  compareProjects: (projectIds: string[]) =>
    apiRequest<CompareProjectsResponse>("/projects/compare", {
      method: "POST",
      body: JSON.stringify({ project_ids: projectIds }),
    }),

  // Explainable Decision Engine
  getDecision: (projectId: string) =>
    apiRequest<DecisionRecommendation>(`/projects/${projectId}/decision`),
  evaluateDecision: (projectId: string, preferences: DecisionPreferences) =>
    apiRequest<DecisionRecommendation>(`/projects/${projectId}/decision`, {
      method: "POST",
      body: JSON.stringify(preferences),
    }),

  // Research Center
  getResearchSummary: () =>
    apiRequest<ResearchSummaryResponse>("/research/summary"),

  // Exports
  exportJson: (projectId: string, slug = "project") =>
    apiDownload(`/projects/${projectId}/export/json`, `${slug}_dossier.json`),
  exportCsv: (projectId: string, slug = "project") =>
    apiDownload(`/projects/${projectId}/export/csv`, `${slug}_cash_flows.csv`),
  exportExcel: (projectId: string, slug = "project") =>
    apiDownload(`/projects/${projectId}/export/excel`, `${slug}_financial_model.xlsx`),
  exportPdf: (projectId: string, slug = "project") =>
    apiDownload(`/projects/${projectId}/export/pdf`, `${slug}_decision_brief.pdf`),
};
