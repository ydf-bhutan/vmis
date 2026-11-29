# End-to-end tests

The auth smoke spec covers protected-page redirects and navigation to staff-assisted password recovery. Set `VMIS_E2E_EMAIL` and `VMIS_E2E_PASSWORD` for a verified synthetic account on the isolated deployment to exercise login and refresh-cookie persistence after a reload.

Use a disposable API/database and synthetic accounts. Set `NEXT_PUBLIC_API_BASE_URL` to that API's HTTPS origin **before** `pnpm build`, then run `pnpm test:e2e`. Playwright starts `pnpm start`; it never starts or resets the backend. Production-mode client requests require HTTPS. Supply a trusted local TLS proxy or an isolated HTTPS test deployment; do not weaken the application's HTTPS checks.

Alternatively set `VMIS_E2E_BASE_URL` to an already running isolated deployment. Install matching browsers with `pnpm exec playwright install --with-deps` on Linux CI (omit `--with-deps` on Windows). Run `pnpm test:e2e --project chromium` for a focused suite. Never point mutating journeys at production. Keep saved authentication state in ignored `tests/e2e/.auth/`, and do not persist access tokens in localStorage.

If Chrome or Edge is already installed, set `VMIS_E2E_CHROMIUM_CHANNEL=chrome`
or `msedge` to use it for the `chromium` project. Unset the variable to use the
Playwright-managed browser. See the [local verification record](../../../docs/verification/README.md)
for the guarded disposable API/database and synthetic-account setup. That local
development HTTP run does not establish production HTTPS cookie behavior.
Set `VMIS_E2E_VIDEO=off` when video capture is unnecessary; screenshots and failure
traces remain enabled, and the FFmpeg video dependency is then unnecessary.

Use role/label locators, independent contexts for actors, unique data per test, condition-based assertions, and real API responses for the workflow under test. Screenshots/traces may contain credentials or personal data: use synthetic data and restricted artifact retention. Empty suites fail rather than reporting a successful test run.
