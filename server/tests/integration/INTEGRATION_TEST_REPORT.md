# VMIS Server Integration Testing Report

**Report date:** 2026-11-29
**Test status:** Two repeat runs of the integration suite passed against a freshly migrated and seeded disposable PostgreSQL database: 516 passed, 3 skipped, 0 failed on each run. The unfinished assistant integration tests were excluded. This is evidence for the exercised configuration, not proof that every production integration or provider has been exercised.

## Latest investigation and repeatability run (2026-11-29)

The reported failing run (241 passed, 2 failed, 273 errors, 3 skipped) used a database that did not have the required Bhutan reference geography seeded and contained a stale `VILLAGE` location type. The 273 setup errors shared the same cause: `tests/support/onboarding.py` looks up the seeded `BT` / `Thimphu` record and dereferences it; without the geography seed, that lookup returned `None`. The `CHIWOG` lookup failure had the same missing-baseline cause. The normalization test then collided with the stale `VILLAGE` type under `uq_location_types_country_code`.

The `api` fixture in `tests/support/geography.py` puts each test in an outer database transaction, configures the session to use savepoints, and rolls the outer transaction back at teardown. The normalization test’s call to the seeder uses that same session; its commit remains inside the outer transaction. Repeating the suite against the same database produced the same passing result, confirming that the test-created legacy village does not leak between runs. The database was recreated using only the repository’s disposable Compose PostgreSQL service, migrated with the guarded `tests.support.migrate` command, and seeded with its `--seed-geography` option. No test, assertion, application code, or database constraint was changed.

Both runs excluded `tests/integration/assistant`, the unfinished assistant test tree. Each run reported **516 passed, 3 skipped, 0 failed** (one Starlette/AnyIO deprecation warning). JUnit artifacts:

- [First repeatability run](../results/integration-run-1.xml)
- [Second repeatability run](../results/integration-run-2.xml)

Exact reproduction commands from the repository root (the Compose service uses temporary storage):

```sh
docker compose -f compose.test.yml down
docker compose -f compose.test.yml up -d --wait postgres
cd server
export TEST_DATABASE_URL='postgresql+asyncpg://vmis_test:vmis_test@127.0.0.1:55432/vmis_test'
uv run python -m tests.support.migrate --seed-geography
uv run pytest tests/integration -q --ignore=tests/integration/assistant --junitxml=tests/results/integration-run-1.xml
uv run pytest tests/integration -q --ignore=tests/integration/assistant --junitxml=tests/results/integration-run-2.xml
```

`tests.support.migrate --seed-geography` validates the explicit local test URL, migrates it to Alembic head, and invokes the Bhutan seeder. It does not fall back to `DATABASE_URL`. Integration workflow fixtures seed the permission catalog, system roles, and Organization / Institution types in their own test transactions.

## Skips and limits

The same three optional collection tests were skipped in both runs:

- File Bruno requests require installed Bruno converter / Chai packages.
- Onboarding Bruno requests require Bruno packages.
- The location Postman request test requires a collection that is not present in this checkout.

The suite uses test doubles for selected external boundaries, including storage and email; these results do not establish behavior against production providers.
