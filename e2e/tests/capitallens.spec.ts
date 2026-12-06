import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { expect, test, type Page } from "@playwright/test";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const SCREENSHOTS_DIR = path.resolve(__dirname, "../../artifacts/screenshots");
const REPORTS_DIR = path.resolve(__dirname, "../../artifacts/reports");
const BRAIN_DIR =
  "C:/Users/kriti/.gemini/antigravity/brain/4d2615aa-cc3c-42db-b19e-843f6f0a04d2";

const BENCHMARK_NAME = "Pricing Operations Automation — Simplified Benchmark";
const MODE_B_NAME = "Pricing Operations Automation — Detailed Mode B FCF";
const ALT_CLOUD_NAME = "Pricing Rules Engine — Modular Cloud SaaS Option";
const E2E_PROJECT_NAME = "E2E Automated Underwriting Pilot";

fs.mkdirSync(SCREENSHOTS_DIR, { recursive: true });
fs.mkdirSync(REPORTS_DIR, { recursive: true });
fs.mkdirSync(BRAIN_DIR, { recursive: true });

interface ErrorTracker {
  consoleErrors: string[];
  pageErrors: string[];
  serverErrors: string[];
}

function attachErrorTrackers(page: Page): ErrorTracker {
  const tracker: ErrorTracker = {
    consoleErrors: [],
    pageErrors: [],
    serverErrors: [],
  };
  page.on("console", (msg) => {
    if (msg.type() === "error") {
      tracker.consoleErrors.push(msg.text());
    }
  });
  page.on("pageerror", (err) => {
    tracker.pageErrors.push(String(err));
  });
  page.on("response", (res) => {
    if (res.status() >= 500) {
      tracker.serverErrors.push(`${res.status()} ${res.url()}`);
    }
  });
  return tracker;
}

function assertNoRuntimeErrors(tracker: ErrorTracker) {
  expect(tracker.consoleErrors, `Console errors: ${tracker.consoleErrors.join(" | ")}`).toEqual([]);
  expect(tracker.pageErrors, `Page errors: ${tracker.pageErrors.join(" | ")}`).toEqual([]);
  expect(tracker.serverErrors, `HTTP 5xx errors: ${tracker.serverErrors.join(" | ")}`).toEqual([]);
}

async function waitForUiSettled(page: Page, expectChart = true) {
  await page.waitForLoadState("networkidle");
  // Wait for any skeleton loaders to clear
  await expect(page.locator(".animate-pulse")).toHaveCount(0);
  if (expectChart) {
    await expect(page.locator(".recharts-surface").first()).toBeVisible();
  }
  // Allow Recharts SVG transitions & layout paints to finish cleanly before capture
  await page.waitForTimeout(900);
}

async function ensureActiveProject(page: Page, projectName: string) {
  const selector = page.locator("#global-project-selector");
  await expect(selector).toBeVisible();
  const targetOption = selector.locator("option", { hasText: projectName }).first();
  await expect(targetOption).toHaveCount(1);
  const targetValue = await targetOption.getAttribute("value");
  if (targetValue && (await selector.inputValue()) !== targetValue) {
    await selector.selectOption(targetValue);
    await waitForUiSettled(page, false);
  }
}

async function captureShot(
  page: Page,
  filename: string,
  options: { fullPage?: boolean; copyToBrain?: boolean } = {},
) {
  const { fullPage = true, copyToBrain = false } = options;
  const outPath = path.join(SCREENSHOTS_DIR, filename);
  await page.screenshot({ path: outPath, fullPage });
  expect(fs.existsSync(outPath)).toBe(true);
  expect(fs.statSync(outPath).size).toBeGreaterThan(10_000);
  if (copyToBrain) {
    fs.copyFileSync(outPath, path.join(BRAIN_DIR, filename));
  }
}

