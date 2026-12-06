import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { useProjectsQuery, useScenariosQuery } from "../hooks/useCapitalLensQueries";
import type { ProjectResponse, ScenarioItemResult } from "../types/domain";

const STORAGE_PROJECT_KEY = "capitallens_active_project_id";
const STORAGE_SCENARIO_KEY = "capitallens_active_scenario_name";

interface ProjectContextValue {
  projects: ProjectResponse[];
  isLoadingProjects: boolean;
  projectsError: unknown;
  refetchProjects: () => void;
  activeProjectId: string | null;
  activeProject: ProjectResponse | null;
  setActiveProjectId: (id: string, syncRoute?: boolean) => void;
  scenarios: ScenarioItemResult[];
  activeScenarioName: string;
  activeScenario: ScenarioItemResult | null;
  setActiveScenarioName: (name: string) => void;
}

const ProjectContext = createContext<ProjectContextValue | undefined>(undefined);

export function ProjectProvider({ children }: { children: ReactNode }) {
  const location = useLocation();
  const navigate = useNavigate();

  const {
    data: projects = [],
    isLoading: isLoadingProjects,
    error: projectsError,
    refetch: refetchProjects,
  } = useProjectsQuery();

  const [selectedId, setSelectedId] = useState<string | null>(() => {
    if (typeof window === "undefined") return null;
    return window.localStorage.getItem(STORAGE_PROJECT_KEY);
  });

  const [activeScenarioName, setActiveScenarioNameState] = useState<string>(() => {
    if (typeof window === "undefined") return "Base";
    return window.localStorage.getItem(STORAGE_SCENARIO_KEY) || "Base";
  });

  // Extract :id from /projects/:id/... routes if present
  const routeProjectId = useMemo(() => {
    const match = location.pathname.match(/^\/projects\/([^/]+)\//);
    return match?.[1] ?? null;
  }, [location.pathname]);

  const activeProjectId = useMemo(() => {
    if (routeProjectId && projects.some((p) => p.id === routeProjectId)) {
      return routeProjectId;
    }
    if (selectedId && projects.some((p) => p.id === selectedId)) {
      return selectedId;
    }
    const benchmark = projects.find((p) => p.is_benchmark);
    return benchmark?.id ?? projects[0]?.id ?? null;
  }, [routeProjectId, selectedId, projects]);

  useEffect(() => {
    if (activeProjectId) {
      setSelectedId(activeProjectId);
      try {
        window.localStorage.setItem(STORAGE_PROJECT_KEY, activeProjectId);
      } catch {
        // ignore
      }
    }
  }, [activeProjectId]);

  const activeProject = useMemo(
    () => projects.find((p) => p.id === activeProjectId) ?? null,
    [projects, activeProjectId],
  );

  const { data: scenarioResponse } = useScenariosQuery(activeProjectId ?? undefined);
  const scenarios = useMemo(
    () => scenarioResponse?.scenarios ?? [],
    [scenarioResponse],
  );

  const activeScenario = useMemo(() => {
    if (scenarios.length === 0) return null;
    return (
      scenarios.find((s) => s.name === activeScenarioName) ??
      scenarios.find((s) => s.name.toLowerCase() === "base") ??
      null
    );
  }, [scenarios, activeScenarioName]);

  const setActiveProjectId = useCallback(
    (id: string, syncRoute = true) => {
      setSelectedId(id);
      setActiveScenarioNameState("Base");
      try {
        window.localStorage.setItem(STORAGE_PROJECT_KEY, id);
        window.localStorage.setItem(STORAGE_SCENARIO_KEY, "Base");
      } catch {
        // ignore
      }
      if (syncRoute) {
        const match = location.pathname.match(/^\/projects\/[^/]+(\/.*)$/);
        if (match?.[1]) {
          navigate(`/projects/${id}${match[1]}`);
        }
      }
    },
    [location.pathname, navigate],
  );

  const setActiveScenarioName = useCallback((name: string) => {
    setActiveScenarioNameState(name);
    try {
      window.localStorage.setItem(STORAGE_SCENARIO_KEY, name);
    } catch {
      // ignore
    }
  }, []);

  const value = useMemo(
    () => ({
      projects,
      isLoadingProjects,
      projectsError,
      refetchProjects,
      activeProjectId,
      activeProject,
      setActiveProjectId,
      scenarios,
      activeScenarioName,
      activeScenario,
      setActiveScenarioName,
    }),
    [
      projects,
      isLoadingProjects,
      projectsError,
      refetchProjects,
      activeProjectId,
      activeProject,
      setActiveProjectId,
      scenarios,
      activeScenarioName,
      activeScenario,
      setActiveScenarioName,
    ],
  );

  return <ProjectContext.Provider value={value}>{children}</ProjectContext.Provider>;
}

export function useProjectContext(): ProjectContextValue {
  const ctx = useContext(ProjectContext);
  if (!ctx) {
    throw new Error("useProjectContext must be used within ProjectProvider");
  }
  return ctx;
}
