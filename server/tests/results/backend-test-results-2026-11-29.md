# Backend test results — 2026-11-29

## Database safety and configuration

The disposable PostgreSQL 16 cluster was created under `/private/tmp/vmis-test-pgdata`, listening only on `127.0.0.1:55432`. Only its `vmis_test` database was recreated. Schema setup used the guarded test migration helper, then seeded synthetic geography, permission catalog, system roles, and Organization types. No development or production database was accessed or modified.

Configure the backend test URL in the shell that runs tests:

```sh
export TEST_DATABASE_URL='postgresql+asyncpg://vmis_test:vmis_test@127.0.0.1:55432/vmis_test'
```

The test suite’s database safety guard remains in force. `.env` values were not inspected or changed.

## Run and result

Command:

```sh
uv run pytest tests -q \
  --ignore=tests/unit/assistant \
  --ignore=tests/integration/assistant \
  --cov --cov-report=term-missing \
  --junitxml=tests/results/junit-2026-11-29.xml
```

The two unfinished Agentic AI test trees were excluded. All other backend tests ran against the isolated test database.

**Result:** 2,430 passed, 7 skipped, 0 failed, 3 warnings, in 255.81 seconds.

Coverage is limited to the project-configured modules (`app/modules/auth` and `app/modules/permissions/services`):

| Measure | Covered | Total | Coverage |
|---|---:|---:|---:|
| Statements | 448 | 460 | 97.4% |
| Branches | 78 | 84 | 92.9% |
| Combined | — | — | 96.7% |

The 7 skips are optional native Bruno/Postman package or collection checks (4) and live RustFS integration checks requiring explicit opt-in (3). Warnings were one Starlette/AnyIO deprecation and two Alembic `path_separator` deprecations.

## Scenario coverage matrix

| Test area | Positive scenarios | Negative/security scenarios | Boundary and edge scenarios |
|---|---|---|---|
| Authentication unit | Active account with valid password-proof session; ordinary access token delegation | Missing, wrong, expired, inactive, deleted, or stale-version credentials; mismatched email/password state | Token intent fallback and verification state transitions ([verification session tests](../unit/auth/test_verification_session.py)) |
| API and contracts | Onboarding endpoints represented in the API collection | Contract checks reject missing route coverage or mismatched request definitions | Collection/OpenAPI route parity; 123 documented onboarding requests ([contract tests](../contracts/onboarding/test_onboarding_collections.py)) |
| Catalogs and persistence | Valid event skill and registration catalog workflows | Unauthorized mutations, duplicate values, FK-restricted deletion | 255-character names and 10,000-character descriptions accepted; one character over rejected; nullable and relationship cases ([catalog integration tests](../integration/catalogs/)) |
| Account and registration | Registration, dashboard, profile, and account-setting flows | Invalid role assignment, stale or unauthorized identity changes | Deleted identifier reuse, optional names, generated username availability, and geography linkage ([user integration tests](../integration/users/)) |
| Testimonials | Eligible enrolled volunteer submits; authorized reviewer workflow | Unauthenticated/unauthorized access, hidden out-of-scope records, invalid status changes | Reviewer eligibility revalidation, owner deletion, withdrawal, and merge graph behavior ([testimonial tests](../integration/testimonials/), [testimonial unit tests](../unit/testimonials/test_testimonials.py)) |
| Notifications, email, audit, locations | Valid notification delivery, audit recording, and geographic lookups | Invalid permission groups and disallowed location access | Coordinator-precedence email recipient scenario; geography hierarchy and invalid parent-child pairs ([integration tests](../integration/)) |
| Schema and database | Fresh guarded Alembic migration and PostgreSQL-backed functional flows | Constraint violations and invalid migration assumptions | Migration graph head/merge structure, deletion constraints, uniqueness and reuse behavior ([migration tests](../migrations/)) |

## Artifacts

- [JUnit test results](junit-2026-11-29.xml)
- [Statement and branch coverage JSON](coverage-2026-11-29.json)
