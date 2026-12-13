import { defineConfig } from "@playwright/test";
import { SITE as site } from "./site";

export default defineConfig({
  testDir: ".",
  testMatch: "*.spec.ts",
  // Cold boot downloads and starts Pyodide + numpy + pandas; give it room, but fail loudly.
  timeout: 300_000,
  expect: { timeout: 15_000 },
  retries: process.env.CI ? 1 : 0,
  workers: 1,
  reporter: process.env.CI ? [["list"], ["html", { open: "never" }]] : "list",
  use: {
    baseURL: site,
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
    acceptDownloads: true,
  },
  projects: [{ name: "chromium", use: { browserName: "chromium" } }],
  webServer: process.env.SITE_URL
    ? undefined
    : {
        command: "node ../scripts/serve-dist.mjs --dir ../dist --prefix /groupselect-app/ --port 4173",
        url: site,
        reuseExistingServer: !process.env.CI,
      },
});
