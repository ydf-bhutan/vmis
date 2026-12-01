# Event type, skill, and occupation management

Routes: `/dashboard/event-types`, `/dashboard/skills`, and `/dashboard/occupations`, each with `/new` and `/{recordId}/edit`. All use shared catalog pages configured in `types/catalog.ts`, the shared authenticated API client, TanStack Query, Zod, and installed shadcn/Base UI components. Descriptions use a textarea and render as escaped text.

The API fetches one 10-row page per request, with 350 ms debounced search and server-side status filtering. Queries include the current account ID to isolate cached records between sessions. UUIDs are encoded in request paths. Permanent authorization/validation errors do not retry automatically. Writes invalidate only the affected catalog; error responses preserve form values, server-confirmed status, or the open delete confirmation.

Pages, sidebar entries and actions respect separate read/create/update/deactivate/delete permissions. Editing name/description never changes status. Permanent deletion requires an AlertDialog confirmation. UI permission checks supplement the backend's authorization checks.

## List controls

All Categories & Frameworks status controls use `components/catalog-status-filter.tsx`:
the ListFilter icon, **Status / Status: Active / Status: Inactive** trigger, and the same
Status / Active / Inactive options. Additional badge/geography facets stay
under **More filters**. Geography retains its `locations.read_inactive` permission
requirement for the All and Inactive choices.

Sorting is separate from filtering. Supported name columns use the shared shadcn
`SortableTableHead` / `TableSortButton` composition with ascending/descending
chevrons and `aria-sort`. Organization Types additionally supports its existing
sequence-number ordering. Checkbox selection and sorting are separate controls.
Management tables expose the sort control above their mobile card layout.

Server-paginated lists send sorting to the API before pagination; catalogs that
already load their full reference list sort that list before slicing the current
page. A sort change resets the page and bulk-selection scope. Description and
action columns are not presented as sortable.

See [server list controls](../../../server/docs/catalog-list-controls.md) for the
query parameters and the backwards-compatible qualification/location-type additions.

## Shared bulk actions

Categories & Frameworks lists reuse `components/catalog-bulk-actions.tsx` with installed shadcn checkboxes, dropdowns and AlertDialog. The dropdown sits beside Add and offers Delete, Deactivate and Reactivate where supported by the domain and current permissions. Qualifications and organization types support all three operations; their row menus also expose Edit/Delete. Location parent rules support Delete only. Geographic reactivation requires the separate `locations.<resource>.activate` permission; other catalogs use their existing status-management permission.

Qualifications and geographic forms reuse `components/catalog-editor-section.tsx` for the flat Skills/GNH-style editor: outlined Back, icon heading, plain fields and right-aligned actions. Delete stays in list/bulk menus and requires confirmation. Qualification deletion requires `qualifications.delete`; organization-type deletion requires `organizations.types.delete`, separate from the older manage permission. Existing profile, proposal and organization foreign keys reject deletion of referenced entries. Deletion locks the catalog record and commits its audit/outbox records in the same transaction. Revision `20261028_0048` installs both permissions and grants them only to ADMIN; fresh RBAC seeding contains the same defaults. See [delete API contracts](../../../server/docs/catalog-deletion.md).

Select-all covers the displayed page. Selection clears when the page, filters, country, view or account changes, without replacing focused search inputs. Refreshed records that disappear lose their selection. Deactivation skips inactive records; reactivation skips active records. All operations require confirmation and call the existing authenticated per-record APIs sequentially; they are not atomic bulk server transactions. The backend retains each record's authorization, dependency and transaction checks. Successful records leave the selection, failed/unprocessed records remain selected with individual errors, and retries process only those remaining. Authentication/authorization/rate-limit errors stop further writes; leaving the selection scope stops subsequent requests. The affected catalog is refreshed after the batch.

## Shared text limits

Human-readable names (including geographic local/official names) allow 255 characters; catalog descriptions allow 10,000. Frontend constants live in `lib/catalog-limits.ts`; backend request schemas/models use `app/shared/catalog_limits.py`. Description counters and name counters use `components/catalog-character-count.tsx`, below the field and aligned right. Codes, ISO identifiers and numeric fields keep their domain-specific validation. Migration `20261028_0047` widens name columns and aligns description CHECK constraints without truncating records; incompatible legacy descriptions or a downgrade to narrower limits are refused until oversized content is resolved.

Run `pnpm exec vitest run --project unit features/catalog-management/components/catalog-bulk-actions.unit.test.tsx` for selection, focus, permissions, confirmation, failure recovery and in-flight guards. With the frontend running, `node scripts/verify-catalog-bulk-actions.cjs` uses the project's Playwright dependency, installed Chrome (`CHROME_PATH` override), synthetic authentication/API responses, and `CATALOG_TEST_WEB` (default `http://localhost:3000`). It checks all catalog lists and location tabs at 320/768/1440 pixels, actual per-record requests, delete conflict/retry behavior, selection resets and permission visibility. Screenshots go to ignored `server/tmp/catalog-bulk-browser/`. No real backend or database is used by these checks.

Backend tables live in the separate `event_types`, `skills` and `occupations` domain packages, one model per table. A shared repository handles parameterized search, bounded pagination and allowlisted sorts. A shared service handles locking, transactions, duplicate races and foreign-key deletion conflicts. Migration `20261008_0018` creates event types/skills and grants all ten permissions to the existing ADMIN role; `20261008_0019` adds occupations and five further grants. The idempotent RBAC seeder contains the same grants for fresh setups.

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
