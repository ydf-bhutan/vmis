import { randomUUID } from "node:crypto"
import { fileURLToPath } from "node:url"

import { defineConfig, devices } from "@playwright/test"

const host = "127.0.0.1"
const clientPort = 53100
const apiPort = 53101
const baseURL = `http://${host}:${clientPort}`
const apiURL = `http://${host}:${apiPort}`
const projects = [
  { name: "chromium", use: { ...devices["Desktop Chrome"] } },
  { name: "firefox", use: { ...devices["Desktop Firefox"] } },
  { name: "webkit", use: { ...devices["Desktop Safari"] } },
  { name: "mobile-chromium", use: { ...devices["Pixel 7"] } },
]

// Config is also loaded by the workers. Share synthetic fixture values across them.
process.env.VMIS_E2E_RUN_ID ??= randomUUID().replaceAll("-", "").slice(0, 12)
process.env.VMIS_E2E_FIXTURE_PASSWORD ??= randomUUID()
process.env.VMIS_E2E_SIGNING_KEY ??= `${randomUUID()}${randomUUID()}`
process.env.VMIS_E2E_API_URL = apiURL

export default defineConfig({
  testDir: "./tests/e2e",
  testMatch: "**/*.spec.ts",
  forbidOnly: !!process.env.CI,
  fullyParallel: false,
  workers: 1,
  retries: 0,
  timeout: 90_000,
  expect: { timeout: 15_000 },
  globalTimeout: 15 * 60_000,
  outputDir: "test-results/playwright",
  reporter: [
    ["list"],
    ["html", { open: "never" }],
    // Show failed tests in the GitHub run summary.
    ...(process.env.GITHUB_ACTIONS ? [["github"] as const] : []),
  ],
  use: {
    baseURL,
    actionTimeout: 15_000,
    // Traces and recordings can capture passwords, tokens and cookies.
    trace: "off",
    screenshot: "off",
    video: "off",
  },
  projects,
  webServer: [
    {
      name: "VMIS E2E API",
      command: `uv run --no-sync python -m tests.support.browser --port ${apiPort}`,
      cwd: fileURLToPath(new URL("../server/", import.meta.url)),
      url: `${apiURL}/health/ready`,
      env: {
        VMIS_E2E_CLIENT_ORIGIN: baseURL,
        VMIS_E2E_PROJECTS: projects.map(({ name }) => name).join(","),
      },
      reuseExistingServer: false,
      timeout: 120_000,
    },
    {
      name: "VMIS E2E client",
      command: `pnpm dev --hostname ${host} --port ${clientPort}`,
      url: `${baseURL}/login`,
      env: {
        NODE_ENV: "development",
        VMIS_E2E_NEXT: "1",
        NEXT_PUBLIC_API_BASE_URL: apiURL,
        NEXT_PUBLIC_TURNSTILE_SITE_KEY: "",
        NEXT_TELEMETRY_DISABLED: "1",
      },
      reuseExistingServer: false,
      timeout: 120_000,
    },
  ],
})
