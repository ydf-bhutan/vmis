# VMIS management frontend

## Empty states

`components/empty-state.tsx` composes the installed shadcn Empty primitives into a
shared standalone panel. Lists render it instead of empty table headers,
selection controls and pagination. `ListEmptyState` distinguishes a list with no
records from a search/filter with no matches; only the latter offers Clear
filters. Create actions reuse the page's permission checks. `QueryState` uses the
same panel and accepts `emptyTitle`, `emptyIcon`, `emptyMessage` and `emptyAction`.
Loading and failures retain their existing feedback and retry controls. Compact
selector messages and terminal tree nodes keep their contextual presentation.

When the empty panel offers Add, Create or Join, hide the duplicate primary
toolbar action. Keep search, filters and unrelated actions such as refresh or
import available. Restore the toolbar primary action when records are present
or the list is loading or has failed. For filtered results with no matches,
the panel offers Clear filters and the primary action stays in the toolbar.
Apply the same permission checks to both placements. This convention applies
across dashboard lists and personal workspaces, including Categories & Frameworks,
Locations, Users, Roles & Permissions, Announcements, Resources, Events,
Organizations, Coordinators, My organizations and My coordinator applications.
Application choices move into the initial empty panel when both submitted
applications and saved drafts have loaded successfully and neither has records.

## List toolbar placement

List pages use `components/list-toolbar.tsx`, either directly or through
`FilterBar`. Search, filters and Clear filters stay on the left; refresh, export,
bulk and create actions form a right-aligned group, with the primary action last.
The toolbar sits below the title and description. Actions keep their right
alignment when controls wrap on smaller screens. `ManagementPage` contains the
heading; pass create actions to `FilterBar.action` rather than the heading.

## Coordinator and organization review pages

Coordinator applications and organization registration requests use the centered
900px `CatalogEditorSection` layout with normal page scrolling and no outer card.
A compact summary shows identity, status and submission date once. Supporting
application/organization fields and newest-first review history use shadcn
accordions, collapsed by default. Documents remain available without opening the
profile details; fields inside section surfaces have no nested border/background.

`ReviewActions` opts into `compact` for these pages: a labeled approval button and
an **Other actions** menu for permitted revision/rejection actions. Confirmations
retain required plain-text reasons, failure recovery and wider writing space.
These APIs accept plain-text review comments; their contracts are unchanged.
Organization duplicate linking remains inside approval only. Coordinator approval
still uses the existing atomic endpoint, self-review stays hidden, and a linked
organization request opens its own review with Back returning to the application.
Applicant identity/photos remain limited to existing authorized projections; no
broader account or private-file access is introduced.

Focused integration coverage lives in
`tests/integration/users/application-request-review.integration.test.tsx`. Run
`MANAGEMENT_REVIEW_ONLY=1 node scripts/verify-management.cjs --browser` with the
frontend running for synthetic review checks at 320, 768 and 1440px. Screenshots
are written to the ignored `server/tmp/management-browser/` directory; these
checks do not access a live backend or private storage.

## Programme Structure UI refresh — 2026-10-08

The seven management pages follow the User Accounts and Roles & Permissions layout: a plain inline icon and title, description underneath, and compact toolbar. Search and status/type dropdown buttons remain visible; **Filters** expands labeled location, organization, applicant, and date controls where supported. Filter counts and **Clear filters** make the current selection visible, and the refresh button reloads the current results. Primary toolbar controls use shadcn dropdown radio menus; form and advanced-filter controls retain labeled selects.

Below 768px, records appear as cards with labeled fields and the same permitted actions. Wider screens use tables. Details and editors now replace list content with full pages, using installed shadcn Card/Button components and a Back action. Organization, organization-request, coordinator-application, coordinator, volunteer and consent details have `/[id]` routes for refresh and browser navigation; organization creation/editing and manual coordinator assignment also have dedicated routes. Membership and qualification editors retain their bounded list records because their API contracts have no detail endpoint. Loading, empty, and error states provide clear feedback and recovery actions. Counts come from API metadata; no summary statistics are invented.

Shared presentation lives in `components/management-layout.tsx` and `components/workflow-ui.tsx`. Existing API bindings, permissions, mutation guards, and review workflows remain in their domain modules.

