# Browser end-to-end tests

Playwright starts the Next.js client on `127.0.0.1:53100` and the normal FastAPI application on `127.0.0.1:53101`. The API launcher requires PostgreSQL on `127.0.0.1` and an empty database named `vmis_test_e2e` or `vmis_test_e2e_<suffix>`. It upgrades the database with Alembic and provisions synthetic accounts and records for each browser project. Both application ports must be free. The runner supplies the browser and API origins and the synthetic login credentials.

The suite uses the real frontend, API authorization and database. Loopback HTTP uses the application's development configuration. External email, Turnstile, storage and notification delivery are disabled for these scenarios. Traces, video and screenshots are disabled because browser artifacts can contain session credentials.

## Run locally

Install client dependencies with `pnpm install --frozen-lockfile` in `client/` and server dependencies with `uv sync --locked` in `server/`. From `client/`, install Chromium with `pnpm exec playwright install chromium`. On Linux, use `pnpm exec playwright install --with-deps chromium` if system browser libraries are missing. From `server/`, run `uv run python -m playwright install chromium` so the API can render the shortlist PDF with its pinned browser version.

Start disposable PostgreSQL from the repository root. This uses the existing test Compose file with its own project name. Port `55432` must be free.

```sh
docker compose -f compose.test.yml -p vmis-browser-tests up -d --wait postgres
docker compose -f compose.test.yml -p vmis-browser-tests exec -T postgres createdb -U vmis_test vmis_test_e2e
```

From `client/`, set the connection for the disposable database and run the same project as CI. In PowerShell:

```powershell
$env:TEST_DATABASE_URL = 'postgresql+asyncpg://vmis_test:vmis_test@127.0.0.1:55432/vmis_test_e2e'
pnpm test:e2e --project chromium
```

In Bash:

```bash
export TEST_DATABASE_URL='postgresql+asyncpg://vmis_test:vmis_test@127.0.0.1:55432/vmis_test_e2e'
pnpm test:e2e --project chromium
```

After the run, remove the disposable PostgreSQL service from the repository root. Repeat the setup commands for each new run. You can also supply an empty `vmis_test_e2e` database on a dedicated local PostgreSQL instance and dispose of it after the run.

```sh
docker compose -f compose.test.yml -p vmis-browser-tests down
```

For a cross-browser run, install Chromium, Firefox and WebKit with `pnpm exec playwright install` and run `pnpm test:e2e` against a fresh database. The configured projects are desktop Chromium, Firefox, WebKit and mobile Chromium. To run a single spec, use `pnpm test:e2e events.spec.ts --project=chromium`. `pnpm test:e2e --list` discovers the tests without starting the stack. Use `pnpm exec playwright show-report` to inspect results and durations. Source coverage percentages come from the separate Vitest and pytest suites described in [Testing and validation](../../../docs/TESTING.md).

## Coverage

| Workflow | Browser and API checks |
| --- | --- |
| Account and signup | Guest redirect, recovery navigation, login, refresh, email challenge, password replacement, second session invalidation, and logout |
| Profile and evidence | A contact change survives reload. Staff approval projects a submitted skill onto the volunteer profile |
| Organizations / Institutions | Membership approval, audit export, owner departure and history, denial of another account's leave request |
| Onboarding review | Guardian consent clears the minor's eligibility blocker. Coordinator approval grants a role and assignment together |
| Events and recognition | A draft becomes visible after publication. Eligible volunteers can join and withdraw. Roster access is restricted. Verified attendance can earn a badge certificate. A scoped coordinator requests event certificates and an administrator approves issuance. The volunteer downloads both PDFs and publicly verifies the event certificate |
| Feedback | A dashboard rating carries into the full form, survives a failed submission, and reaches staff views and exports. A second journey covers one invitation across tabs, account-scoped snoozing, and direct rating submission |
| Permissions | Each built-in role sees an exact menu and is refused on typed addresses. Four custom roles with one permission each finish their task and nothing else. Removing a permission from a role takes the feature away from a signed-in person |
| Administrative workflows | Staff create a catalog skill and a custom permission role. Staff can download the event report CSV |
| Email Settings | Staff see a failed email with the person and reason in plain words and retry it with the keyboard. The page fits a phone, a test is refused while email is off, and other accounts cannot open it |
| Communications | Private inbox and persistent read state, an announcement becomes available to its audience, and a moderated testimonial exposes only its public fields |
| Resource Library | Staff publish a public resource. A guest can open the public route and cannot access the management endpoint |
| Volunteer selection | Staff preview and save an automatic selection, download its PDF, and confirm an ordinary volunteer is denied access |
| Vimo | The owner opens and deletes a saved conversation. Another signed-in account cannot read its turns. The test uses a seeded reply |

The [Browser E2E workflow](../../../.github/workflows/e2e.yml) runs Chromium on pull requests and branch pushes that change the client, server or workflow and saves the HTML report for seven days. Production builds run in [Client CI](../../../.github/workflows/client-ci.yml).

Email confirmation uses a synthetic per-run signing key. Consent, coordinator, and skill reviews start with submitted records and synthetic evidence metadata. Event publication starts with a draft created via the existing API. The suite issues a real signed certificate with an ephemeral key. SMTP delivery, actual object upload and scanning, authenticator enrollment, QR attendance, certificate PDF layout, geographic administration, and periodic reporting handoffs have separate integration or provider requirements. Vimo model replies and live providers are outside browser coverage.
