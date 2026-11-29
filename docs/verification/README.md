# VMIS local verification — 29 November 2026

Assignment owner: Wangchen Thinley. See the [report](../WANGCHEN_THINLEY_REPORT.md)
for testing, deployment, conclusion and future enhancements. Evidence applies to
baseline `165c9e38463c3c909f8204335ecb2d54df69b5fb` and this working tree.
Date is in Asia/Thimphu. Generated tool timestamps use the execution environment.

## Results

| Check | Result | Evidence |
| --- | --- | --- |
| Frontend unit | 269 passed, 50 files | `pnpm test:unit --reporter=dot`, 55.21 s |
| Frontend integration | 261 passed, 46 files; missing-handler warnings | `pnpm test:integration --reporter=dot`, 47.35 s |
| Backend unit | 1,122 passed | [JUnit](server-unit.xml), 71.01 s |
| Contract and migration assertions | 833 passed, 6 failed, 1 skipped | [JUnit](server-contracts.xml), 18.35 s |
| Frontend production build | Passed; generated 118 pages | `pnpm build` |
| Frontend typecheck | Passed after build regenerated stale route types | `pnpm typecheck` |
| Production Compose configuration | Passed with example values only | `docker compose --env-file deploy/coolify.env.example -f compose.production.yml config --quiet` |
| Disposable PostgreSQL migrations | Reached `20261125_0122` | Guarded migration helper; reference geography seeded |
| Browser E2E, installed Chrome | 3 passed, no skips | [JSON](browser-results.json), 21.7 s; real loopback API and PostgreSQL |
| Verification script lint/format | Passed | Ruff check and Ruff format check on both scripts |
| API/database workflows | Initial run: 283 passed, 3 failed, 2 skipped | [JUnit](server-workflows.xml), 532.76 s |
| Corrected registration tests | All 6 passed, including the 3 prior failures | [JUnit](server-phone-rerun.xml), 3.03 s |
| Local read-only load | 1,200 measured requests, zero errors | [Concurrency 1](load-c1.json), [10](load-c10.json), [25](load-c25.json) |

The original broad integration run was interrupted after setup errors and is not
a completed suite. A [diagnostic rerun](server-integration-diagnostic.xml) stopped
at the first missing-geography error; the selected workflow rerun uses seeded
geography. Missing browser/video runtimes also caused initial infrastructure-only
failures before browser checks could execute.

The three initial workflow failures asserted that the whole users table was
empty after rejecting an invalid phone number. This database already held
synthetic accounts. The corrected assertion compares before/after counts, so it
still verifies that invalid input creates no account. The affected six-case file
passes after correction; the entire 288-case workflow selection was not repeated.
Two workflow skips require opt-in Bruno converter/Chai packages.

The scripts/test file pass Ruff check and format check. Playwright configuration
passes targeted ESLint and Prettier checks. No full repository lint, coverage,
provider suite or full concurrency suite was run.

The six contract/migration failures are:

| Test | Finding |
| --- | --- |
| `test_onboarding_clients_cover_contract_and_use_empty_secrets` | Request collection entries do not all satisfy required documentation headings |
| `test_delete_permissions_are_seeded_for_admin_only` | Historical catalog permission assertions differ from current seed catalog |
| `test_delete_permission_is_not_granted_to_non_admin_roles` | Historical Organization / Institution permission assertion differs from current seed catalog |
| `test_testimonial_workflow_merges_with_feedback_and_assistant_history` | Test pins old head `20261113_0095`; actual head is newer |
| `test_delete_own_defaults_for_participants_and_admin` | Historical testimonial permissions/roles differ from current defaults |
| `test_withdrawal_defaults_are_owner_permissions_for_participant_roles` | Historical testimonial permissions/roles differ from current defaults |

Native Bruno converter validation is skipped without its explicit dependency
opt-in. No production readiness or whole-system coverage percentage is claimed.

## Reproduce static and isolated suites

From `client/`:

```powershell
pnpm test:unit --reporter=dot
pnpm test:integration --reporter=dot
pnpm build
pnpm typecheck
pnpm exec eslint playwright.config.ts
pnpm exec prettier --check playwright.config.ts
```

From `server/`:

