# Testing and validation

## Current test structure

Client unit tests are colocated using `*.unit.test.ts(x)`. Feature-integration tests live in `client/tests/integration/` using `*.integration.test.ts(x)`. [Vitest config](../client/vitest.config.mts) separates the projects; [shared setup](../client/tests/README.md) provides DOM assertions, fresh query clients, and strict MSW interception. [Playwright config](../client/playwright.config.ts) exclusively discovers `tests/e2e/**/*.spec.ts`; see [E2E prerequisites](../client/tests/e2e/README.md).

Server suites live under `tests/unit/<domain>/`, `tests/integration/<domain>/`, `concurrency/`, `migrations/`, `contracts/`, and `providers/`. [Backend test guide](../server/tests/README.md) documents fixture scope, safe configuration, commands, and execution limits. Shared fixture chains and fakes live in `tests/support/`. [Frontend auth integration](../client/tests/integration/auth/README.md) exercises forms, hooks and transport with MSW. [Backend auth integration](../server/tests/integration/auth/README.md) exercises HTTP, dependencies, services and repositories against PostgreSQL. [Playwright E2E](../client/tests/e2e/README.md) covers authentication, volunteer profile editing, membership ownership, event participation and saved Vimo history with the real client and API.

CI runs backend unit and route-authorization contract tests, Ruff, mypy and scoped auth/authorization branch coverage. The `database` jobs each migrate and seed reference geography on their own disposable PostgreSQL 17 database, with Redis, and together run every integration, contract, migration, provider and concurrency suite. The "everything else" group picks up new integration folders by itself. Only live storage, Qdrant, the production Redis permissions and the optional Bruno converter checks are skipped. Client CI uses the frozen pnpm lockfile, dependency audit, lint, typecheck, Vitest coverage and a production build. The [Browser E2E workflow](../.github/workflows/e2e.yml) runs the browser journeys in Chromium with its own fresh PostgreSQL service and retains the HTML results. See the [E2E coverage matrix and local commands](../client/tests/e2e/README.md) for the covered user and staff workflows, other browser projects and provider boundaries.

## Existing verification layers

| Layer                         | Evidence / behaviour                                                                                                                           |
| ----------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------- |
| Client static and unit checks | TypeScript, ESLint, Prettier, Next build, Vitest/React Testing Library auth unit tests and scoped coverage                                     |
| Client contracts              | `client/scripts/verify-locations.cjs`, `verify-management.cjs` use Node assertions/API stubs; management has a browser mode                    |
| Client browser fixtures       | Checked-in scripts for Vimo, catalogs, badge rules, management, guests, registration, account/avatar, notifications, deletion and record pages |
| Backend unit/schema/adapter   | pytest/pytest-asyncio; authentication, validation, policy/config, Stubber/fake storage and management contracts                                |
| PostgreSQL/API integration    | ASGITransport with overridden sessions/storage, disposable DB transactions/savepoints                                                          |
| Concurrency                   | Independent sessions/commits for approval, upload, deletion and queue races; explicit cleanup                                                  |
| Optional external integration | Real private storage, SMTP/worker harnesses and live browser/API flows need guarded configuration                                              |

[Backend tests](../server/tests), [client scripts](../client/scripts), [pytest config](../server/pyproject.toml). Parameterization, suite selection and prerequisites affect collection; file/definition counts are not passed-test counts.

## Safe environment first

[conftest.py](../server/tests/conftest.py) now replaces inherited application settings with synthetic values and disables dotenv loading before test-module imports. `TEST_DATABASE_URL`, when supplied, must select a local asyncpg database named `vmis_test` or `vmis_test_<suffix>`, without query overrides. See the [environment guard](../server/tests/support/environment.py). Workers, SMTP and storage default off. New unit tests block network connections. Legacy provider tests require adaptation to explicit test-only settings; inherited production/provider credentials are never a fallback.

Review the selected tests/scripts before running. Do not activate real email/storage/workers merely for repository analysis. The full pytest suite includes a local TLS SMTP listener even without the live-storage opt-in; it is not strictly a no-I/O unit command.

## Commands and expected prerequisites

From `client/`:

```sh
pnpm typecheck
pnpm test:unit
pnpm test:integration
pnpm test:coverage
pnpm exec eslint <changed-files>
pnpm exec prettier --check <changed-files>
pnpm build
node scripts/verify-locations.cjs
node scripts/verify-management.cjs
node scripts/verify-assistant.cjs
```

The location and management commands above run contract/static checks by default; management's optional `--browser` mode adds a browser scenario with its own prerequisites. The Vimo script uses controlled account/API fixtures to verify chat, failure recovery, settings access and responsive layout; it does not contact a real model or live backend. It depends on ignored local Playwright installation at `server/tmp/registration-browser/node_modules/playwright` and Windows Chrome. Other scripts have their own paths/overrides; there is no universal portable browser-test setup declared by the package manifest.

For registration country-code scrolling, pagination and phone validation, run `node scripts/verify-registration-countries.cjs` from `client/` with a frontend dev server running. This script uses the project's Playwright dependency, installed Chrome and synthetic HTTP fixtures; it needs no backend. It checks scroll containment, search, manual/keyboard incremental pages, selection/focus, responsive popup bounds and country-specific validation/step blocking. Phone unit cases are in `features/registration/lib/phone.unit.test.ts`; backend schema tests are in `tests/unit/onboarding/test_registration_phones.py`, and HTTP/database checks are in `tests/integration/onboarding/test_registration_phones.py`. See [registration control conventions](../client/features/registration/README.md).