Validation includes the existing 60 contract assertions and 23 fixture browser workflow scenarios. The visual mode checks all seven pages at 360, 768, and 1440px (21 combinations), keyboard dropdown and filter-panel access, toolbar alignment, reset behavior, and document overflow. Use `MANAGEMENT_VISUAL_ONLY=1 node scripts/verify-management.cjs --browser` for visual checks; screenshots are written to the ignored `server/tmp/management-browser/` directory. Browser data is controlled fixtures, not live database validation.

This frontend adds organization management and operational review after registration. Existing registration/application forms, authentication, location management, uploads, public coordinator pages, colors, typography, and backend source files were not changed. Pre-existing workspace edits were preserved.

## Architecture and reuse

The client uses Next.js 16 App Router, feature folders, TanStack Query, controlled forms with Zod, Base UI shadcn components, Sonner, and the existing authenticated request helper. Route wrappers remain thin. The dashboard's existing AuthGate wraps every page, with PermissionGate mounted before domain queries. Backend permission codes and state transitions came from the actual routers, schemas, repositories, services, seeders, and generated OpenAPI.

Reused components include PermissionGate, usePermissions, shadcn Button/Card/Input/Textarea/Badge/Avatar/Switch/AlertDialog, location feature Choice/SearchField/QueryState/RecordsTable, DataTablePagination, CountrySelect, LocationSearchSelect, and location path/type hooks. RecordPage composes installed shadcn components into ordinary page content and is shared with location editors. Existing getManagedUser, useOrganizationTypes, useRegistrationDirectory, registration response types, authenticatedApiRequest, apiRequest, and response envelopes are reused.

No new dependencies, state manager, form library, table library, API client, or test framework were installed.

## Features and routes

| Route under `/dashboard`   | Implemented behavior                                                                                                                                                                                                                                                                                                                                  |
| -------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `organizations`            | Server search, type/location/status filters and pagination; create/edit validated organization fields; detail location paths and metadata; confirmed activate/suspend/archive actions; paginated coordinator assignments in details. Archived records remain viewable and have no restore action.                                                     |
| `organization-requests`    | Server search by organization name, type/location/status/date filters, detail applicant/document/review/history, confirmed approval, optional explicit duplicate resolution, required revision/rejection reasons, retained final records.                                                                                                             |
| `coordinator-applications` | Server reason search, permitted paginated applicant picker, type/status/organization/Dzongkhag/date filters; applicant/target/documents/history; approval/revision/rejection; links to dependent organization requests. Approval calls one transaction endpoint.                                                                                      |
| `coordinators`             | Server user search, type/target/active-or-ended filters; current roles and complete assignment history in details; confirmed deactivation; source application review; manual assignment of an existing user to an organization or Dzongkhag with primary selection.                                                                                   |
| `volunteer-consents`       | Pending by default, server Volunteer search/status/date filters; authorized Volunteer and guardian details; click-authorized signed document; history; verified/revision/rejected outcomes. Global-read accounts use admin endpoints; other permitted accounts use coordinator endpoints. Organization filtering is available only in the admin view. |
| `organization-memberships` | Policy-gated scoped list, status filter, optional organization filter for global membership managers; detail review; confirmed approval/rejection. Disabled verification hides the navigation link and prevents membership list queries.                                                                                                              |
| `volunteers`               | Correct admin/scoped server directory, paginated search, authorized read-only profile and backend-calculated eligibility, and consent navigation. No unrelated Volunteer edits are introduced.                                                                                                                                                        |

Seven entries use the existing Programme Structure group, including replacing its organization placeholder. Their visibility uses actual permission codes; no role implies global scope. Other navigation groups and labels are preserved. Breadcrumb labels were added to the existing dashboard header.

Dzongkhag coordinators use the existing backend-scoped Volunteer directory and policy-controlled consent fallback or organization-request review. No regional administration API was invented. The backend decides whether the current assignment and policy allow a read or mutation.

## Integrated endpoints

All paths below are relative to `/api/v1`.

