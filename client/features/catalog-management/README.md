# Event type, skill, and occupation management

Routes: `/dashboard/event-types`, `/dashboard/skills`, and `/dashboard/occupations`, each with `/new` and `/{recordId}/edit`. All use shared catalog pages configured in `types/catalog.ts`, the shared authenticated API client, TanStack Query, Zod, and installed shadcn/Base UI components. Descriptions use a textarea and render as escaped text.

The API fetches one 10-row page per request, with 350 ms debounced search and server-side status filtering. Queries include the current account ID to isolate cached records between sessions. UUIDs are encoded in request paths. Permanent authorization/validation errors do not retry automatically. Writes invalidate only the affected catalog; error responses preserve form values, server-confirmed status, or the open delete confirmation.

Pages, sidebar entries and actions respect separate read/create/update/deactivate/delete permissions. Editing name/description never changes status. Permanent deletion requires an AlertDialog confirmation. UI permission checks supplement the backend's authorization checks.

Backend tables live in the existing resources module, one model per table. A shared repository handles parameterized search, bounded pagination and allowlisted sorts. A shared service handles locking, transactions, duplicate races and foreign-key deletion conflicts. Migration `20261008_0018` creates event types/skills and grants all ten permissions to the existing ADMIN role; `20261008_0019` adds occupations and five further grants. The idempotent RBAC seeder contains the same grants for fresh setups.

See the full API contracts and executable Bruno requests in [Event Types](../../../server/vmis-api-docs/event%20types/README.md), [Skills](../../../server/vmis-api-docs/skills/README.md), and [Occupations](../../../server/vmis-api-docs/occupations/README.md). These documents explain the deliberate draft-ERD differences and profile relationship boundaries.

## Verification

Frontend: `pnpm typecheck`, focused ESLint/Prettier, and `pnpm build`.

Backend, from `server/` with `TEST_DATABASE_URL` pointing to a migrated disposable PostgreSQL test database:

```powershell
.venv\Scripts\python.exe -m pytest tests/test_event_skill_catalogs.py tests/test_event_skill_catalogs_integration.py tests/test_resource_management.py -q
```

The integration tests cover all three catalogs' CRUD, validation, search/pagination/filtering, every action's 401/403 responses, update/status permission separation, concurrent duplicate creation, and deletion restricted by a fixture foreign key. Most integration tests roll back an outer transaction; the concurrency test commits its UUID-named test record and removes it in `finally`.

For an occupation migration round trip, set process-local `DATABASE_URL` to an empty, disposable local test/validation database and run `python -m scripts.verify_occupation_migration`. The earlier event/skill migration can be checked with `python -m scripts.verify_event_skill_migration` on a separate database at revision `20261008_0018`. Both scripts reject populated catalogs, non-test database names, and unrelated later migrations before downgrade. Never use the application database for these checks.

Browser: `node scripts/verify-event-skill-catalogs.cjs`, with an existing local Playwright installation at `server/tmp/registration-browser/node_modules` and Chrome installed. `CATALOG_TEST_WEB` can select a local frontend origin. The script uses controlled API fixtures and synthetic authentication, checks all three catalogs' list/new/edit pages at 320/768/1440 pixels, pagination, filters, textarea payloads, failed save/status/delete recovery, successful edits/deletion, and read-only access. It reports uncaught/hydration errors and writes screenshots to ignored `server/tmp/event-skill-browser/`. Browser fixtures and real PostgreSQL/API integration checks are separate validation layers.