```powershell
uv run pytest tests/unit -q --junitxml=../docs/verification/server-unit.xml
uv run pytest tests/contracts tests/migrations -q --junitxml=../docs/verification/server-contracts.xml
uv run ruff check scripts/serve_verification.py scripts/load_verification.py
uv run ruff format --check scripts/serve_verification.py scripts/load_verification.py
```

Backend unit tests block outgoing sockets. Test bootstrap replaces inherited
application settings and disables dotenv loading. The normal application `.env`
must never supply database/provider credentials to these commands.

## Reproduce API and cross-module workflows

From the repository root, start the disposable database:

```powershell
docker compose -f compose.test.yml up -d --wait postgres
```

From `server/` in the same test shell:

```powershell
$env:TEST_DATABASE_URL='postgresql+asyncpg://vmis_test:vmis_test@127.0.0.1:55432/vmis_test'
uv run python -m tests.support.migrate --seed-geography
uv run pytest tests/integration/auth tests/integration/events tests/integration/files tests/integration/onboarding -q --tb=short --maxfail=5 --junitxml=../docs/verification/server-workflows.xml
```

The helper rejects remote/non-test targets. Temporary test storage is separate
from application PostgreSQL. File workflows use injected storage. The selected
integration suites do not establish real SMTP, S3, ClamAV or model delivery.

## Reproduce browser verification

Finish database tests before starting browser/load checks. From `server/`, with
the same guarded `TEST_DATABASE_URL`, start the synthetic API:

```powershell
uv run python -m scripts.serve_verification
```

This loopback-only test entry point creates a basic `browser@example.com` account
using the synthetic password constant in `tests/support/auth.py`. It reconciles
test RBAC definitions and disables external email/storage/notifications. Do not
deploy this script or use its known synthetic password for any real account.

In another terminal, from `client/`:

```powershell
$env:NEXT_PUBLIC_API_BASE_URL='http://127.0.0.1:58000'
$env:NEXT_PUBLIC_TURNSTILE_SITE_KEY=''
pnpm dev --hostname 127.0.0.1 --port 53000
```

In a third terminal, from `client/`:

```powershell
$env:VMIS_E2E_BASE_URL='http://127.0.0.1:53000'
$env:VMIS_E2E_EMAIL='browser@example.com'
$env:VMIS_E2E_PASSWORD='synthetic-old-password-123'
$env:VMIS_E2E_CHROMIUM_CHANNEL='chrome'
$env:VMIS_E2E_VIDEO='off'
$env:PLAYWRIGHT_JSON_OUTPUT_FILE='../docs/verification/browser-results.json'
pnpm test:e2e --project chromium --workers 1 --reporter=json
```

Unset `VMIS_E2E_CHROMIUM_CHANNEL` to use a Playwright-managed Chromium after
`pnpm exec playwright install chromium`. Failure screenshots/traces are under
ignored `client/test-results/`; keep synthetic artifacts private if they contain
session information. The JSON evidence contains test results, not saved browser
storage state. Production-cookie verification requires HTTPS staging domains.

## Reproduce the local load baseline

Stop browser tests and other database test workloads first. Keep the synthetic
API running. From `server/`, run these bounded profiles sequentially:

```powershell
uv run python -m scripts.load_verification --concurrency 1 --requests 200 --output ../docs/verification/load-c1.json
uv run python -m scripts.load_verification --concurrency 10 --requests 200 --output ../docs/verification/load-c10.json
uv run python -m scripts.load_verification --concurrency 25 --requests 200 --output ../docs/verification/load-c25.json
```

Each profile measures 200 GET requests per endpoint, excluding five warm-ups.
The client uses Python's standard-library HTTP opener in a bounded thread pool;
connection setup is part of latency. The URL is fixed to loopback port 58000.
It never sends credentials or write requests. JSON includes response-status
counts, errors, throughput and p50/p95/p99. A malformed success envelope counts
as failure, and the process exits nonzero if a measured request fails.

A small synthetic database, local network, one API process and a closed-loop
client cannot establish production maximum throughput, simultaneous-user
capacity or an uptime commitment. Agree acceptance criteria and realistic data
volume before conducting staging stress/soak tests.

After collecting evidence, stop the API/frontend with Ctrl+C. From root:

```powershell
docker compose -f compose.test.yml down
```

This stops the explicitly named disposable stack; no application volumes are
targets. Do not run cleanup against `compose.production.yml`.
