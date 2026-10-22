# End-to-end tests

Place Playwright journeys in `*.spec.ts` here. This folder currently contains infrastructure only; no E2E coverage is claimed. Put browser fixtures in `fixtures/` and reusable helpers in `support/` when needed.

Use a disposable API/database and synthetic accounts. Set `NEXT_PUBLIC_API_BASE_URL` to that API's HTTPS origin **before** `pnpm build`, then run `pnpm test:e2e`. Playwright starts `pnpm start`; it never starts or resets the backend. Production-mode client requests require HTTPS. Supply a trusted local TLS proxy or an isolated HTTPS test deployment; do not weaken the application's HTTPS checks.

Alternatively set `VMIS_E2E_BASE_URL` to an already running isolated deployment. Install matching browsers with `pnpm exec playwright install --with-deps` on Linux CI (omit `--with-deps` on Windows). Run `pnpm test:e2e --project chromium` for a focused suite. Never point mutating journeys at production. Keep saved authentication state in ignored `tests/e2e/.auth/`, and do not persist access tokens in localStorage.

Use role/label locators, independent contexts for actors, unique data per test, condition-based assertions, and real API responses for the workflow under test. Screenshots/traces may contain credentials or personal data: use synthetic data and restricted artifact retention. Empty suites fail rather than reporting a successful test run.
