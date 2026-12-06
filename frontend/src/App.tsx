import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { useState } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AppShell } from "./components/layout/AppShell";
import { ProjectProvider } from "./context/ProjectContext";
import { SettingsProvider } from "./context/SettingsContext";
import { ThemeProvider } from "./context/ThemeContext";
import { AssumptionsPage } from "./pages/AssumptionsPage";
import { CashFlowsPage } from "./pages/CashFlowsPage";
import { ComparePage } from "./pages/ComparePage";
import { DashboardPage } from "./pages/DashboardPage";
import { DecisionReportPage } from "./pages/DecisionReportPage";
import { IrrLabPage } from "./pages/IrrLabPage";
import { MonteCarloPage } from "./pages/MonteCarloPage";
import { ProjectsPage } from "./pages/ProjectsPage";
import { ResearchPage } from "./pages/ResearchPage";
import { ScenariosPage } from "./pages/ScenariosPage";
import { SensitivityPage } from "./pages/SensitivityPage";
import { SettingsPage } from "./pages/SettingsPage";
import { ValuationPage } from "./pages/ValuationPage";
import { WaccPage } from "./pages/WaccPage";

function AppRoutes() {
  return (
    <AppShell>
      <Routes>
        <Route path="/" element={<DashboardPage />} />
        <Route path="/projects" element={<ProjectsPage />} />
        <Route path="/projects/:id/assumptions" element={<AssumptionsPage />} />
        <Route path="/projects/:id/cash-flows" element={<CashFlowsPage />} />
        <Route path="/projects/:id/valuation" element={<ValuationPage />} />
        <Route path="/projects/:id/wacc" element={<WaccPage />} />
        <Route path="/projects/:id/scenarios" element={<ScenariosPage />} />
        <Route path="/projects/:id/sensitivity" element={<SensitivityPage />} />
        <Route path="/projects/:id/monte-carlo" element={<MonteCarloPage />} />
        <Route path="/irr-lab" element={<IrrLabPage />} />
        <Route path="/compare" element={<ComparePage />} />
        <Route path="/projects/:id/report" element={<DecisionReportPage />} />
        <Route path="/research" element={<ResearchPage />} />
        <Route path="/settings" element={<SettingsPage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </AppShell>
  );
}

export function App({
  queryClient: externalClient,
}: {
  queryClient?: QueryClient;
} = {}) {
  const [defaultClient] = useState(
    () =>
      externalClient ??
      new QueryClient({
        defaultOptions: {
          queries: {
            refetchOnWindowFocus: false,
            retry: 1,
          },
        },
      }),
  );

  return (
    <QueryClientProvider client={defaultClient}>
      <ThemeProvider>
        <SettingsProvider>
          <BrowserRouter>
            <ProjectProvider>
              <AppRoutes />
            </ProjectProvider>
          </BrowserRouter>
        </SettingsProvider>
      </ThemeProvider>
    </QueryClientProvider>
  );
}

export default App;