| API family                                                                                                                       | Operations used                                                                                                                                               |
| -------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `/admin/organizations`                                                                                                           | GET paginated list, POST creation; GET/PATCH `/{id}`; POST `/{id}/activate`, `suspend`, `archive`.                                                            |
| `/admin/organization-registration-requests`                                                                                      | GET paginated list/detail; POST `/{id}/approve`, `request-revision`, `reject`. Approval optionally sends `existing_organization_id`.                          |
| `/organization-registration-requests/{id}/supporting-document-url`                                                               | GET authorized short-lived document URL on click.                                                                                                             |
| `/admin/coordinator-applications`                                                                                                | GET paginated list/detail; POST `/{id}/approve`, `request-revision`, `reject`.                                                                                |
| `/coordinator-applications/{id}/supporting-document-url`                                                                         | GET on click; `document_kind=psea` for the PSEA certificate.                                                                                                  |
| `/admin/coordinators`                                                                                                            | GET paginated user summaries and GET `/{user_id}` with roles and assignments.                                                                                 |
| `/admin/organizations/{id}/coordinators`                                                                                         | GET paginated assignments only when organization details are opened.                                                                                          |
| `/admin/{organization,administrative-area}-coordinator-assignments/{id}/deactivate`                                              | POST confirmed assignment end.                                                                                                                                |
| `/admin/organizations/{target}/coordinators/{user}/assign` and `/admin/administrative-areas/{target}/coordinators/{user}/assign` | POST manual assignment with `is_primary`; policy errors remain visible.                                                                                       |
| `/{admin,coordinator}/volunteer-consents`                                                                                        | GET paginated list/detail; POST `/{id}/verify`, `request-revision`, `reject`; GET `/{id}/document-url` on click. The frontend chooses the appropriate prefix. |
| `/coordinator/organization-memberships`                                                                                          | GET paginated scoped list; POST `/{id}/approve` without an invented body and `/{id}/reject` with a required comment.                                          |
| `/{admin,coordinator}/volunteers`                                                                                                | GET paginated directory and GET `/{user_id}` profile/eligibility.                                                                                             |
| `/users`, `/users/{id}`                                                                                                          | Permitted bounded user selectors and existing user detail function, used only when user-read permission allows them.                                          |
| `/files/{id}`                                                                                                                    | Metadata in an opened detail view only with `files.view_all`; filenames/types/sizes are rendered without exposing storage keys.                               |
| `/organizations/{id}`                                                                                                            | Existing public active-organization name fallback for scoped reviewers without administrative organization access.                                            |
| Existing organization-type, onboarding, and location APIs                                                                        | Reused catalogs/policy, country/type/search selectors and human-readable detail paths.                                                                        |

List queries use backend `page`/`page_size` (20; organization assignments use 10), actual query names, and response metadata. Dates send timezone-aware Bhutan day boundaries. Search follows the existing debounce hook. Filters reset pagination. Lists do not fetch one related object or document URL per row.

## Queries, mutations, and security

Each domain adds list/detail hooks and query-key families under `management`: organizations, organization-requests, coordinator-applications, coordinators, volunteer-consents, memberships, and volunteers. Assignment, authorized related-user, file-metadata, and selectable-user queries are included. Private query keys include the authenticated account ID, and are disabled without an account. This avoids another user's cached scope appearing after an account change, without rewriting authentication.

Shared mutations invalidate only affected families:

- Organization edits/lifecycle: organizations.
- Organization request review: requests, organizations, and dependent coordinator applications.
- Coordinator application review: applications, coordinator assignments, and affected scoped directory/consent/membership queries.
- Assignment changes: coordinators and affected scoped directory/consent/membership queries.
- Consent review: consents and Volunteer eligibility/profile queries.
- Membership review: memberships, Volunteers, and consents.

History is embedded in detail responses, so detail invalidation refreshes history too. There are no optimistic status changes, whole-cache invalidations, arbitrary status patches, bulk approvals, or hard-delete actions.

AlertDialog confirmations prevent double submission, stay pending through mutation/refresh, require trimmed non-empty revision/rejection reasons, and preserve backend validation messages. Actions are presented only for Pending review records and actual permissions. Lifecycle/assignment confirmations do not offer comments when the API cannot store them. A 409 refreshes affected queries; 403/404 also refresh current access/availability. Authorization failures are not treated as expired sessions. Definitive 401/403/404/409 query failures are not repeatedly retried.

