# VMIS Server Integration Testing Report

**Report date:** 2026-10-23  
**Test status:** The current `tests/integration` suite passed in the recorded run. Three optional tests were skipped because their external collection tools or collection file were unavailable. This is a successful suite run, not proof that every production integration or provider has been exercised.

## What integration testing means

Integration testing checks whether multiple parts of the application work together across their boundaries. For this server, that includes HTTP routes, authentication and authorization, domain services, and database persistence. It complements unit tests, which exercise smaller pieces in isolation.

Passing integration tests show that the tested flows worked under the configured test environment. They do not prove that every production configuration, external provider, or possible workflow has been tested.

## Tools and method used

- **pytest** discovers and runs the integration tests.
- **FastAPI test clients / HTTPX** send requests through the application and check responses and lifecycle behavior.
- **PostgreSQL 17 in Docker Compose** provides an isolated database for database-backed integration flows.
- **Alembic**, through `tests.support.migrate`, prepares the disposable database schema.
- **SQLAlchemy async sessions** exercise database-backed behavior. Test fixtures provide controlled users and prerequisite records; transaction cleanup isolates test data.
- **Ruff** checks the changed integration tests and their formatting.

Tests are organized in `tests/integration/<domain>/`. The suite covers HTTP and application-lifespan behavior, database-backed domain workflows, authentication and authorization, and selected file, announcement, location, notification, catalog, onboarding, and user flows. Some external boundaries, such as object storage and email, use test doubles; this run does not establish behavior against live production providers.

## What was run and results

The full integration suite was run from `server/` against the disposable PostgreSQL database:

```bash
uv run pytest tests/integration -q
```

**Result: 285 passed, 3 skipped, 0 failed.** The run took about 10 minutes and emitted two dependency deprecation warnings related to the test client / AnyIO integration.

The three skips were:

- The file Bruno collection test, which requires the configured Bruno converter/Chai packages.
- The onboarding Bruno collection test, which also requires those packages.
- The location Postman collection test, because `postman/VMIS_Locations.postman_collection.json` is not present in this checkout.

The mocked-persistence subset was also run:

```bash
uv run pytest tests/integration -m "not database" -q
```

**Result: 10 passed, 278 deselected.** The deselected tests include database-marked integration tests and the optional collection tests.

Ruff validation passed for the three integration test files changed during this run:

## Test corrections made

The full run exposed three issues that were corrected before the passing run:

- The announcement validation test now attempts to publish a draft with an invalid title, matching the expected validation error.
- The resource attachment test uploads its file as the same admin user who attaches it, matching file ownership rules.
- The location test now skips with a clear reason if its optional Postman collection is absent.

## Database setup and safety

The full suite used the documented local test target:

```text
postgresql+asyncpg://vmis_test:vmis_test@127.0.0.1:55432/vmis_test
```

The test PostgreSQL service is disposable and uses temporary storage. The test service was stopped and removed after the run. The geography seeder was run with both `TEST_DATABASE_URL` and `DATABASE_URL` pointing at this local `vmis_test` target.

During setup, an initial seeder invocation used the application's configured `DATABASE_URL` and connected to the database named `vmis`. The seeder reported zero records created, updated, or deleted. This was caught before the suite run; subsequent seeding used the explicit disposable test URL. This setup incident is recorded here for completeness.

## Commands to reproduce from Git Bash

From the `server/` directory:

```bash
docker compose -f ../compose.test.yml up -d --wait postgres

export TEST_DATABASE_URL="postgresql+asyncpg://vmis_test:vmis_test@127.0.0.1:55432/vmis_test"
uv run python -m tests.support.migrate

# Seed the disposable test database for geography tests
export DATABASE_URL="$TEST_DATABASE_URL"
uv run python -m app.seeders.seed_bhutan_locations

uv run pytest tests/integration -q

# Stop and remove the disposable database container
docker compose -f ../compose.test.yml down
```

For the fast subset that does not require PostgreSQL:

```bash
uv run pytest tests/integration -m "not database" -q
```

## What remains

The current organized integration suite ran successfully, with the three skips described above. Installing/configuring the Bruno test packages and providing the missing Postman collection would allow those optional request-collection checks to run. Live object storage, production email delivery, and production infrastructure were not part of this run; they require separately scoped provider tests and test-only credentials/configuration.

## Conclusion

The server integration suite is green for the exercised configuration: **285 passed and 3 skipped**. The skipped cases are optional collection-based checks, and live external providers were not exercised. The result supports saying the current integration suite has been run successfully, while keeping those untested areas explicit.
