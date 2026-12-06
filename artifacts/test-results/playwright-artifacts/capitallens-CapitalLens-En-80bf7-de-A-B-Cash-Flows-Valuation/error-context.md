# Instructions

- Following Playwright test failed.
- Explain why, be concise, respect Playwright best practices.
- Provide a snippet of code with the fix, if possible.

# Test info

- Name: capitallens.spec.ts >> CapitalLens End-to-End Verification & Visual Audit >> 01. Canonical Benchmark Verification, Projects, Assumptions, Mode A/B Cash Flows & Valuation
- Location: tests\capitallens.spec.ts:130:3

# Error details

```
Error: expect(locator).toBeVisible() failed

Locator:  getByText('Pricing Operations Automation — Simplified Benchmark').first()
Expected: visible
Received: hidden
Timeout:  15000ms

Call log:
  - Expect "toBeVisible" getByText('Pricing Operations Automation — Simplified Benchmark').first() with timeout 15000ms
  - waiting for getByText('Pricing Operations Automation — Simplified Benchmark').first()
    32 × locator resolved to <option value="dc6420ae-55fb-4707-ba22-0cfc6a1f3254">Pricing Operations Automation — Simplified Benchm…</option>
       - unexpected value "hidden"

```

```yaml
- complementary:
  - text: CapitalLens Capital Budgeting DSS
  - navigation "Primary Navigation":
    - paragraph: Overview
    - list:
      - listitem:
        - link "Executive Dashboard":
          - /url: /
      - listitem:
        - link "Investment Projects":
          - /url: /projects
    - paragraph: Modeling & Valuation
    - list:
      - listitem:
        - link "Assumptions Workspace":
          - /url: /projects/dc6420ae-55fb-4707-ba22-0cfc6a1f3254/assumptions
      - listitem:
        - link "Cash Flow Model":
          - /url: /projects/dc6420ae-55fb-4707-ba22-0cfc6a1f3254/cash-flows
      - listitem:
        - link "Capital Valuation":
          - /url: /projects/dc6420ae-55fb-4707-ba22-0cfc6a1f3254/valuation
      - listitem:
        - link "Cost of Capital (WACC)":
          - /url: /projects/dc6420ae-55fb-4707-ba22-0cfc6a1f3254/wacc
    - paragraph: Risk & Sensitivity
    - list:
      - listitem:
        - link "Scenario Analysis":
          - /url: /projects/dc6420ae-55fb-4707-ba22-0cfc6a1f3254/scenarios
      - listitem:
        - link "Sensitivity & Break-Even":
          - /url: /projects/dc6420ae-55fb-4707-ba22-0cfc6a1f3254/sensitivity
      - listitem:
        - link "Monte Carlo Lab":
          - /url: /projects/dc6420ae-55fb-4707-ba22-0cfc6a1f3254/monte-carlo
    - paragraph: Governance & Theory
    - list:
      - listitem:
        - link "IRR Limitations Lab":
          - /url: /irr-lab
      - listitem:
        - link "Investment Comparison":
          - /url: /compare
      - listitem:
        - link "Decision Report":
          - /url: /projects/dc6420ae-55fb-4707-ba22-0cfc6a1f3254/report
      - listitem:
        - link "Research & Evidence":
          - /url: /research
      - listitem:
        - link "Settings & Methodology":
          - /url: /settings
  - text: MAHE MBO649 • Track 2B MBA Finance Capstone • Sweta Kumari
- banner:
  - text: "Project:"
  - combobox "Active project":
    - option "Pricing Operations Automation — Simplified Benchmark" [selected]
    - option "Pricing Operations Automation — Detailed Mode B FCF"
    - option "Pricing Rules Engine — Modular Cloud SaaS Option"
  - text: "Scenario:"
  - combobox "Active scenario":
    - option "Pessimistic"
    - option "Base" [selected]
    - option "Optimistic"
  - text: Hypothetical Case Study
  - button "Switch to dark mode": Dark
- main:
  - strong: "Hypothetical Case Study:"
  - text: Hypothetical Financial Services Organization — modeled for academic financial evaluation (MAHE MBO649 Track 2B) and not proprietary corporate data.
  - heading "Investment Projects" [level=1]
  - paragraph: Manage capital budgeting proposals, clone scenarios, import Year 0..N schedules, or restore canonical benchmark anchors.
  - button "CSV Template"
  - button "XLSX Template"
  - button "Reset Benchmark Case"
  - button "New Project"
  - searchbox "Search investment projects"
  - text: Cash Flow Mode
  - combobox "Cash Flow Mode":
    - option "All Modes" [selected]
    - option "Mode A — Direct"
    - option "Mode B — Detailed FCF"
  - heading "Pricing Operations Automation — Simplified Benchmark" [level=2]
  - text: Benchmark Hypothetical Active
  - paragraph: Operations Automation • Mode A Direct • Updated 06 Dec 2026, 05:51 pm
  - paragraph: Canonical simplified benchmark case (Mode A Direct, excluding tax, depreciation, inflation, and working capital) evaluating pricing operations automation for a hypothetical financial services organization.
  - term: Outlay
  - definition: ₹25,00,000
  - term: Hurdle
  - definition: 12.00%
  - term: NPV
  - definition: ₹2,03,582.15
  - term: IRR
  - definition: 15.24%
  - button "Open Workspace"
  - button "Edit Info"
  - button "Duplicate"
  - button "Import CF"
  - button "JSON"
  - button "Locked" [disabled]
  - heading "Pricing Operations Automation — Detailed Mode B FCF" [level=2]
  - text: Benchmark Hypothetical
  - paragraph: Operations Automation • Mode B Detailed FCF • Updated 06 Dec 2026, 05:51 pm
  - paragraph: Detailed Mode B unlevered Free Cash Flow evaluation incorporating Year 0 CapEx breakdown (₹28,50,000), 85% realizable cash savings, 3-month implementation delay, 25% corporate tax, straight-line depreciation, NWC build & recovery, Year 3 replacement CapEx, and salvage value for a hypothetical financial services organization.
  - term: Outlay
  - definition: ₹28,50,000
  - term: Hurdle
  - definition: 12.00%
  - term: NPV
  - definition: ₹94,417.13
  - term: IRR
  - definition: 13.17%
  - button "Open Workspace"
  - button "Edit Info"
  - button "Duplicate"
  - button "Import CF"
  - button "JSON"
  - button "Delete"
  - heading "Pricing Rules Engine — Modular Cloud SaaS Option" [level=2]
  - text: Benchmark Hypothetical
  - paragraph: SaaS Modernization • Mode A Direct • Updated 06 Dec 2026, 05:51 pm
  - paragraph: Lower-outlay modular cloud SaaS pricing engine alternative for mutually exclusive scale-disparity and NPV-vs-IRR comparison in a hypothetical financial services organization.
  - term: Outlay
  - definition: ₹12,00,000
  - term: Hurdle
  - definition: 12.00%
  - term: NPV
  - definition: ₹1,69,814.96
  - term: IRR
  - definition: 17.57%
  - button "Open Workspace"
  - button "Edit Info"
  - button "Duplicate"
  - button "Import CF"
  - button "JSON"
  - button "Delete"
- contentinfo: CapitalLens — Intelligent Capital Budgeting & Investment Decision Support (Hypothetical Case Study) MAHE MBA Finance (Sem 4, MBO649 Track 2B) • Sweta Kumari
```

