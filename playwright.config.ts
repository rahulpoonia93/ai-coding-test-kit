import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "./tests",
  workers: 1, // the API's chaos switch is global: tests must run one at a time
  fullyParallel: false,
  retries: 0,
  timeout: 30_000,
  expect: { timeout: 8_000 },
  reporter: [["list"], ["json", { outputFile: process.env.REPORT_FILE || "results/report.json" }]],
  use: {
    baseURL: process.env.APP_URL || "http://localhost:5001",
    viewport: { width: 1280, height: 900 },
  },
});
