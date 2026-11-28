# VMIS Client Integration Testing Report

**Report date:** 2026-10-23  
**Test status:** The current client integration suite passes. The tested flows use controlled HTTP responses; live backend and browser journeys remain separate verification.

## What integration testing means

Client integration tests check how components, hooks, TanStack Query state, authentication, and HTTP requests work together. They verify user-visible results and request behavior across those boundaries. Passing tests establish the behavior of the tested scenarios under the configured test environment, rather than every possible client workflow.

## Tools and method used

- **Vitest** discovers `tests/integration/**/*.integration.test.{ts,tsx}` through its `integration` project.
- **React Testing Library and user-event** exercise rendered controls and user actions.
- **TanStack Query** runs with a fresh test QueryClient where queries, mutations, and cache refreshes matter.
- **MSW** supplies scenario-specific HTTP responses. Shared setup rejects unhandled requests and resets handlers between tests.
- **jsdom** supplies a browser-like environment for these tests.

The tests use synthetic account, event, file, notification, and directory data. They do not require a running FastAPI server, database, storage provider, or email service.

## What was run and results

From `client/`:

```bash
pnpm test:integration
```

**Result: 12 test files passed, 43 tests passed, 0 failed, 0 skipped.** The run took about 18 seconds. The existing four auth files accounted for 19 passing tests; eight new files added 24 tests.

ESLint and Prettier checks passed for the eight new test files. The separate `pnpm typecheck` command still fails on three errors outside these tests: a generated `.next/types/validator.ts` reference to the missing `app/dashboard/users/[userId]/edit/page.js`, and `MoreVertical` imports in the announcements and resources pages that the installed `lucide-react` does not export. The integration test result does not clear those errors.

## Areas covered

| Area                      | Tested behavior                                                                                                                                         |
| ------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Authentication (existing) | Login and rejected login; session restore, expiry, shared refresh, gates, and logout; account-link password setup; password change.                     |
| Permission access         | Current identity grants or denies a gate; recovery after identity loading fails.                                                                        |
| Registration              | Account creation, sign-in, identity and onboarding requests; owner change blocks a write; public directory pagination and retry.                        |
| Document upload           | Signed single upload keeps the bearer token off storage requests; transfer failure prevents completion; multipart chunks and ETags complete the upload. |
| Events                    | Registration refreshes the opportunity, audience rules restrict registration, saved view shows a saved item, and an API failure can be retried.         |
| Notifications             | Inbox content and safe action handling, mark-read refresh, cursor pagination, unread filter, retry, and channel preference update.                      |
| User management           | Paged listing and search, status update and refreshed state, and list retry.                                                                            |
| Resource library          | Identity-scoped listing and filters, draft publication with current server data, and archived-item update restriction.                                  |

The new tests exercise the real client feature hooks, components, API modules, and transport where applicable. MSW replaces external HTTP responses. No application code was changed for this work.

## Limits and remaining verification

MSW verifies the client's behavior against the response fixtures in these tests. It does not establish that the fixtures match a running FastAPI deployment or that database, cookies, browser navigation, object storage, and email work end to end. The client has additional features and branches outside this suite. Real browser journeys and live API compatibility require separate end-to-end or contract checks with isolated test services.

## Commands to reproduce

From `client/`, after `pnpm install --frozen-lockfile`:

```bash
pnpm test:integration
```

For a screenshot, capture the completed command output showing **12 passed** test files and **43 passed** tests. Use the totals from your own run if the suite changes.

## Conclusion

The current client integration suite passes **43 cases across 12 files**, including 24 new cases covering the main auth-adjacent, registration, upload, event, notification, user-management, and resource workflows. Its results apply to the tested client boundaries with synthetic HTTP responses.
