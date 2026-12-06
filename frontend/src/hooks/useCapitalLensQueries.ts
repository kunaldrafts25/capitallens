import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../services/endpoints";
import type {
  DecisionPreferences,
  IrrLabCustomRequest,
  MonteCarloRequest,
  ProjectAssumptions,
  ProjectCreate,
  ProjectUpdate,
  ScenarioItemInput,
  TornadoRequest,
  TwoWaySensitivityRequest,
  WaccInput,
  WaccSaveRequest,
} from "../types/domain";

export const queryKeys = {
  health: ["health"] as const,
  projects: ["projects"] as const,
  project: (id: string) => ["project", id] as const,
  wacc: (id: string) => ["wacc", id] as const,
  scenarios: (id: string) => ["scenarios", id] as const,
  tornado: (id: string, variationPct: number) =>
    ["tornado", id, variationPct] as const,
  breakeven: (id: string) => ["breakeven", id] as const,
  monteCarloLatest: (id: string) => ["monteCarloLatest", id] as const,
  irrLabCases: ["irrLabCases"] as const,
  decision: (id: string) => ["decision", id] as const,
  researchSummary: ["researchSummary"] as const,
};

export function useHealthQuery() {
  return useQuery({
    queryKey: queryKeys.health,
    queryFn: api.health,
    retry: 1,
    staleTime: 30_000,
  });
}

export function useProjectsQuery() {
  return useQuery({
    queryKey: queryKeys.projects,
    queryFn: api.listProjects,
    staleTime: 10_000,
  });
}

export function useProjectQuery(projectId?: string) {
  return useQuery({
    queryKey: projectId ? queryKeys.project(projectId) : ["project", "none"],
    queryFn: () => api.getProject(projectId!),
    enabled: Boolean(projectId),
  });
}

export function usePreviewValuationMutation() {
  return useMutation({
    mutationFn: (assumptions: ProjectAssumptions) =>
      api.evaluateAssumptions(assumptions),
  });
}

export function useInvalidateProject() {
  const qc = useQueryClient();
  return (projectId?: string) => {
    void qc.invalidateQueries({ queryKey: queryKeys.projects });
    if (projectId) {
      void qc.invalidateQueries({ queryKey: queryKeys.project(projectId) });
      void qc.invalidateQueries({ queryKey: queryKeys.wacc(projectId) });
      void qc.invalidateQueries({ queryKey: queryKeys.scenarios(projectId) });
      void qc.invalidateQueries({ queryKey: ["tornado", projectId] });
      void qc.invalidateQueries({ queryKey: queryKeys.breakeven(projectId) });
      void qc.invalidateQueries({ queryKey: queryKeys.monteCarloLatest(projectId) });
      void qc.invalidateQueries({ queryKey: queryKeys.decision(projectId) });
    }
  };
}

export function useCreateProjectMutation() {
  const invalidate = useInvalidateProject();
  return useMutation({
    mutationFn: (payload: ProjectCreate) => api.createProject(payload),
    onSuccess: (created) => invalidate(created.id),
  });
}

export function useUpdateProjectMutation(projectId: string) {
  const invalidate = useInvalidateProject();
  return useMutation({
    mutationFn: (payload: ProjectUpdate) => api.updateProject(projectId, payload),
    onSuccess: () => invalidate(projectId),
  });
}

export function useDeleteProjectMutation() {
  const invalidate = useInvalidateProject();
  return useMutation({
    mutationFn: (projectId: string) => api.deleteProject(projectId),
    onSuccess: () => invalidate(),
  });
}

export function useCloneProjectMutation() {
  const invalidate = useInvalidateProject();
  return useMutation({
    mutationFn: (projectId: string) => api.cloneProject(projectId),
    onSuccess: (cloned) => invalidate(cloned.id),
  });
}

export function useSeedBenchmarkMutation() {
  const invalidate = useInvalidateProject();
  return useMutation({
    mutationFn: () => api.seedBenchmark(),
    onSuccess: () => invalidate(),
  });
}

export function useImportCashFlowsMutation(projectId: string) {
  const invalidate = useInvalidateProject();
  return useMutation({
    mutationFn: (file: File) => api.importCashFlows(projectId, file),
    onSuccess: () => invalidate(projectId),
  });
}

