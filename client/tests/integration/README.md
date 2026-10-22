# Integration tests

Place feature integration suites here, grouped by feature, for example `auth/login.integration.test.tsx`. Vitest discovers `tests/integration/**/*.integration.test.{ts,tsx}` through `pnpm test:integration`.

Exercise components, query hooks and the HTTP transport together. Use `renderWithProviders` from `@/tests/render`, and register scenario-specific MSW handlers with `server.use(...)` from `@/tests/mocks/server`. Shared setup rejects unhandled HTTP requests and resets handlers between cases. Use synthetic data without a running backend.

Cover user-visible outcomes across these boundaries, including validation, API failures and cache updates. Keep isolated unit tests beside their source and real browser journeys in [../e2e/](../e2e/README.md).

The [auth suite](auth/README.md) covers login, session restoration/expiry, auth and guest gates, logout, account-link password setup and the account security password form. HTTP uses MSW; no backend is required. These tests do not establish browser cookie behavior or live backend compatibility; those boundaries belong in E2E. Empty selections fail rather than reporting passed tests.
