# Backend tests

All server tests are organized by execution boundary, then domain:

| Directory               | Purpose                                                                   | Infrastructure                                                             |
| ----------------------- | ------------------------------------------------------------------------- | -------------------------------------------------------------------------- |
| `unit/<domain>/`        | Schemas, policies, services and endpoint functions with mocked boundaries | None; outgoing socket connections are blocked                              |
| `integration/<domain>/` | HTTP/lifespan integration and database-backed workflows                   | Mocked boundaries or migrated disposable PostgreSQL, depending on the test |
| `concurrency/`          | Races with independent sessions and actual commits                        | Dedicated disposable database per run                                      |
| `migrations/`           | Graph validation and database upgrades                                    | Disposable database for execution                                          |
| `contracts/`            | OpenAPI/response/request compatibility                                    | Depends on the scenario                                                    |
| `providers/`            | Real object storage, SMTP and Redis/Celery adapters                       | Explicit test-only provider configuration                                  |
| `support/`              | Synthetic factories, fakes, environment guards and migration command      | Never import another test module for fixtures                              |

Tests under these directories receive the corresponding pytest marker automatically. Tests using the shared PostgreSQL fixtures, plus the database concurrency suite, also receive `database`. Prefer directory selection, e.g. `pytest tests/unit`. Async tests use pytest-asyncio strict mode and function-scoped loops. Keep engine, connection, and async fixture lifetimes aligned.

```text
tests/
  unit/{auth,users,roles,locations,catalogs,files,...}/
  integration/{auth,users,roles,locations,catalogs,files,...}/
  concurrency/{users,locations,catalogs,files,emails,onboarding}/
  contracts/{catalogs,permissions,files,onboarding}/
  migrations/
  providers/{emails,files}/
  support/
  conftest.py
```

For example, the former `tests/test_user_management.py` is now `tests/unit/users/test_user_management.py`. Mixed modules were split so real HTTP calls, isolated service tests, and request-contract checks are selected independently.

## Unit commands

From `server/`:

```sh
uv sync --locked
uv run pytest tests/unit -q
uv run pytest tests/unit --cov --cov-report=term-missing --cov-report=html
uv run pytest tests/unit/auth -q
uv run pytest tests/unit/users/test_user_management.py -q
uv run pytest tests/integration -m "not database" -q
uv run pytest tests/contracts tests/migrations -q
```

Coverage currently measures auth and permission services, including untested persistence boundaries; it is not whole-server coverage. CI runs all organized unit tests with branch coverage and uploads reports. No arbitrary coverage threshold is imposed on unrelated code.

`tests/unit/auth/` covers auth schemas, token/password security, login/refresh/logout, account-password setup, password changes, bearer identity, origin checks and endpoint response/cookie behavior. Endpoint-function tests bypass HTTP dependency injection and are explicitly unit tests. Real HTTP/database security verification belongs in integration.

## Safe configuration and integration setup

Root conftest disables dotenv loading and replaces inherited application settings with synthetic settings before test-module imports. Workers, email and storage default off. Unit tests use an unreachable synthetic DB URL unless an explicit guarded test target is supplied. A supplied `TEST_DATABASE_URL` must use asyncpg, a local host (`localhost`, `127.0.0.1`, `::1`, or Compose service `postgres`), and database `vmis_test` or `vmis_test_<suffix>`. URL query overrides are forbidden. Never use an application database for tests.

Start disposable PostgreSQL from repository root:

```sh
docker compose -f compose.test.yml up -d --wait postgres
```

Set the test target in the current shell (PowerShell example), then run from `server/`:

```powershell
$env:TEST_DATABASE_URL = "postgresql+asyncpg://vmis_test:vmis_test@127.0.0.1:55432/vmis_test"
uv run python -m tests.support.migrate
uv run pytest tests/integration -q
```

The migration command validates the target and ignores application dotenv/settings before upgrading. It never falls back to `DATABASE_URL`, never downgrades, and does not seed data. Integration fixtures require an already migrated schema and explicit synthetic prerequisite records. `db_session` contains ordinary service commits in an outer rollback/savepoint; `api_client` runs lifespan and overrides the database only, preserving actual auth checks. Missing infrastructure is a failure when these fixtures are requested.

Existing API/database suites now live in the integration domain folders. Shared fixture chains (`api`, `files_api`, `workflow`, `mail`, `deletion`) are registered in integration conftest; their implementations live in `support/`, and no test imports fixtures from another test module. These migrated database suites retain their explicit missing-database skips; inspect skip counts rather than treating them as passed. The newer `db_session`/`api_client` fixtures fail when requested without a target. [Auth database integration](integration/auth/README.md) covers real login, identity, refresh/logout, account links and password changes; run `uv run pytest tests/integration/auth -q` after migration. A separate CI job provisions PostgreSQL and runs that folder. The existing auth and catalog/RBAC HTTP smoke tests use mocked persistence and can run without PostgreSQL; `-m "not database"` selects them together with the mocked lifespan test.

PostgreSQL data in `compose.test.yml` is ephemeral. Stop those test services with `docker compose -f compose.test.yml down` from root. The optional `providers` profile supplies local Redis/Mailpit; provider credentials and test object storage need their own explicitly scoped fixtures.

The public read-cache integration suite uses migrated disposable PostgreSQL and the test Redis service on port 56379. Start Redis with `docker compose -f compose.test.yml --profile providers up -d redis`. Set `TEST_READ_CACHE_REDIS_URL=redis://127.0.0.1:56379/0` alongside the guarded `TEST_DATABASE_URL`, then run `uv run pytest tests/integration/cache` from `server/`. The tests use a unique Redis namespace. The unit suite uses mocked Redis and runs without either service.

For admission and password-abuse coverage, set `TEST_RATE_LIMIT_REDIS_URL=redis://127.0.0.1:56379/0` and use the same migrated PostgreSQL target. Run `uv run pytest tests/unit/auth tests/integration/auth tests/providers/test_rate_limit_redis.py`. The suite checks two Redis pools, refill/expiry, cost and identity admission, recovery mail and token side effects, notification leases, and independent committed password transactions. The server auth integration CI job runs the Redis-backed tests and validates production Compose interpolation. To exercise the production ACL test, start only the production Compose Redis service in a separate disposable project with dummy secrets and a temporary loopback binding to port 56380. Pass `TEST_RATE_LIMIT_ACL_SHARED_URL` and `TEST_RATE_LIMIT_ACL_URL` for that instance's default and limiter users. Remove the disposable port binding and volume at the end.

## Broader suites and execution limits

Run `uv run pytest tests --collect-only -q` to inspect all suites, or `uv run pytest tests` after reviewing infrastructure prerequisites. The local TLS SMTP test in `providers/emails` runs a real loopback listener. Live storage remains explicitly opt-in and must use test-only settings; provider tests cannot implicitly source credentials from `.env`.

The SDG tests now exercise the shared catalog implementation mounted by the API, with database-owned numbering and forbidden client identity/status fields. The migration graph assertion checks one head without pinning an obsolete revision, and the onboarding contract checks the checked-in Bruno inventory. Optional converter/live-collection harnesses still reference absent Postman exports; those opt-in paths require adaptation and are not established by a run that skips them.

See [repository testing guide](../../docs/TESTING.md) and [database guide](../../docs/DATABASE.md).
