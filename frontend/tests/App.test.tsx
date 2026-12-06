import { QueryClient } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import App from "../src/App";
import {
  ALT_ID,
  altProject,
  BENCHMARK_ID,
  benchmarkProject,
  mockBreakEven,
  mockDecision,
  mockIrrCases,
  mockMonteCarlo,
  mockResearchSummary,
  mockScenarios,
  mockTornado,
  mockTwoWay,
  mockWacc,
  pessimisticValuation,
} from "./fixtures";

function createJsonResponse(data: unknown, status = 200) {
  return new Response(JSON.stringify(data), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

function setupMockFetch(options?: {
  emptyProjects?: boolean;
  failProjects?: boolean;
}) {
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = typeof input === "string" ? input : input.toString();
    const method = (init?.method ?? "GET").toUpperCase();

    if (url.endsWith("/api/v1/projects") && method === "GET") {
      if (options?.failProjects) {
        return createJsonResponse(
          {
            error: {
              code: "DATABASE_UNAVAILABLE",
              message: "Simulated backend failure",
              details: [],
            },
          },
          500,
        );
      }
      return createJsonResponse(
        options?.emptyProjects ? [] : [benchmarkProject, altProject],
      );
    }

    if (url.includes(`/api/v1/projects/${BENCHMARK_ID}`) && method === "GET") {
      if (url.endsWith("/scenarios")) return createJsonResponse(mockScenarios);
      if (url.endsWith("/monte-carlo/latest")) return createJsonResponse(mockMonteCarlo);
      if (url.endsWith("/decision")) return createJsonResponse(mockDecision);
      if (url.endsWith("/wacc")) return createJsonResponse(mockWacc);
      return createJsonResponse(benchmarkProject);
    }

    if (url.includes(`/api/v1/projects/${ALT_ID}`) && method === "GET") {
      if (url.endsWith("/scenarios")) return createJsonResponse(mockScenarios);
      if (url.endsWith("/monte-carlo/latest")) return createJsonResponse(mockMonteCarlo);
      if (url.endsWith("/decision")) return createJsonResponse(mockDecision);
      if (url.endsWith("/wacc")) return createJsonResponse(mockWacc);
      return createJsonResponse(altProject);
    }

    if (url.endsWith("/api/v1/valuation/evaluate") && method === "POST") {
      const body = init?.body ? JSON.parse(String(init.body)) : {};
      if (body.annual_gross_savings === 650000) {
        return createJsonResponse(pessimisticValuation);
      }
      return createJsonResponse(benchmarkProject.valuation);
    }

    if (url.endsWith("/api/v1/projects/seed-benchmark") && method === "POST") {
      return createJsonResponse([benchmarkProject, altProject]);
    }
    if (url.endsWith("/monte-carlo") && method === "POST") {
      return createJsonResponse(mockMonteCarlo);
    }
    if (url.endsWith("/api/v1/wacc/calculate") && method === "POST") {
      return createJsonResponse(mockWacc);
    }
    if (url.endsWith("/sensitivity/tornado") && method === "POST") {
      return createJsonResponse(mockTornado);
    }
    if (url.endsWith("/sensitivity/two-way") && method === "POST") {
      return createJsonResponse(mockTwoWay);
    }
    if (url.endsWith("/breakeven") && method === "POST") {
      return createJsonResponse(mockBreakEven);
    }
    if (url.endsWith("/api/v1/irr-lab/cases") && method === "GET") {
      return createJsonResponse(mockIrrCases);
    }
    if (url.endsWith("/api/v1/irr-lab/evaluate") && method === "POST") {
      return createJsonResponse({
        label: "Custom Stream A",
        cash_flows: [-100, 230, -132],
        valuation: mockIrrCases[0]!.options[0]!.valuation,
      });
    }
    if (url.endsWith("/api/v1/research/summary") && method === "GET") {
      return createJsonResponse(mockResearchSummary);
    }
    if (url.endsWith("/api/v1/projects/compare") && method === "POST") {
      return createJsonResponse({
        projects: [
          { project: benchmarkProject, valuation: benchmarkProject.valuation },
          { project: altProject, valuation: benchmarkProject.valuation },
        ],
        best_npv_project_id: BENCHMARK_ID,
        best_irr_project_id: BENCHMARK_ID,
        ranking_conflict_detected: false,
        incremental_comparisons: [],
        notes: [],
      });
    }

    return createJsonResponse({ status: "ok" });
  });

  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

function renderApp(initialPath = "/") {
  window.history.pushState({}, "", initialPath);
  const queryClient = new QueryClient({
    defaultOptions: {
      queries: { retry: false },
      mutations: { retry: false },
    },
  });
  return render(<App queryClient={queryClient} />);
}

describe("CapitalLens Application Integration & Accessibility", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("renders Executive Dashboard with benchmark INR metrics and hypothetical label", async () => {
    setupMockFetch();
    renderApp("/");

    expect(screen.getByRole("status")).toBeInTheDocument();

    await waitFor(() => {
      expect(
        screen.getByRole("heading", {
          name: /Pricing Operations Automation \(Simplified Benchmark\)/i,
        }),
      ).toBeInTheDocument();
    });

    expect(screen.getAllByText(/Hypothetical Case Study/i).length).toBeGreaterThan(0);
    expect(screen.getByText("₹25,00,000")).toBeInTheDocument();
    expect(screen.getByText("₹2,03,582.15")).toBeInTheDocument();
    expect(screen.getByText("15.24%")).toBeInTheDocument();
    expect(screen.getByText("1.0814")).toBeInTheDocument();
  });

  it("displays an accessible error banner when backend projects request fails", async () => {
    setupMockFetch({ failProjects: true });
    renderApp("/");

    await waitFor(() => {
      expect(screen.getByRole("alert")).toBeInTheDocument();
    });
    expect(screen.getByText(/Simulated backend failure/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Retry/i })).toBeInTheDocument();
  });

  it("displays actionable empty state when no projects exist", async () => {
    setupMockFetch({ emptyProjects: true });
    renderApp("/");

    await waitFor(() => {
      expect(
        screen.getByText(/No investment project selected/i),
      ).toBeInTheDocument();
    });
    expect(
      screen.getByRole("button", { name: /Restore Benchmark Projects/i }),
    ).toBeInTheDocument();
  });

  it("switches scenario in top utility bar and updates Executive Dashboard NPV", async () => {
    setupMockFetch();
    const user = userEvent.setup();
    renderApp("/");

    const scenarioSelect = await screen.findByLabelText("Active scenario");
    await waitFor(() => {
      expect(screen.getByText("₹2,03,582.15")).toBeInTheDocument();
    });

    await user.selectOptions(scenarioSelect, "Pessimistic");

    await waitFor(() => {
      expect(screen.getByText("-₹6,97,611.90")).toBeInTheDocument();
    });
    expect(screen.getByText(/Viewing Scenario: Pessimistic/i)).toBeInTheDocument();
  });

  it("navigates across routes: IRR Lab, Decision Report, Research, and Settings theme toggle", async () => {
    setupMockFetch();
    const user = userEvent.setup();
    renderApp("/");

    await waitFor(() => {
      expect(screen.getByLabelText("Active project")).toBeInTheDocument();
    });

    // Navigate to IRR Limitations Lab
    await user.click(screen.getByRole("link", { name: /IRR Limitations Lab/i }));
    await waitFor(() => {
      expect(
        screen.getByRole("heading", { name: /IRR Limitations Laboratory/i }),
      ).toBeInTheDocument();
    });
    expect(screen.getByRole("tab", { name: /Multiple Real IRRs/i })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: /No Real IRR/i })).toBeInTheDocument();

    // Navigate to Decision Report
    await user.click(screen.getByRole("link", { name: /Decision Report/i }));
    await waitFor(() => {
      expect(
        screen.getByRole("heading", { name: /Executive Decision Report/i }),
      ).toBeInTheDocument();
    });
    expect(screen.getByRole("button", { name: /Download PDF Brief/i })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Export Excel/i })).toBeInTheDocument();

    // Navigate to Research & Evidence
    await user.click(screen.getByRole("link", { name: /Research & Evidence/i }));
    await waitFor(() => {
      expect(
        screen.getByRole("heading", { name: /Research & Evidence Center/i }),
      ).toBeInTheDocument();
    });
    expect(screen.getByText(/Manipal Academy of Higher Education/i)).toBeInTheDocument();
    expect(screen.getAllByText(/Sweta Kumari/i).length).toBeGreaterThanOrEqual(2);

    // Navigate to Settings & toggle dark mode
    await user.click(screen.getByRole("link", { name: /Settings & Methodology/i }));
    await waitFor(() => {
      expect(
        screen.getByRole("heading", { name: /Settings & Methodology/i }),
      ).toBeInTheDocument();
    });
    expect(screen.getByText(/FX Non-Conversion Notice/i)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /Dark Navy Mode/i }));
    expect(document.documentElement.classList.contains("dark")).toBe(true);
  });

  it("renders Assumptions Workspace with decimal-to-percent hydration and validation", async () => {
    setupMockFetch();
    const user = userEvent.setup();
    renderApp(`/projects/${BENCHMARK_ID}/assumptions`);

    await waitFor(() => {
      expect(
        screen.getByRole("heading", { name: /Project Assumptions Workspace/i }),
      ).toBeInTheDocument();
    });

    const discountInput = screen.getByLabelText(/Discount \/ Hurdle Rate/i) as HTMLInputElement;
    expect(discountInput.value).toBe("12");

    await user.clear(discountInput);
    await user.type(discountInput, "-150");
    await user.click(screen.getByRole("button", { name: /Preview Valuation/i }));

    await waitFor(() => {
      expect(
        screen.getByText(/Discount rate must be above -99%/i),
      ).toBeInTheDocument();
    });
  });

  it("renders Projects, Cash Flows, Valuation, WACC, Scenarios, Sensitivity, Monte Carlo, and Compare pages cleanly", async () => {
    setupMockFetch();
    const user = userEvent.setup();
    renderApp("/projects");

    await waitFor(() => {
      expect(screen.getByRole("heading", { name: /Investment Projects/i })).toBeInTheDocument();
    });
    expect(screen.getByRole("button", { name: /Reset Benchmark Case/i })).toBeInTheDocument();

    // Open Create Project Modal & check accessible dialog role
    await user.click(screen.getByRole("button", { name: /New Project/i }));
    expect(screen.getByRole("dialog")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /Cancel/i }));

    // Switch project via global selector
    const projectSelector = screen.getByLabelText("Active project") as HTMLSelectElement;
    await user.selectOptions(projectSelector, ALT_ID);
    expect(projectSelector.value).toBe(ALT_ID);

    // Cash Flow Model
    await user.click(screen.getByRole("link", { name: /Cash Flow Model/i }));
    await waitFor(() => {
      expect(screen.getByRole("heading", { name: /Cash Flow Model/i })).toBeInTheDocument();
    });

    // Capital Valuation
    await user.click(screen.getByRole("link", { name: /Capital Valuation/i }));
    await waitFor(() => {
      expect(
        screen.getByRole("heading", { name: /Capital Budgeting Valuation/i }),
      ).toBeInTheDocument();
    });

    // Cost of Capital (WACC)
    await user.click(screen.getByRole("link", { name: /Cost of Capital \(WACC\)/i }));
    await waitFor(() => {
      expect(
        screen.getByRole("heading", { name: /Cost of Capital \(CAPM & WACC\)/i }),
      ).toBeInTheDocument();
    });

    // Scenario Analysis
    await user.click(screen.getByRole("link", { name: /Scenario Analysis/i }));
    await waitFor(() => {
      expect(screen.getByRole("heading", { name: /Scenario Analysis/i })).toBeInTheDocument();
    });
    expect(screen.getByText("-₹6,97,611.90")).toBeInTheDocument();

    // Sensitivity & Break-Even
    await user.click(screen.getByRole("link", { name: /Sensitivity & Break-Even/i }));
    await waitFor(() => {
      expect(
        screen.getByRole("heading", { name: /Sensitivity & Break-Even Analysis/i }),
      ).toBeInTheDocument();
    });
    expect(screen.getByText("₹8,43,524.33")).toBeInTheDocument();

    // Monte Carlo Lab
    await user.click(screen.getByRole("link", { name: /Monte Carlo Lab/i }));
    await waitFor(() => {
      expect(
        screen.getByRole("heading", { name: /Monte Carlo Risk Laboratory/i }),
      ).toBeInTheDocument();
    });
    expect(screen.getByText(/72.0% \/ 28.0%/i)).toBeInTheDocument();

    // Investment Comparison
    await user.click(screen.getByRole("link", { name: /Investment Comparison/i }));
    await waitFor(() => {
      expect(
        screen.getByRole("heading", { name: /Investment Comparison/i }),
      ).toBeInTheDocument();
    });
  });
});