export function useRecalculateProjectMutation(projectId: string) {
  const invalidate = useInvalidateProject();
  return useMutation({
    mutationFn: () => api.recalculateProject(projectId),
    onSuccess: () => invalidate(projectId),
  });
}

export function useProjectWaccQuery(projectId?: string) {
  return useQuery({
    queryKey: projectId ? queryKeys.wacc(projectId) : ["wacc", "none"],
    queryFn: () => api.getProjectWacc(projectId!),
    enabled: Boolean(projectId),
  });
}

export function useCalculateWaccMutation() {
  return useMutation({
    mutationFn: (input: WaccInput) => api.calculateWacc(input),
  });
}

export function useSaveWaccMutation(projectId: string) {
  const invalidate = useInvalidateProject();
  return useMutation({
    mutationFn: (payload: WaccSaveRequest) => api.saveProjectWacc(projectId, payload),
    onSuccess: () => invalidate(projectId),
  });
}

export function useScenariosQuery(projectId?: string) {
  return useQuery({
    queryKey: projectId ? queryKeys.scenarios(projectId) : ["scenarios", "none"],
    queryFn: () => api.getScenarios(projectId!),
    enabled: Boolean(projectId),
  });
}

export function useSaveScenariosMutation(projectId: string) {
  const invalidate = useInvalidateProject();
  return useMutation({
    mutationFn: (scenarios: ScenarioItemInput[]) =>
      api.saveScenarios(projectId, scenarios),
    onSuccess: () => invalidate(projectId),
  });
}

export function useTornadoQuery(projectId?: string, variationPct = 0.2) {
  return useQuery({
    queryKey: projectId
      ? queryKeys.tornado(projectId, variationPct)
      : ["tornado", "none"],
    queryFn: () => api.runTornado(projectId!, { variation_pct: variationPct }),
    enabled: Boolean(projectId),
  });
}

export function useTornadoMutation(projectId: string) {
  return useMutation({
    mutationFn: (payload: TornadoRequest) => api.runTornado(projectId, payload),
  });
}

export function useTwoWaySensitivityMutation(projectId: string) {
  return useMutation({
    mutationFn: (payload: TwoWaySensitivityRequest) =>
      api.runTwoWaySensitivity(projectId, payload),
  });
}

export function useBreakEvenQuery(projectId?: string) {
  return useQuery({
    queryKey: projectId ? queryKeys.breakeven(projectId) : ["breakeven", "none"],
    queryFn: () => api.runBreakEven(projectId!),
    enabled: Boolean(projectId),
  });
}

export function useLatestMonteCarloQuery(projectId?: string) {
  return useQuery({
    queryKey: projectId
      ? queryKeys.monteCarloLatest(projectId)
      : ["monteCarloLatest", "none"],
    queryFn: () => api.getLatestMonteCarlo(projectId!),
    enabled: Boolean(projectId),
    retry: false,
  });
}

export function useRunMonteCarloMutation(projectId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: MonteCarloRequest) => api.runMonteCarlo(projectId, payload),
    onSuccess: (res) => {
      qc.setQueryData(queryKeys.monteCarloLatest(projectId), res);
      void qc.invalidateQueries({ queryKey: queryKeys.decision(projectId) });
    },
  });
}

export function useIrrLabCasesQuery() {
  return useQuery({
    queryKey: queryKeys.irrLabCases,
    queryFn: api.getIrrLabCases,
    staleTime: 60_000,
  });
}

export function useIrrLabCustomMutation() {
  return useMutation({
    mutationFn: (payload: IrrLabCustomRequest) => api.evaluateIrrLabCustom(payload),
  });
}

export function useCompareProjectsMutation() {
  return useMutation({
    mutationFn: (projectIds: string[]) => api.compareProjects(projectIds),
  });
}

export function useDecisionQuery(projectId?: string) {
  return useQuery({
    queryKey: projectId ? queryKeys.decision(projectId) : ["decision", "none"],
    queryFn: () => api.getDecision(projectId!),
    enabled: Boolean(projectId),
  });
}

export function useEvaluateDecisionMutation(projectId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (preferences: DecisionPreferences) =>
      api.evaluateDecision(projectId, preferences),
    onSuccess: (res) => {
      qc.setQueryData(queryKeys.decision(projectId), res);
    },
  });
}

export function useResearchSummaryQuery() {
  return useQuery({
    queryKey: queryKeys.researchSummary,
    queryFn: api.getResearchSummary,
    staleTime: 60_000,
  });
}
