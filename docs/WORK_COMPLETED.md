# VMIS testing and deployment work handover

**Prepared for:** Wangchen Thinley  
**Work date:** 29 November 2026, Asia/Thimphu  
**Branch:** `development`  
**Source baseline:** `165c9e38463c3c909f8204335ecb2d54df69b5fb`

This document records the work completed for the system integration testing,
system deployment, conclusion and future enhancements assignment. Local testing,
test infrastructure and documentation were completed as described below.
Production deployment and the live website link remain pending.

## 1. Project review

Reviewed the repository and scoped coding instructions, current implementation
status, architecture, testing guides, deployment guide, package scripts, CI
definitions and relevant test fixtures. Checked the branch and working-tree
status before making changes; the working tree was initially clean.

Confirmed that the project already contained:

- A Next.js/React frontend using shadcn/Base UI and TanStack Query.
- A FastAPI backend using SQLAlchemy, PostgreSQL and Alembic.
- Frontend Vitest and Playwright suites, backend pytest suites and CI definitions.
- A Vercel frontend configuration and a Coolify production Compose stack.
- Deployment instructions for PostgreSQL, Redis, workers, private storage,
  malware scanning, email, certificate exports and optional assistant services.

The deployment architecture and application features were existing project work.
The changes in this handover add verification, test support and documentation;
they do not claim authorship of those existing features or deployment files.

## 2. Testing performed

### 2.1 Results

| Check | Command or scope | Observed result |
| --- | --- | --- |
| Frontend unit | `pnpm test:unit --reporter=dot` | 269 passed across 50 files; 55.21 seconds |
| Frontend integration | `pnpm test:integration --reporter=dot` | 261 passed across 46 files; 47.35 seconds; missing-handler warnings retained |
| Backend unit | `uv run pytest tests/unit -q` | 1,122 passed; 71.01 seconds |
| Contract and migration assertions | `uv run pytest tests/contracts tests/migrations -q` | 833 passed, 6 failed, 1 skipped; 18.35 seconds |
| Selected API/database workflows | Auth, events, files and onboarding | 283 passed, 3 failed, 2 skipped; 532.76 seconds initially |
| Registration test rerun | `tests/integration/onboarding/test_registration_phones.py` | All 6 cases passed after correcting assertions; 3.03 seconds |
| Browser E2E | Existing auth suite in installed Chrome | 3 passed, no skips; 21.7 seconds |
| Frontend production build | `pnpm build` | Passed; generated 118 pages |
| Frontend typecheck | `pnpm typecheck` after build | Passed |
| Production Compose configuration | Validation with `deploy/coolify.env.example` | Passed; no production services started |
| Changed Python files | Ruff lint and format checks | Passed |
| Changed Playwright configuration | Targeted ESLint and Prettier checks | Passed |

The initial three workflow failures and the six-case rerun overlap. They must not
be added together as separate unique test counts. The complete workflow selection
was not repeated after the registration assertion correction.

### 2.2 Test database and integration setup

Started the repository's disposable PostgreSQL container with
`docker compose -f compose.test.yml up -d --wait postgres`. It used the test-only
database on loopback port 55432 with temporary storage.

Ran the guarded migration helper against an explicit `TEST_DATABASE_URL`.
Migrations reached `20261125_0122`. The first broad integration run encountered
setup errors and was interrupted. A fail-fast diagnostic rerun identified missing
Thimphu reference geography. Loaded that prerequisite using
`uv run python -m tests.support.migrate --seed-geography`, then ran the selected
workflow suites.

The test bootstrap disabled application dotenv loading and substituted synthetic
settings. File integration tests used injected storage. These results do not
verify real storage, email, malware scanning or model-provider delivery.

### 2.3 Browser journeys

Ran the existing Playwright auth suite against a local development frontend on
port 53000 and the synthetic API on port 58000, backed by disposable PostgreSQL.
Verified:

1. Login page to password recovery and back to login.
2. Guest access to the protected dashboard redirects to login.
3. A synthetic account can log in, reach the dashboard and remain authenticated
   after reload through a successful refresh request.