From `server/`, the unit suite is:

```sh
uv run pytest tests/unit -q
uv run pytest tests/unit --cov --cov-report=term-missing
```

For database integration tests, root [compose.test.yml](../compose.test.yml) provides disposable PostgreSQL and optional Redis/Mailpit. Set a guarded `TEST_DATABASE_URL`, then explicitly run `uv run python -m tests.support.migrate` from `server/` before `uv run pytest tests/integration`. HTTP/lifespan tests using mocked persistence can run without PostgreSQL via `uv run pytest tests/integration -m "not database"`. See the backend test guide for the full setup. No DB/provider services start merely from running unit tests.

For focused auth workflows after migration, run `uv run pytest tests/integration/auth -q`. The suite verifies login/lockout, identity, cookie-origin checks, refresh rotation/replay, logout, one-time account links, all-device password invalidation, safe audit/outbox records and atomic rollback on an injected audit FK failure. It uses sequential requests in one isolated session per case; it does not establish concurrent races or browser cookie enforcement.

A focused isolated selection is:

```sh
uv run pytest tests/unit/auth/test_auth_security.py tests/unit/files/test_file_validation.py tests/unit/files/test_object_storage.py -q
```

These files validate auth/schema/adapter behavior without a configured live object provider. The broader suite command is:

```sh
uv run pytest tests -q
```

It requires reviewing DB/external/local-listener prerequisites and skips; it is not evidence of full coverage when integrations skip. DB tests need current migrations, seed geography/reference data when required, and `TEST_DATABASE_URL`. Never run migration/fixture cleanup against the application database.

## Relevant suites by change

| Change                        | Existing evidence to extend                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                           |
| ----------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Auth/account                  | [auth security](../server/tests/unit/auth/test_auth_security.py), [account actions](../server/tests/unit/auth/test_account_actions.py), [account settings](../server/tests/integration/users/test_account_settings_integration.py)                                                                                                                                                                                                                                                                                                                                                                                    |
| Registration/onboarding/scope | [registration](../server/tests/integration/onboarding/test_registration_integration.py), [onboarding](../server/tests/integration/onboarding/test_onboarding_integration.py), [policy](../server/tests/unit/onboarding/test_onboarding_policies.py), [concurrency](../server/tests/concurrency/onboarding/test_onboarding_concurrency.py)                                                                                                                                                                                                                                                                             |
| Dashboard profile/area scope  | [dashboard registration](../server/tests/integration/users/test_dashboard_registration_integration.py)                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                |
| User deletion                 | [integration](../server/tests/integration/users/test_user_deletion_integration.py), [concurrency](../server/tests/concurrency/users/test_user_deletion_concurrency.py)                                                                                                                                                                                                                                                                                                                                                                                                                                                |
| Geography                     | [schema](../server/tests/unit/locations/test_location_schemas.py), [integration](../server/tests/integration/locations/test_locations_integration.py), [delete concurrency](../server/tests/concurrency/locations/test_location_deletion_concurrency.py)                                                                                                                                                                                                                                                                                                                                                              |
| Catalogs/RBAC                 | [catalog contracts](../server/tests/unit/catalogs/test_resource_management.py), [resource library unit](../server/tests/unit/resources/test_resources.py) and [integration](../server/tests/integration/resources/test_resources_integration.py), [role management](../server/tests/unit/roles/test_role_management.py), [permissions](../server/tests/contracts/permissions/test_permission_management.py), [named catalogs](../server/tests/integration/catalogs/test_event_skill_catalogs_integration.py), [registration catalogs](../server/tests/integration/catalogs/test_registration_catalogs_integration.py) |
| Recognition artwork           | [badge schemas](../server/tests/unit/badge_rules/test_badge_rules.py), [badge integration](../server/tests/integration/badge_rules/test_badge_rules_integration.py)                                                                                                                                                                                                                                                                                                                                                                                                                                                   |
| Files/email/notifications     | Files, object-storage, email, notification and concurrency files under [tests](../server/tests); read each fixture/opt-in before choosing                                                                                                                                                                                                                                                                                                                                                                                                                                                                             |

Frontend fixtures, backend mocked integration and real provider tests are distinct evidence. An HTTP 200 and no overflow do not prove API state transitions or hydration/error-free rendering.

## Harnesses requiring special care

- `test_storage_live.py` requires RUN_STORAGE_INTEGRATION_TESTS=true and a dedicated configured private integration prefix; it writes/deletes real objects.
- `scripts/prepare_location_test_db.py` creates a local validation DB and writes an ignored credential-bearing file.
- `scripts/verify_*_migrations.py` execute upgrade/downgrade/check operations; inspect target guards and current downgrade refusal conditions.
- `scripts/validate_merge_migrations.py` assumes the historical 0012 head and creates test databases/Git archives; not a current turnkey verifier; inspect its revision assumptions before use.
- `scripts/verify_notification_celery.py` uses isolated real API/worker/broker activity and synthetic data; not a read-only lint check.
- Live registration/management scripts need their isolated validation API and test database, unlike ordinary controlled browser fixtures.

## Reporting and documentation-only checks

Report command, environment layer, pass/fail/skip and important limits. Existing implementation reports remain dated historical claims. Do not say tests pass merely because files exist.

SDG tests now target the mounted shared catalog, the migration graph checks a single head without a stale revision pin, and onboarding contracts use checked-in Bruno requests. Some opt-in converter/live-collection harnesses still reference absent Postman exports. Unit CI does not establish live database/provider behavior. Report each selected suite separately and distinguish configured infrastructure from executed workflows.