Document buttons request domain-authorized URLs only on click. URLs are checked for safe protocols and credential-free authority, opened with a detached opener and no-referrer policy, and never persisted in state, local/session storage, table rows, or application query strings. File URLs are not query-cached. Backend document endpoints enforce scope independently of frontend controls.

The pages use existing skeleton/error/retry/empty patterns. Filters wrap; tables scroll horizontally within their existing containers; details use responsive full-page content; confirmations have viewport-safe vertical scrolling. Controls have labels, icon menus have accessible names, and statuses include text.

## Files changed

Only two existing tracked frontend files were edited for this task:

- `features/dashboard/components/app-sidebar.tsx`: management links and their permission/policy visibility.
- `features/dashboard/components/dashboard-shell.tsx`: seven breadcrumb labels.

New source files:

```text
features/management/
  README.md
  api/management-api.ts
  components/management-selectors.tsx
  components/workflow-ui.tsx
  hooks/use-management-mutation.ts
  lib/workflow.ts
features/organizations/
  api/organizations-api.ts
  hooks/use-organizations.ts
  types/organization.ts
  schemas/organization-schema.ts
  components/organization-form.tsx
  pages/organizations-page.tsx
features/organization-requests/
  api/organization-requests-api.ts
  hooks/use-organization-requests.ts
  types/organization-request.ts
  pages/organization-requests-page.tsx
features/coordinators/
  api/coordinators-api.ts
  hooks/use-coordinators.ts
  types/coordinator.ts
  pages/coordinator-applications-page.tsx
  pages/coordinators-page.tsx
features/volunteer-consents/
  api/volunteer-consents-api.ts
  hooks/use-volunteer-consents.ts
  types/volunteer-consent.ts
  pages/volunteer-consents-page.tsx
features/organization-memberships/
  api/memberships-api.ts
  hooks/use-memberships.ts
  types/membership.ts
  pages/memberships-page.tsx
features/volunteers/
  api/volunteers-api.ts
  hooks/use-volunteers.ts
  types/volunteer.ts
  pages/volunteers-page.tsx
app/dashboard/{organizations,organization-requests,coordinator-applications,
  coordinators,volunteer-consents,organization-memberships,volunteers}/page.tsx
scripts/verify-management.cjs
scripts/verify-management-live.cjs
```

The pre-existing public coordinator feature remains intact. Registration/application forms, the permission catalog/editor, nav-user, global CSS/layout, and existing location feature were not modified by this task. Ignored screenshots, results, and temporary test launchers are under `server/tmp/management-browser` and `server/tmp`; they are validation artifacts, not backend application changes.

## Validation and reproduction

The checked-in scripts use Node assertions, the installed TypeScript compiler, and optional locally available Playwright. No new test framework was added.

From `client`:

```powershell
node scripts/verify-management.cjs
node scripts/verify-management.cjs --browser
node scripts/verify-management-live.cjs
pnpm typecheck
pnpm lint
npm run build
```

Browser scripts use `http://localhost:3000` by default and a locally installed Playwright at `server/tmp/registration-browser/node_modules`. Set `PLAYWRIGHT_NODE_MODULES`, `CHROME_PATH`, or `MANAGEMENT_TEST_WEB` when needed. The live script additionally uses `MANAGEMENT_TEST_API`, defaulting to `http://127.0.0.1:8032`.

The live script requires the existing `scripts.registration_validation_api` helper with explicit `REGISTRATION_BROWSER_VALIDATION=true`, a local disposable database whose name contains `test` or `validation`, and a unique `REGISTRATION_QA_PREFIX` beginning `registration-qa-`. Its test Admin email/username must be `${prefix}-admin@example.com` / `${prefix}-admin`, with the synthetic password declared in the script. Do not use application accounts or the configured application database. The helper refuses live SMTP/storage. Start it with the normal server virtual environment and uvicorn on port 8032 after migrating the disposable database.