Initial launches failed because Playwright's browser and video runtime were
missing. Attempted the managed Chromium download, stopped the incomplete large
download, and used installed Chrome. The separate FFmpeg/Winldd installation
completed. The final successful run disabled video recording and retained the
existing failure screenshot/trace settings.

Local HTTP and test-only cookie settings establish the functional journey.
Production HTTPS, secure cookies, same-site domains, other browser engines and
complete multi-role browser workflows still need separate verification.

### 2.4 Performance and load baseline

Created and ran a bounded HTTP benchmark against `/health/ready` and
`/api/v1/public/events?page=1&page_size=20`. Each row below contains 200 measured
requests, excluding five warm-up requests. Profiles ran at concurrency 1, 10 and
25, producing **1,200 measured requests with zero errors**.

| Endpoint | Concurrency | Requests/second | p50 ms | p95 ms | p99 ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| Readiness | 1 | 39.58 | 27.09 | 38.09 | 41.66 |
| Public events | 1 | 35.32 | 29.96 | 42.46 | 47.56 |
| Readiness | 10 | 189.48 | 40.92 | 127.21 | 168.72 |
| Public events | 10 | 173.60 | 35.17 | 170.66 | 254.41 |
| Readiness | 25 | 278.60 | 72.85 | 217.04 | 248.58 |
| Public events | 25 | 243.98 | 89.42 | 198.44 | 257.38 |

The script uses a closed-loop thread pool and nearest-rank percentiles. HTTP
connection setup is included. This short loopback baseline uses one API process
and a small synthetic dataset; it does not establish production capacity,
maximum simultaneous users, sustained-load behavior or a performance commitment.

## 3. Code and test changes

### 3.1 Synthetic verification server

Added [serve_verification.py](../server/scripts/serve_verification.py). It requires
an explicit guarded test database, substitutes synthetic settings, prepares a
synthetic basic account and runs the API on loopback port 58000. It configures the
test frontend origin and disables external email, storage and notifications.
This entry point is for verification only and must not be deployed.

### 3.2 Load-test runner

Added [load_verification.py](../server/scripts/load_verification.py). It sends
bounded, read-only requests to the fixed loopback API, validates success
envelopes, records throughput/latency/status/error counts and writes JSON
evidence. A measured request failure produces a nonzero exit code.

### 3.3 Playwright configuration

Updated [playwright.config.ts](../client/playwright.config.ts):

- `VMIS_E2E_CHROMIUM_CHANNEL=chrome` or `msedge` selects an installed browser
  for the Chromium project. Other nonempty values are rejected.
- Leaving the variable unset preserves the managed Chromium default.
- `VMIS_E2E_VIDEO=off` disables video when unnecessary; other values preserve
  recording on failure.

### 3.4 Registration test correction

Updated [test_registration_phones.py](../server/tests/integration/onboarding/test_registration_phones.py).
The three invalid-phone cases previously asserted that the entire users table
contained zero rows after rejection. That assumption failed when synthetic
accounts already existed. The tests now capture the count before the request and
assert it is unchanged afterward, alongside the existing HTTP 422 and phone-field
validation assertions. This preserves the intended check that invalid input
creates no account. All six tests in the affected file passed on rerun.

## 4. Documentation delivered

| File | Content added or corrected |
| --- | --- |
| [Assignment report](WANGCHEN_THINLEY_REPORT.md) | Every requested assignment section, verified outcomes, architecture diagram, hosting rationale, deployment procedure, limitations and future enhancements |
| [Verification record](verification/README.md) | Results, failures, exact reproduction commands, environment boundaries and cleanup instructions |
| [Root README](../README.md) | Report/evidence links, explicit pending live URL, corrected current feature and E2E/CI descriptions |
| [Documentation index](README.md) | Report and verification entry |
| [Testing guide](TESTING.md) | Evidence links, actual E2E scope and required geography seed |
| [Client test guide](../client/tests/README.md) | Replaced the outdated claim that E2E had configuration only |
| [E2E guide](../client/tests/e2e/README.md) | Installed-browser/video options and local verification link |
| [Backend test guide](../server/tests/README.md) | Geography seeding prerequisite and helper behavior |
| This handover | Record of actions, file changes, results and remaining work |

