# VMIS Server Unit Testing Report

**Report date:** 2026-10-23  
**Test status:** The current unit suite passes, but unit testing is **not complete**. The requested goal of 100% statement and branch coverage has not been reached.

## What unit testing means

Unit testing checks a small piece of code—such as a function, schema rule, or service workflow—in isolation. A test supplies known inputs, runs that code, and checks its result or expected error. Database, file-storage, email, and other external boundaries are commonly replaced with mocks or fakes so the test can focus on the unit's behavior.

Passing unit tests show that the tested cases work under their test conditions. They do not prove that every possible input works or that the whole application works end to end.

## Tools and method used

- **pytest** discovers and runs the Python tests.
- **pytest-asyncio** runs asynchronous tests; the project is configured for strict async mode and function-scoped test loops.
- **pytest-cov / coverage.py** measures statement and branch coverage.
- **`unittest.mock` (`Mock`, `AsyncMock`)** replaces database calls and other boundaries in isolated tests.
- **Ruff** checks Python test code and formatting.

Tests are organized under `tests/unit/<domain>/`. They check both successful behavior and failure cases, including validation errors, authorization and scope rules, invalid state transitions, and rollback behavior. The unit test environment uses synthetic settings and isolates external services; this run did not use a live database, storage provider, or email provider.

## What was run and results

The latest full unit-suite run was executed from `server/` on Python 3.12.14:

```powershell
uv run pytest tests/unit -q --cov=app.modules --cov-report=term --cov-report=json:server_unit_coverage.json
```

**Result: 625 tests passed.** There are 49 `test_*.py` files across 17 unit-test domain folders.

Coverage measured by that run for `app.modules`:

| Measure | Result |
| --- | ---: |
| Combined statement and branch coverage | 58.80% (59% rounded) |
| Statements covered | 7,113 / 11,146 (63.82%) |
| Branches covered | 695 / 2,132 (32.60%) |
| Statements not covered | 4,033 |
| Branches not covered | 1,437 |

The command explicitly measures `app.modules`; these percentages are not a coverage claim for every file in the server repository.

## Areas represented in the unit suite

The 17 folders are `announcements`, `auth`, `badge_rules`, `catalogs`, `coordinators`, `emails`, `events`, `files`, `locations`, `notifications`, `onboarding`, `permissions`, `resources`, `roles`, `testimonials`, `users`, and `volunteers`.

Recent focused tests added coverage for volunteer consent workflows, coordinator scope over managed users, and volunteer profile updates. In the latest coverage run, the following service modules had 100% statement and branch coverage:

- Coordinator application and assignment services.
- Organization registration service.
- Permission authorization service.
- Testimonial service.
- User identity and managed-user scope services.
- Volunteer eligibility and profile services.

Other existing tests cover authentication and password rules, onboarding policies and registration, catalog rules, event workflows, announcements, and other domain behavior. Folder presence means tests exist for that domain; it does not mean every module in it is fully covered.

## Why the tests are useful

These tests provide quick feedback on business rules and failure handling without requiring a running database or external provider. They help catch regressions in authorization, workflow transitions, input validation, and service behavior while keeping those tests repeatable and isolated.

## What remains and why

The suite does not meet 100% statement or branch coverage: **36.18% of measured statements and 67.40% of measured branches remain uncovered**. The current suite has stronger coverage in some policy and service modules, while some large services, routers, repositories, and provider-facing paths have few or no unit tests.

Examples from the latest report include:

- Email logging, quota, and worker services: 0% combined coverage.
- Notification cleanup, dispatch, and publisher services: 0% combined coverage.
- File cleanup service: 0% combined coverage.
- SDG service package: 0% combined coverage.
- Event service: 37% combined coverage.
- Several user, organization, location, file, and volunteer services have substantial uncovered code.

These gaps remain because earlier test work concentrated on existing tests and selected high-priority rules, while the server contains many separate paths and conditional branches. Covering the remaining code requires additional focused tests for success, rejection, edge, and error paths. Database transaction behavior, concurrency races, and real provider behavior also need their appropriate integration or provider tests; mocks in a unit test do not verify those external systems.

Some uncovered files may be legacy or unused paths. Before adding tests solely to raise a metric, confirm that each path is part of the active application. If the goal is literally 100% across all of `app.modules`, active and legacy code must both be accounted for in the measurement scope.

## Commands used

Full unit suite with statement and branch coverage:

```powershell
uv run pytest tests/unit -q --cov=app.modules --cov-report=term --cov-report=json:server_unit_coverage.json
```

Focused branch-coverage checks used to bring individual service modules to 100%:

```powershell
uv run pytest tests/unit/users/test_management_scope.py -q --cov=app.modules.users.services.management_scope --cov-branch --cov-report=term-missing
uv run pytest tests/unit/volunteers/test_profile_service.py -q --cov=app.modules.volunteers.services.profiles --cov-branch --cov-report=term-missing
```

Ruff checks on the unit-test tree:

```powershell
uv run ruff check tests/unit
uv run ruff format --check tests/unit
```

The Ruff checks passed; 53 files were reported formatted at the latest check.

## Conclusion

The latest unit run is green at 625 passing cases, and several important service modules have complete statement and branch coverage. **The server's unit testing is not finished, and overall coverage is not 100%.** This report records the current measured status rather than claiming completion.