For this run the native PostgreSQL validation database was upgraded from the registration branch to merged head `20261007_0012`, using existing migrations. Test application email-verification gating was disabled, and multiple coordinators were allowed in the isolated helper to accommodate successive test runs. These settings were process-local; no application environment file was edited. The live harness supplies test bearer sessions and injects object storage/PDF responses while proxying all management reads/mutations to the real FastAPI API.

Verified results on 7 October 2026:

- OpenAPI generated successfully from the actual backend (151 paths).
- All 60 contract assertions passed, including required reasons, safe document URLs, payloads/endpoints, targeted conflict invalidation, permissions, and account-isolated query keys.
- All 23 controlled browser scenarios passed with no page errors, including organization creation/edit/archive, pagination/filter reset, empty/error states, scoped endpoint choice, permission denial, review transitions, conflict refresh, policy-disabled membership, assignment history, and 360/768/1440-pixel layouts. Screenshots were inspected.
- All ten requested live scenarios A–J passed through the new UI against real FastAPI/PostgreSQL: organization approval/revision/rejection, Cluster/Dzongkhag approvals, coordinator resubmission/history, scoped consent document/verification/revision, other-organization 403, and stale approval refresh.
- Existing backend regression suite: 44 passed across `test_onboarding_integration.py`, `test_onboarding_concurrency.py`, and `test_dashboard_registration_integration.py` against the disposable database. The initial attempt failed because the validation database had not yet applied the dashboard migration branch; it passed after applying existing migrations.
- Typecheck and production build passed. ESLint had zero errors and five pre-existing unused-symbol warnings in app-sidebar/nav-user.
- Prettier was applied only to new management sources/tests. Existing sidebar/breadcrumb edits were kept narrow to preserve prior workspace changes.

## Backend contract limits and next work

1. Organization/request/application/consent/membership lists do not provide all related names or locations; consent summaries also omit guardian fields. Coordinator lists return user summaries without assignment rows. The UI uses list-response data and resolves available relations only in details. Permission-restricted names get an honest fallback. It does not generate N+1 lookup calls or display prominent UUIDs.
2. Coordinator application `search` matches only `reason`. The UI labels it accordingly and uses the supported `applicant_user_id` filter through a permitted applicant picker. Applicant name search depends on `users.read`.
3. There is no endpoint listing a coordinator's assigned organization options. Scoped consent/membership views therefore do not load a global organization selector. Backend scoping is applied to their actual list endpoints.
4. Manual assignment, area organization review, and area consent fallback are controlled by backend policy not exposed in onboarding options. Permission checks cannot predict these policy decisions; backend errors remain visible. Membership verification is exposed and gates its page/navigation.
5. Generic file metadata is separately permissioned; scoped reviewers without `files.view_all` can open domain-authorized documents but are not promised a filename/type/size the domain response does not contain.
6. Public organization fallback returns only currently public active organizations. An unavailable/inactive organization is shown as unavailable instead of leaking administrative details.
7. Membership list data has no workflow-history endpoint/detail endpoint. The UI uses the actual list record for its full-page review; no membership history is fabricated.
8. Live browser validation did not exercise real RustFS/S3 bytes or email delivery, or browser login/refresh itself. It tested actual backend management authorization, persistence, histories, and transactions using supplied test sessions. Existing authentication integration was left intact.

Recommended next frontend task: add backend-supported summary projections for applicant/Volunteer names and organization/location labels, plus a scoped organization-options endpoint. Those contracts would allow richer operational tables without per-row lookups. Verify live object-storage download behavior separately in the deployment environment.

Membership and consent review share `review-applicant.tsx` (safe, request-scoped profile projection) and `review-reason.tsx` (bounded rich-text editor and sanitized rendering). Use rich ReviewActions with a captured reviewToken for membership version or consent update timestamp. Rejection/revision needs meaningful text: 2,000 normalized characters, 12,000 HTML characters and 32 nesting levels. Keep consent and membership decisions separate; never fetch a pending applicant through the active-member directory as a workaround. See [workflow guide](../../../docs/MEMBERSHIP_REVIEW.md).


The shared `DescriptionEditor` toolbar keeps bold, italic, underline, bulleted and
numbered lists, links, undo and redo. Use these controls for descriptions and review
feedback rather than adding decorative formatting controls to individual forms.
Existing saved formatting is still rendered through the existing sanitizer.
