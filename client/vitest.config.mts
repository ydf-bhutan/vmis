import react from "@vitejs/plugin-react"
import { defineConfig } from "vitest/config"

export default defineConfig({
  plugins: [react()],
  resolve: { tsconfigPaths: true },
  test: {
    environment: "jsdom",
    environmentOptions: { jsdom: { url: "https://client.vmis.test/" } },
    setupFiles: ["./tests/setup.ts"],
    // Multi-step form tests can pass the 5 s default on shared CI runners.
    testTimeout: 20_000,
    clearMocks: true,
    restoreMocks: true,
    unstubEnvs: true,
    unstubGlobals: true,
    projects: [
      {
        test: {
          name: "unit",
          include: ["{features,lib,components}/**/*.unit.test.{ts,tsx}"],
        },
      },
      {
        test: {
          name: "integration",
          include: ["tests/integration/**/*.integration.test.{ts,tsx}"],
        },
      },
    ],
    coverage: {
      provider: "v8",
      reporter: ["text", "html", "lcov"],
      reportsDirectory: "./coverage",
      include: [
        "features/auth/**/*.{ts,tsx}",
        "lib/api/authenticated-request.ts",
      ],
      exclude: ["**/*.test.*", "**/types/**"],
    },
  },
})