```
Error: Console errors: Failed to load resource: the server responded with a status of 404 (Not Found)

expect(received).toEqual(expected) // deep equality

- Expected  - 1
+ Received  + 3

- Array []
+ Array [
+   "Failed to load resource: the server responded with a status of 404 (Not Found)",
+ ]
```

# Test source

```ts
  1   | import fs from "node:fs";
  2   | import path from "node:path";
  3   | import { fileURLToPath } from "node:url";
  4   | import { expect, test, type Page } from "@playwright/test";
  5   | 
  6   | const __dirname = path.dirname(fileURLToPath(import.meta.url));
  7   | const SCREENSHOTS_DIR = path.resolve(__dirname, "../../artifacts/screenshots");
  8   | const REPORTS_DIR = path.resolve(__dirname, "../../artifacts/reports");
  9   | const BRAIN_DIR =
  10  |   "C:/Users/kriti/.gemini/antigravity/brain/4d2615aa-cc3c-42db-b19e-843f6f0a04d2";
  11  | 
  12  | const BENCHMARK_NAME = "Pricing Operations Automation — Simplified Benchmark";
  13  | const MODE_B_NAME = "Pricing Operations Automation — Detailed Mode B FCF";
  14  | const ALT_CLOUD_NAME = "Pricing Rules Engine — Modular Cloud SaaS Option";
  15  | const E2E_PROJECT_NAME = "E2E Automated Underwriting Pilot";
  16  | 
  17  | fs.mkdirSync(SCREENSHOTS_DIR, { recursive: true });
  18  | fs.mkdirSync(REPORTS_DIR, { recursive: true });
  19  | fs.mkdirSync(BRAIN_DIR, { recursive: true });
  20  | 
  21  | interface ErrorTracker {
  22  |   consoleErrors: string[];
  23  |   pageErrors: string[];
  24  |   serverErrors: string[];
  25  | }
  26  | 
  27  | function attachErrorTrackers(page: Page): ErrorTracker {
  28  |   const tracker: ErrorTracker = {
  29  |     consoleErrors: [],
  30  |     pageErrors: [],
  31  |     serverErrors: [],
  32  |   };
  33  |   page.on("console", (msg) => {
  34  |     if (msg.type() === "error") {
  35  |       tracker.consoleErrors.push(msg.text());
  36  |     }
  37  |   });
  38  |   page.on("pageerror", (err) => {
  39  |     tracker.pageErrors.push(String(err));
  40  |   });
  41  |   page.on("response", (res) => {
  42  |     if (res.status() >= 500) {
  43  |       tracker.serverErrors.push(`${res.status()} ${res.url()}`);
  44  |     }
  45  |   });
  46  |   return tracker;
  47  | }
  48  | 
  49  | function assertNoRuntimeErrors(tracker: ErrorTracker) {
> 50  |   expect(tracker.consoleErrors, `Console errors: ${tracker.consoleErrors.join(" | ")}`).toEqual([]);
      |                                                                                         ^ Error: Console errors: Failed to load resource: the server responded with a status of 404 (Not Found)
  51  |   expect(tracker.pageErrors, `Page errors: ${tracker.pageErrors.join(" | ")}`).toEqual([]);
  52  |   expect(tracker.serverErrors, `HTTP 5xx errors: ${tracker.serverErrors.join(" | ")}`).toEqual([]);
  53  | }
  54  | 
  55  | async function waitForUiSettled(page: Page, expectChart = true) {
  56  |   await page.waitForLoadState("networkidle");
  57  |   // Wait for any skeleton loaders to clear
  58  |   await expect(page.locator(".animate-pulse")).toHaveCount(0);
  59  |   if (expectChart) {
  60  |     await expect(page.locator(".recharts-surface").first()).toBeVisible();
  61  |   }
  62  |   // Allow Recharts SVG transitions & layout paints to finish cleanly before capture
  63  |   await page.waitForTimeout(900);
  64  | }
  65  | 
  66  | async function ensureActiveProject(page: Page, projectName: string) {
  67  |   const selector = page.locator("#global-project-selector");
  68  |   await expect(selector).toBeVisible();
  69  |   const targetOption = selector.locator("option", { hasText: projectName }).first();
  70  |   await expect(targetOption).toHaveCount(1);
  71  |   const targetValue = await targetOption.getAttribute("value");
  72  |   if (targetValue && (await selector.inputValue()) !== targetValue) {
  73  |     await selector.selectOption(targetValue);
  74  |     await waitForUiSettled(page, false);
  75  |   }
  76  | }
  77  | 
  78  | async function captureShot(
  79  |   page: Page,
  80  |   filename: string,
  81  |   options: { fullPage?: boolean; copyToBrain?: boolean } = {},
  82  | ) {
  83  |   const { fullPage = true, copyToBrain = false } = options;
  84  |   const outPath = path.join(SCREENSHOTS_DIR, filename);
  85  |   await page.screenshot({ path: outPath, fullPage });
  86  |   expect(fs.existsSync(outPath)).toBe(true);
  87  |   expect(fs.statSync(outPath).size).toBeGreaterThan(10_000);
  88  |   if (copyToBrain) {
  89  |     fs.copyFileSync(outPath, path.join(BRAIN_DIR, filename));
  90  |   }
  91  | }
  92  | 
  93  | test.describe.serial("CapitalLens End-to-End Verification & Visual Audit", () => {
  94  |   let tracker: ErrorTracker;
  95  |   let benchmarkId = "";
  96  | 
  97  |   test.beforeAll(async ({ request }) => {
  98  |     // Ensure clean canonical seed state and clean up any leftover E2E projects
  99  |     const seedRes = await request.post("http://127.0.0.1:5173/api/v1/projects/seed-benchmark");
  100 |     expect(seedRes.ok()).toBe(true);
  101 | 
  102 |     const listRes = await request.get("http://127.0.0.1:5173/api/v1/projects");
  103 |     expect(listRes.ok()).toBe(true);
  104 |     const projects = (await listRes.json()) as Array<{
  105 |       id: string;
  106 |       code: string | null;
  107 |       name: string;
  108 |     }>;
  109 | 
  110 |     for (const p of projects) {
  111 |       if (p.name.startsWith("E2E ")) {
  112 |         await request.delete(`http://127.0.0.1:5173/api/v1/projects/${p.id}`);
  113 |       }
  114 |       if (p.code === "BENCH-SIMPLIFIED") {
  115 |         benchmarkId = p.id;
  116 |       }
  117 |     }
  118 |     expect(benchmarkId).not.toBe("");
  119 |   });
  120 | 
  121 |   test.beforeEach(async ({ page }) => {
  122 |     tracker = attachErrorTrackers(page);
  123 |     await page.setViewportSize({ width: 1440, height: 900 });
  124 |   });
  125 | 
  126 |   test.afterEach(async () => {
  127 |     assertNoRuntimeErrors(tracker);
  128 |   });
  129 | 
  130 |   test("01. Canonical Benchmark Verification, Projects, Assumptions, Mode A/B Cash Flows & Valuation", async ({
  131 |     page,
  132 |   }) => {
  133 |     await page.goto("/");
  134 |     await ensureActiveProject(page, BENCHMARK_NAME);
  135 |     await waitForUiSettled(page, true);
  136 | 
  137 |     // Hypothetical case study badge & canonical benchmark figures
  138 |     await expect(page.getByText(/Hypothetical Case Study/i).first()).toBeVisible();
  139 |     await expect(page.getByRole("heading", { name: BENCHMARK_NAME })).toBeVisible();
  140 |     await expect(page.getByText("₹25,00,000").first()).toBeVisible();
  141 |     await expect(page.getByText("₹2,03,582.15").first()).toBeVisible();
  142 |     await expect(page.getByText("15.24%").first()).toBeVisible();
  143 |     await expect(page.getByText("1.0814").first()).toBeVisible();
  144 |     await expect(page.getByText(/3\.33 yrs/i).first()).toBeVisible();
  145 | 
  146 |     // Projects directory
  147 |     await page.getByRole("link", { name: "Investment Projects" }).click();
  148 |     await waitForUiSettled(page, false);
  149 |     await expect(page.getByText(BENCHMARK_NAME).first()).toBeVisible();
  150 |     await expect(page.getByText(MODE_B_NAME).first()).toBeVisible();
```