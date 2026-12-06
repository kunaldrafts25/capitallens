import fs from "node:fs";
import path from "node:path";
import { defineConfig } from "@playwright/test";

function resolveChromiumExecutable(): string | undefined {
  if (process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH) {
    return process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH;
  }
  const localAppData = process.env.LOCALAPPDATA;
  if (!localAppData) return undefined;
  const candidate = path.join(
    localAppData,
    "ms-playwright",
    "chromium_headless_shell-1255",
    "chrome-headless-shell-win64",
    "chrome-headless-shell.exe",
  );
  return fs.existsSync(candidate) ? candidate : undefined;
}

const executablePath = resolveChromiumExecutable();

export default defineConfig({
  testDir: "./tests",
  fullyParallel: false,
  workers: 1,
  retries: 0,
  timeout: 60_000,
  expect: {
    timeout: 15_000,
  },
  reporter: [
    ["list"],
    ["json", { outputFile: "../artifacts/test-results/playwright-results.json" }],
  ],
  outputDir: "../artifacts/test-results/playwright-artifacts",
  use: {
    baseURL: "http://127.0.0.1:5173",
    viewport: { width: 1440, height: 900 },
    acceptDownloads: true,
    headless: true,
    launchOptions: executablePath ? { executablePath } : {},
    trace: "retain-on-failure",
  },
});