test.describe.serial("CapitalLens End-to-End Verification & Visual Audit", () => {
  let tracker: ErrorTracker;
  let benchmarkId = "";

  test.beforeAll(async ({ request }) => {
    // Ensure clean canonical seed state and clean up any leftover E2E projects
    const seedRes = await request.post("http://127.0.0.1:5173/api/v1/projects/seed-benchmark");
    expect(seedRes.ok()).toBe(true);

    const listRes = await request.get("http://127.0.0.1:5173/api/v1/projects");
    expect(listRes.ok()).toBe(true);
    const projects = (await listRes.json()) as Array<{
      id: string;
      code: string | null;
      name: string;
    }>;

    for (const p of projects) {
      if (p.name.startsWith("E2E ")) {
        await request.delete(`http://127.0.0.1:5173/api/v1/projects/${p.id}`);
      }
      if (p.code === "BENCH-SIMPLIFIED") {
        benchmarkId = p.id;
      }
    }
    expect(benchmarkId).not.toBe("");
  });

  test.beforeEach(async ({ page }) => {
    tracker = attachErrorTrackers(page);
    await page.setViewportSize({ width: 1440, height: 900 });
  });

  test.afterEach(async () => {
    assertNoRuntimeErrors(tracker);
  });

  test("01. Canonical Benchmark Verification, Projects, Assumptions, Mode A/B Cash Flows & Valuation", async ({
    page,
  }) => {
    await page.goto("/");
    await ensureActiveProject(page, BENCHMARK_NAME);
    await waitForUiSettled(page, true);

    // Hypothetical case study badge & canonical benchmark figures
    await expect(page.getByText(/Hypothetical Case Study/i).first()).toBeVisible();
    await expect(page.getByRole("heading", { name: BENCHMARK_NAME })).toBeVisible();
    await expect(page.getByText("₹25,00,000").first()).toBeVisible();
    await expect(page.getByText("₹2,03,582.15").first()).toBeVisible();
    await expect(page.getByText("15.24%").first()).toBeVisible();
    await expect(page.getByText("1.0814").first()).toBeVisible();
    await expect(page.getByText(/3\.33 yrs/i).first()).toBeVisible();

    // Projects directory
    await page.getByRole("link", { name: "Investment Projects" }).click();
    await waitForUiSettled(page, false);
    await expect(page.getByText(BENCHMARK_NAME).first()).toBeVisible();
    await expect(page.getByText(MODE_B_NAME).first()).toBeVisible();
    await expect(page.getByText(ALT_CLOUD_NAME).first()).toBeVisible();
    await captureShot(page, "02_investment_projects.png", { fullPage: true });

    // Open Assumptions Workspace for benchmark
    await page.goto(`/projects/${benchmarkId}/assumptions`);
    await waitForUiSettled(page, false);
    await expect(page.getByLabel("Initial Outlay (Canonical Y0)")).toHaveValue("2500000");
    await expect(page.getByLabel("Discount / Hurdle Rate (%)")).toHaveValue("12");
    await expect(page.getByLabel("Annual Gross Savings")).toHaveValue("900000");
    await expect(page.getByLabel("Annual Operating Cost (Opex)")).toHaveValue("150000");
    await expect(page.getByText("₹2,03,582.15").first()).toBeVisible();
    await expect(page.getByText("15.2382%").first()).toBeVisible();
    await captureShot(page, "03_project_assumptions.png", { fullPage: true });

    // Cash Flow Schedule (Mode A Benchmark)
    await page.getByRole("link", { name: "Cash Flow Model" }).click();
    await waitForUiSettled(page, true);
    await expect(page.getByText("-₹25,00,000.00").first()).toBeVisible();
    await expect(page.getByText("₹7,50,000.00").first()).toBeVisible();
    await captureShot(page, "04_cash_flow_schedule.png", { fullPage: true });

    // Switch temporarily to Mode B Detailed FCF to verify full waterfall columns
    await ensureActiveProject(page, MODE_B_NAME);
    await waitForUiSettled(page, true);
    await expect(page.getByText("Mode B: Unlevered FCF Waterfall")).toBeVisible();
    await expect(page.getByRole("columnheader", { name: "EBITDA" })).toBeVisible();
    await expect(page.getByRole("columnheader", { name: "NOPAT" })).toBeVisible();
    await expect(page.getByRole("columnheader", { name: "ΔWC" })).toBeVisible();

    // Switch back to Simplified Benchmark & open Capital Valuation
    await ensureActiveProject(page, BENCHMARK_NAME);
    await page.getByRole("link", { name: "Capital Valuation" }).click();
    await waitForUiSettled(page, true);
    await expect(page.getByText("₹2,03,582.15").first()).toBeVisible();
    await expect(page.getByText("15.2382%").first()).toBeVisible();
    await expect(page.getByText("Root 1: 15.2382%")).toBeVisible();
    await expect(page.getByText("1.0814").first()).toBeVisible();
    await captureShot(page, "05_npv_irr_valuation.png", { fullPage: true });
  });

  test("02. End-to-End CRUD, Assumption Edit, Mode A Overrides, WACC Apply, Custom Scenario & SQLite Persistence Across Reload", async ({
    page,
  }) => {
    await page.goto("/projects");
    await waitForUiSettled(page, false);

    // 1. Create new investment project via UI
    await page.getByRole("button", { name: "New Project" }).click();
    await page.getByLabel("Project Name").fill(E2E_PROJECT_NAME);
    await page.getByLabel("Project Code (Optional)").fill("E2E-PILOT-01");
    await page.getByLabel("Category").fill("Risk Operations");
    await page
      .getByLabel("Description")
      .fill("Hypothetical E2E SQLite persistence verification pilot.");
    await page.getByRole("button", { name: "Create Project" }).click();
    await expect(page.getByRole("status")).toContainText(E2E_PROJECT_NAME);

    // Open Workspace for the new project
    const newCard = page.locator("div").filter({ hasText: E2E_PROJECT_NAME });
    await expect(newCard.first()).toBeVisible();
    await ensureActiveProject(page, E2E_PROJECT_NAME);
    await page.getByRole("link", { name: "Assumptions Workspace" }).click();
    await waitForUiSettled(page, false);

    // 2. Configure assumptions -> Preview -> Save -> Reload -> Verify persistence
    await page.getByLabel("Horizon (Years)").fill("4");
    await page.getByLabel("Discount / Hurdle Rate (%)").fill("10");
    await page.getByLabel("Initial Outlay (Canonical Y0)").fill("1000000");
    await page.getByLabel("Annual Gross Savings").fill("450000");
    await page.getByLabel("Annual Operating Cost (Opex)").fill("100000");

    await page.getByRole("button", { name: "Preview Valuation" }).click();
    await expect(page.getByText("₹1,09,452.90").first()).toBeVisible();

    await page.getByRole("button", { name: /Save & Recalculate/i }).click();
    await expect(page.getByRole("status")).toContainText("Assumptions saved");

    await page.reload();
    await waitForUiSettled(page, false);
    await expect(page.getByLabel("Initial Outlay (Canonical Y0)")).toHaveValue("1000000");
    await expect(page.getByLabel("Annual Gross Savings")).toHaveValue("450000");
    await expect(page.getByLabel("Horizon (Years)")).toHaveValue("4");
    await expect(page.getByText("₹1,09,452.90").first()).toBeVisible();

    // 3. Test Mode A Direct Cash Flow override & persistence
    await page.getByRole("link", { name: "Cash Flow Model" }).click();
    await waitForUiSettled(page, true);
    const y1OverrideInput = page.getByLabel("Direct net cash flow override for Year 1");
    await y1OverrideInput.fill("500000");
    await page.getByRole("button", { name: "Save Overrides" }).click();
    await expect(page.getByRole("status")).toContainText("Cash flow overrides saved");

    await page.reload();
    await waitForUiSettled(page, true);
    await expect(page.getByLabel("Direct net cash flow override for Year 1")).toHaveValue("500000");
    await expect(page.getByText("₹5,00,000.00").first()).toBeVisible();

    await page.getByRole("button", { name: "Clear Overrides" }).click();
    await expect(page.getByRole("status")).toContainText("overrides cleared");

    // 4. Test Cost of Capital (WACC) & Apply WACC as Project Hurdle Rate
    await page.getByRole("link", { name: "Cost of Capital (WACC)" }).click();
    await waitForUiSettled(page, true);
    await page.getByLabel("Risk-Free Rate Rf (%)").fill("6.5");
    await page.getByLabel("Asset / Equity Beta (β)").fill("1.2");
    await page.getByLabel("Equity Risk Premium ERP (%)").fill("6");
    await page.getByLabel("Equity Weight (%)").fill("80");
    await page.getByLabel("Debt Weight (%)").fill("20");
    await page.getByLabel("Project Risk Adjustment (%)").fill("0");

    await page.getByRole("button", { name: "Calculate WACC" }).click();
    await page.getByRole("button", { name: "Apply WACC as Project Hurdle Rate" }).click();
    await expect(page.getByRole("status")).toContainText("applied recommended hurdle rate");

    await page.getByRole("link", { name: "Assumptions Workspace" }).click();
    await page.reload();
    await waitForUiSettled(page, false);
    const appliedRateVal = Number(
      await page.getByLabel("Discount / Hurdle Rate (%)").inputValue(),
    );
    expect(appliedRateVal).toBeGreaterThan(10);
    expect(appliedRateVal).toBeLessThan(15);

    // 5. Create & save custom scenario + verify persistence
    await page.getByRole("link", { name: "Scenario Analysis" }).click();
    await waitForUiSettled(page, true);
    await page.getByRole("button", { name: "Add Scenario" }).click();

    await page.getByLabel("Pessimistic probability percent").fill("20");
    await page.getByLabel("Base probability percent").fill("40");
    await page.getByLabel("Optimistic probability percent").fill("20");
    await page.getByLabel("Scenario 4 name").fill("Accelerated Rollout");
    await page.getByLabel("Accelerated Rollout probability percent").fill("20");
    await page.getByLabel("Accelerated Rollout gross savings").fill("600000");

    await page.getByRole("button", { name: /Save & Evaluate Scenarios/i }).click();
    await expect(page.getByRole("status")).toContainText("Scenarios saved");

    await page.reload();
    await waitForUiSettled(page, true);
    await expect(page.getByRole("cell", { name: "Accelerated Rollout" })).toBeVisible();

    // 6. Clean up temporary E2E project via UI Delete modal
    await page.getByRole("link", { name: "Investment Projects" }).click();
    await waitForUiSettled(page, false);
    const projectCard = page
      .locator("div.rounded-xl")
      .filter({ has: page.getByRole("heading", { name: E2E_PROJECT_NAME }) })
      .first();
    await projectCard.getByRole("button", { name: "Delete" }).click();
    await page.getByRole("button", { name: "Confirm Delete" }).click();
    await expect(page.getByRole("status")).toContainText("Deleted project");
    await expect(page.getByRole("heading", { name: E2E_PROJECT_NAME })).toHaveCount(0);
  });

  test("03. Benchmark WACC, Scenarios, Tornado, 2-Way Heatmap, Break-Even, Monte Carlo & Executive Dashboard Screenshots", async ({
    page,
  }) => {
    await page.goto(`/projects/${benchmarkId}/wacc`);
    await ensureActiveProject(page, BENCHMARK_NAME);
    await waitForUiSettled(page, true);
    await expect(page.getByText(/Current project hurdle: 12\.00%/i)).toBeVisible();
    await captureShot(page, "06_wacc_calculator.png", { fullPage: true });

    // Scenario Analysis canonical values: -₹6,97,611.90 / ₹2,03,582.15 / ₹11,04,776.20
    await page.goto(`/projects/${benchmarkId}/scenarios`);
    await waitForUiSettled(page, true);
    await expect(page.getByText("-₹6,97,611.90").first()).toBeVisible();
    await expect(page.getByText("₹2,03,582.15").first()).toBeVisible();
    await expect(page.getByText("₹11,04,776.20").first()).toBeVisible();
    await captureShot(page, "07_scenario_comparison.png", { fullPage: true });

    // Sensitivity & Break-Even Analysis
    await page.goto(`/projects/${benchmarkId}/sensitivity`);
    await waitForUiSettled(page, true);
    // Verify Tornado swing buttons work and leave at ±20%
    await page.getByRole("button", { name: "±10%" }).click();
    await waitForUiSettled(page, true);
    await page.getByRole("button", { name: "±20%" }).click();
    await waitForUiSettled(page, true);

    const tornadoCard = page
      .locator("div.rounded-xl")
      .filter({ hasText: "1-Variable Tornado Sensitivity" })
      .first();
    await tornadoCard.scrollIntoViewIfNeeded();
    await page.waitForTimeout(300);
    await captureShot(page, "08_tornado_chart.png", { fullPage: false });

    // Verify 2-way sensitivity heatmap computes & renders
    await page.getByRole("button", { name: "Compute Grid" }).click();
    await page.waitForLoadState("networkidle");
    const heatmapCard = page
      .locator("div.rounded-xl")
      .filter({ hasText: "2-Variable Sensitivity Heatmap" })
      .first();
    await expect(heatmapCard.locator("tbody td").first()).toBeVisible();
    await heatmapCard.scrollIntoViewIfNeeded();
    await page.waitForTimeout(300);
    await captureShot(page, "09_two_way_sensitivity_heatmap.png", { fullPage: false });

    // Verify Break-Even table shows ₹8,43,524.33
    const breakevenCard = page
      .locator("div.rounded-xl")
      .filter({ hasText: "Exact Root-Solved Break-Even Analysis" })
      .first();
    await expect(breakevenCard.getByText("₹8,43,524.33").first()).toBeVisible();
    await expect(breakevenCard.locator("tbody tr")).toHaveCount(5);
    await breakevenCard.scrollIntoViewIfNeeded();
    await page.waitForTimeout(300);
    await captureShot(page, "10_breakeven_analysis.png", { fullPage: false });

    // Monte Carlo Risk Laboratory (seed=42, 1,000 -> 5,000 runs)
    await page.goto(`/projects/${benchmarkId}/monte-carlo`);
    await waitForUiSettled(page, false);
    await expect(page.getByLabel("PRNG Seed (Reproducibility)")).toHaveValue("42");

    await page.getByRole("button", { name: "1,000 Runs" }).click();
    await page.getByRole("button", { name: /Run 1,000 Simulations/i }).click();
    await waitForUiSettled(page, true);
    await expect(page.getByText(/Seed 42/i).first()).toBeVisible();
    await expect(page.getByText(/Simulation Disclaimer/i).first()).toBeVisible();

    await page.getByRole("button", { name: "5,000 Runs" }).click();
    await page.getByRole("button", { name: /Run 5,000 Simulations/i }).click();
    await waitForUiSettled(page, true);
    await expect(page.getByText(/5,000 trials/i).first()).toBeVisible();
    await expect(page.getByText("Simulated NPV Distribution Histogram")).toBeVisible();
    await expect(page.getByText("Cumulative Probability S-Curve (CDF)")).toBeVisible();
    await captureShot(page, "11_monte_carlo_simulation.png", {
      fullPage: true,
      copyToBrain: true,
    });

    // Now return to Executive Dashboard so Risk & Probabilistic Signals + 6 charts are all populated
    await page.goto("/");
    await ensureActiveProject(page, BENCHMARK_NAME);
    await waitForUiSettled(page, true);
    await expect(page.getByText(/5,000 \(seed 42\)/i)).toBeVisible();
    await captureShot(page, "01_executive_dashboard.png", {
      fullPage: true,
      copyToBrain: true,
    });
  });

  test("04. IRR Lab (7 Cases + Custom), Compare, Decision Report & 4 Exports, Research, Dark Mode & Mobile Responsive", async ({
    page,
  }) => {
    // 1. IRR Limitations Lab
    await page.goto("/irr-lab");
    await waitForUiSettled(page, true);
    const tabs = page.getByRole("tab");
    await expect(tabs).toHaveCount(8); // 7 canonical cases + Custom Cash Flow Tester

    // Case 1: Multiple IRRs ([-100, 230, -132] -> 10% & 20%)
    await expect(page.getByText(/10\.00% & 20\.00%/).first()).toBeVisible();
    await captureShot(page, "12_multiple_irr_demonstration.png", {
      fullPage: true,
      copyToBrain: true,
    });

    // Visit cases 2..6 to verify every tab renders cleanly
    await tabs.nth(1).click();
    await waitForUiSettled(page, true);
    await tabs.nth(2).click(); // Scale Disparity (₹1L vs ₹10L @ 10%)
    await waitForUiSettled(page, true);
    await expect(page.getByText("1,00,000").first()).toBeVisible();
    await expect(page.getByText("10,00,000").first()).toBeVisible();
    await tabs.nth(3).click();
    await waitForUiSettled(page, true);
    await tabs.nth(4).click();
    await waitForUiSettled(page, true);
    await tabs.nth(5).click();
    await waitForUiSettled(page, true);

    // Case 7: NPV vs IRR Ranking Conflict
    await tabs.nth(6).click();
    await waitForUiSettled(page, true);
    await expect(page.getByText("Incremental Cash Flow Analysis")).toBeVisible();
    await captureShot(page, "13_npv_vs_irr_ranking_conflict.png", { fullPage: true });

    // Custom Cash Flow Tester
    await tabs.nth(7).click();
    await page.getByRole("button", { name: "Evaluate Custom Stream" }).click();
    await waitForUiSettled(page, true);
    await expect(page.getByText("10.0000%").first()).toBeVisible();
    await expect(page.getByText("20.0000%").first()).toBeVisible();

    // 2. Investment Comparison (/compare)
    await page.goto("/compare");
    await waitForUiSettled(page, true);
    await expect(page.getByText("NPV vs. IRR Ranking Conflict Detected")).toBeVisible();
    await expect(page.getByText("Pairwise Incremental Cash Flow Analysis")).toBeVisible();
    await captureShot(page, "14_investment_comparison.png", { fullPage: true });

    // 3. Executive Decision Report & 4 Exports (JSON, CSV, Excel, PDF)
    await page.goto(`/projects/${benchmarkId}/report`);
    await ensureActiveProject(page, BENCHMARK_NAME);
    await waitForUiSettled(page, false);
    await expect(page.getByText("Weighted Decision Criteria Scorecard")).toBeVisible();
    await captureShot(page, "15_final_investment_recommendation.png", {
      fullPage: true,
      copyToBrain: true,
    });

    // JSON Export
    const [jsonDl] = await Promise.all([
      page.waitForEvent("download"),
      page.getByRole("button", { name: "Export JSON" }).click(),
    ]);
    const jsonPath = path.join(REPORTS_DIR, "capitallens_benchmark_report.json");
    await jsonDl.saveAs(jsonPath);
    const jsonObj = JSON.parse(fs.readFileSync(jsonPath, "utf-8"));
    expect(jsonObj.project.code).toBe("BENCH-SIMPLIFIED");
    expect(Math.abs(jsonObj.valuation.npv - 203582.151759)).toBeLessThan(0.01);
    expect(Math.abs(jsonObj.valuation.irr - 0.15238237)).toBeLessThan(1e-6);

    // CSV Export
    const [csvDl] = await Promise.all([
      page.waitForEvent("download"),
      page.getByRole("button", { name: "Export CSV" }).click(),
    ]);
    const csvPath = path.join(REPORTS_DIR, "capitallens_benchmark_cashflows.csv");
    await csvDl.saveAs(csvPath);
    const csvText = fs.readFileSync(csvPath, "utf-8");
    expect(csvText).toContain("203582.15");
    expect(csvText).toContain("750000");

    // Excel (.xlsx) Export
    const [xlsxDl] = await Promise.all([
      page.waitForEvent("download"),
      page.getByRole("button", { name: "Export Excel (.xlsx)" }).click(),
    ]);
    const xlsxPath = path.join(REPORTS_DIR, "capitallens_benchmark_model.xlsx");
    await xlsxDl.saveAs(xlsxPath);
    const xlsxBuf = fs.readFileSync(xlsxPath);
    expect(xlsxBuf.subarray(0, 2).toString("utf-8")).toBe("PK");
    expect(xlsxBuf.length).toBeGreaterThan(5000);

    // PDF Export
    const [pdfDl] = await Promise.all([
      page.waitForEvent("download"),
      page.getByRole("button", { name: "Download PDF Brief" }).click(),
    ]);
    const pdfPath = path.join(REPORTS_DIR, "capitallens_benchmark_brief.pdf");
    await pdfDl.saveAs(pdfPath);
    const pdfBuf = fs.readFileSync(pdfPath);
    expect(pdfBuf.subarray(0, 5).toString("utf-8")).toBe("%PDF-");
    expect(pdfBuf.length).toBeGreaterThan(10_000);

    // 4. Research & Evidence Center
    await page.goto("/research");
    await waitForUiSettled(page, false);
    await expect(page.getByText("Verified Pipeline Results Loaded")).toBeVisible();
    await expect(page.getByText("₹2,03,582.15").first()).toBeVisible();
    await expect(page.getByText("₹94,417.13").first()).toBeVisible();
    await captureShot(page, "16_research_and_export_center.png", { fullPage: true });

    // 5. Settings & Dark Mode Toggle + 17th Screenshot
    await page.goto("/settings");
    await waitForUiSettled(page, false);
    await page.getByRole("button", { name: /Dark Navy Mode/i }).click();
    await expect(page.locator("html")).toHaveClass(/dark/);

    await page.goto("/");
    await ensureActiveProject(page, BENCHMARK_NAME);
    await waitForUiSettled(page, true);
    await captureShot(page, "17_dashboard_dark_mode.png", {
      fullPage: true,
      copyToBrain: true,
    });

    // Toggle back to light mode via header button
    await page.getByRole("button", { name: "Switch to light mode" }).click();
    await expect(page.locator("html")).not.toHaveClass(/dark/);

    // 6. Responsive Layout Check (Mobile 390x844)
    await page.setViewportSize({ width: 390, height: 844 });
    for (const route of ["/", "/projects", "/irr-lab", "/compare"]) {
      await page.goto(route);
      await waitForUiSettled(page, route === "/" || route === "/irr-lab" || route === "/compare");
      const overflowPx = await page.evaluate(
        () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
      );
      expect(overflowPx, `Horizontal overflow on mobile route ${route}`).toBeLessThanOrEqual(2);
    }
    const mobileMenuBtn = page.getByRole("button", { name: "Open navigation menu" });
    await expect(mobileMenuBtn).toBeVisible();
    await mobileMenuBtn.click();
    await expect(page.getByRole("button", { name: "Close navigation menu" })).toBeVisible();
    await page.getByRole("button", { name: "Close navigation menu" }).click();
  });
});
