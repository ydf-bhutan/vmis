import { defineConfig, devices } from "@playwright/test"

const externalBaseUrl = process.env.VMIS_E2E_BASE_URL
const localBaseUrl = "http://127.0.0.1:3000"
const chromiumChannel = process.env.VMIS_E2E_CHROMIUM_CHANNEL
if (chromiumChannel && !["chrome", "msedge"].includes(chromiumChannel)) {
  throw new Error("VMIS_E2E_CHROMIUM_CHANNEL must be chrome or msedge")
}

export default defineConfig({
  testDir: "./tests/e2e",
  testMatch: "**/*.spec.ts",
  forbidOnly: !!process.env.CI,
  fullyParallel: false,
  workers: process.env.CI ? 1 : undefined,
  retries: 0,
  timeout: 30_000,
  globalTimeout: 10 * 60_000,
  outputDir: "test-results/playwright",
  reporter: [["list"], ["html", { open: "never" }]],
  use: {
    baseURL: externalBaseUrl || localBaseUrl,
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
    video: process.env.VMIS_E2E_VIDEO === "off" ? "off" : "retain-on-failure",
  },
  projects: [
    {
      name: "chromium",
      use: { ...devices["Desktop Chrome"], channel: chromiumChannel },
    },
    { name: "firefox", use: { ...devices["Desktop Firefox"] } },
    { name: "webkit", use: { ...devices["Desktop Safari"] } },
    { name: "mobile-chromium", use: { ...devices["Pixel 7"] } },
  ],
  webServer: externalBaseUrl
    ? undefined
    : {
        command: "pnpm start --hostname 127.0.0.1 --port 3000",
        url: localBaseUrl,
        reuseExistingServer: false,
        timeout: 120_000,
      },
})
