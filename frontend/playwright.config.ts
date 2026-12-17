import { defineConfig, devices } from "@playwright/test";
export default defineConfig({
  testDir: "./tests/e2e",
  fullyParallel: false,
  workers: 1,
  retries: 0,
  reporter: [["list"], ["json", { outputFile: "test-results/results.json" }]],
  use: { baseURL: "http://localhost:3401", trace: "retain-on-failure" },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
  webServer: [
    {
      command: `"${process.env.MODELAXIS_TEST_PYTHON || "python"}" ../backend/tests/ui_server.py`,
      url: "http://127.0.0.1:8401/api/status",
      reuseExistingServer: false,
      timeout: 180000,
    },
    {
      command: "npm run build && npm run start -- --port 3401",
      url: "http://localhost:3401",
      env: {
        API_INTERNAL_URL: "http://127.0.0.1:8401",
        MODELAXIS_TEST_BUILD: "1",
      },
      reuseExistingServer: false,
      timeout: 180000,
    },
  ],
});