Consulted official Vercel, Coolify and PostgreSQL documentation to support the
hosting and backup discussion. Source links are retained in the assignment
report. The existing production Dockerfile, Compose file and Vercel deployment
configuration were validated or reviewed, not replaced.

## 5. Saved evidence

All evidence is under [docs/verification](verification/README.md):

| Artifact | Purpose |
| --- | --- |
| [server-unit.xml](verification/server-unit.xml) | Backend unit result |
| [server-contracts.xml](verification/server-contracts.xml) | Contract/migration passes, failures and skip |
| [server-integration-diagnostic.xml](verification/server-integration-diagnostic.xml) | Missing-geography setup failure |
| [server-workflows.xml](verification/server-workflows.xml) | Initial selected workflow result, including three assertion failures |
| [server-phone-rerun.xml](verification/server-phone-rerun.xml) | Successful corrected registration-file rerun |
| [browser-results.json](verification/browser-results.json) | Successful three-case browser run |
| [load-c1.json](verification/load-c1.json) | Concurrency-1 HTTP measurements |
| [load-c10.json](verification/load-c10.json) | Concurrency-10 HTTP measurements |
| [load-c25.json](verification/load-c25.json) | Concurrency-25 HTTP measurements |

Frontend Vitest/build/typecheck outcomes were recorded from command output in
the verification record; separate machine-readable frontend-suite artifacts were
not generated. Full coverage, full-repository lint, hosted CI execution and all
provider/concurrency suites were not run.

## 6. Findings still requiring action

Six contract/migration checks remain failed:

1. Onboarding request inventory entries do not all contain the required
   authorization, response and security documentation headings.
2. Catalog deletion default-grant assertions differ from the current catalog.
3. Organization / Institution deletion default-grant assertions differ from the
   current catalog.
4. A testimonial graph test pins historical head `20261113_0095`.
5. Testimonial owner-deletion assertions reference historical permissions/roles.
6. Testimonial withdrawal assertions reference historical permissions/roles.

These need reconciliation against current code and approved access policy.
Obsolete privileges should not be restored solely to satisfy an old assertion.
Frontend integration tests also emit missing MSW-handler warnings in several
fixtures. Three recorded converter checks are skipped across the contract and
selected workflow runs because their opt-in Bruno dependencies are absent.

## 7. Deployment status and next steps

Reviewed the existing Vercel/Coolify architecture, documented its rationale and
verified that the production Compose file parses with checked-in example values.
No production application, database, DNS record or provider resource was created.

Attempted a connected Vercel project lookup. It returned HTTP 403 because the
connection lacked the target team's access grant. Generated a single-use team
authorization link and presented it to the user. That link was time-limited;
authorization completion and a subsequent successful lookup were not verified.

To finish deployment:

1. Authorize the Vercel connection and identify the approved frontend project.
2. Provide/confirm the Coolify host/application, same-site frontend/API domains
   and DNS access.
3. Configure production secrets, private storage, SMTP, scanner, workers and any
   enabled certificate/assistant dependencies using the existing deployment guide.
4. Resolve the failed checks, rehearse database upgrades and verify backup restore.
5. Deploy and execute the documented post-deployment HTTPS and provider journeys.
6. Record the verified frontend URL, deployed commit and verification date in the
   assignment report and repository README.

The live website link is pending. Local test results do not establish a deployed
system or stakeholder acceptance.

## 8. Cleanup and repository state

Stopped the temporary API and frontend processes, then ran
`docker compose -f compose.test.yml down` to remove the disposable test container
and network. Removed the temporary failed browser command log. Restored the
Next.js-generated change to `client/AGENTS.md` so it is outside the final changes.

Reviewed the final diff and ran `git diff --check`; it passed. Changes remain in
the working tree for review. No commit or push was performed. Application `.env`
values were not read or copied, and application/production database contents were
not migrated or cleaned up.

For rerun commands and safe target setup, use the
[verification record](verification/README.md). For the assignment narrative and
release procedure, use the [report](WANGCHEN_THINLEY_REPORT.md) and existing
[deployment guide](DEPLOYMENT.md).
