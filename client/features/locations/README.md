# Location Management

The frontend route is `/dashboard/locations`. One **Locations** entry is added under **Categories & Frameworks** in the existing sidebar. This feature uses the existing dashboard shell and header fallback.

## Architecture and scope

The application uses Next.js App Router, React, the existing shadcn/Base UI components, TanStack Query, Zod, Sonner, and the shared authenticated/public API clients. The Organization Types feature provided the table, toolbar, pagination, permission, and validation patterns. Forms now replace tab list content with flat catalog editor layouts with an outlined Back button, icon heading, plain fields and right-aligned actions, matching Skills/GNH. Controls use installed shadcn components; destructive confirmations use the installed AlertDialog. Back restores the list's filters and pagination. Country/type/rule/location creation, editing, moving and ancestry views no longer use sheets.

The management sections reuse the Organization / Institution Management page's `FilterBar`, `SearchField`, and `Choice` components. Search and compact filter menus share one toolbar with clear actions, applied-filter counts, and refresh. Country and scope remain searchable/labeled selections in the expandable Filters panel. The country selector remains available when structured locations are not configured. Tabs use the installed shadcn Tabs components with their default styling; on phones, only the tab row scrolls horizontally. Tables and pagination reuse the shared management layout, including mobile record cards. API contracts, permission checks, lazy hierarchy queries, and full-page editors retain their existing behavior.

List checkboxes and the Bulk actions dropdown beside Add use the [shared catalog selection workflow](../catalog-management/README.md#shared-bulk-actions). Countries, location types and table-view areas support permitted Delete/Deactivate/Reactivate actions; parent rules support Delete. Tree selection covers only root records on the current page, labelled explicitly; expanded child pages are not implicitly selected. Location deactivation does not request cascading changes to unselected descendants. Dependency conflicts remain selected for review/retry. Bulk writes reuse the existing location API transports and invalidation rules, refreshing the domain after processing the selected records.

```text
client/app/dashboard/locations/page.tsx
client/features/locations/
  api/
    admin-locations-api.ts
    locations-api.ts
    query-keys.ts
  components/
    countries-tab.tsx
    location-form.tsx
    location-management.tsx
    location-toolbar.tsx
    location-tree.tsx
    location-types-tab.tsx
    locations-tab.tsx
    management-controls.tsx
    move-location-form.tsx
    parent-rules-tab.tsx
    record-forms.tsx
    selectors/
      country-select.tsx
      location-cascade-select.tsx
      location-search-select.tsx
  hooks/
    use-admin-locations.ts
    use-debounced-value.ts
    use-location-mutations.ts
    use-public-locations.ts
  lib/location-utils.ts
  schemas/location-schemas.ts
  types/index.ts
  index.ts
  README.md
client/scripts/verify-locations.cjs
```

Existing file edited by this implementation: `client/features/dashboard/components/app-sidebar.tsx`.

## Management behavior

| Tab            | Behavior                                                                                                                                                                        |
| -------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Locations      | Country context, type/status filters, debounced search, tree/table views, paginated roots and children, create/edit, move, explicit activation/deactivation, on-demand ancestry |
| Countries      | Paginated search, status and structure filters, create/edit, independent structured/active flags, lifecycle confirmation |
| Location Types | Country-specific names/codes/categories, integer hierarchy/sort orders, required flag, search/status/category filters, create/edit and lifecycle controls                       |
| Parent Rules   | Named parent–child relationships, active type choices with increasing levels, create, confirmed removal, dependency/conflict errors                                             |

Locations are identified by UUID and parent hierarchy. Country records use their
UUID, and location type codes still identify levels within each country.

Bhutan is selected by `is_bhutan`, with a fallback to an active structured country. Parent-rule setup starts with active location types at different levels. The picker excludes existing pairs and follows Bhutan's Dzongkhag, Gewog and Chiwog hierarchy. Country and tab are stored in the URL (`country`, `tab`); table filters, pages, and expansion are local, following the existing master-data screens. Country changes remount the country-specific tabs.

Search waits 350 ms. Management lists use backend pagination with 20 records per page. Initial tree loading fetches roots only. Each expanded node independently fetches one child page, caches it for 60 seconds, and retains its cache on collapse. The tree is bounded to 64 nodes per path; indentation stops increasing after eight levels to keep deep paths usable on small screens. Applying search/type/inactive filters shows matching table rows instead of fetching a complete tree.

Root eligibility and allowed parent types come from parent rules and level order. A root is permitted when its type has no incoming rule. With configured rules, parent types must match an allowed edge; without rules, lower-level types are candidates. Parent selectors query a valid type at a time and page results, avoiding client filtering of an unrelated first page.

Edit fetches full location detail, including local name, coordinates, and sort order. Parent and type are displayed separately from editable details; hierarchy changes use **Move**. Moves require a different parent/root and explicit acknowledgement of descendant path changes. The server remains authoritative for cycles, depth, dependencies, duplicates, and concurrent hierarchy changes.

Locations are retained when deactivated. A parent deactivation first sends `cascade=false`; an active-child 409 opens a separate **Deactivate All** confirmation. No cascade occurs automatically. Activation uses the dedicated endpoint. Country/type deactivation and rule removal are confirmed. Failed writes keep entered values and show the server message; successful writes await cache invalidation before closing the form. Pending forms disable submission and closing.

## API contracts and queries

The URLs and response types were checked against the existing backend routers, schemas, services, and a disposable live API's OpenAPI document.

| API module                      | Operations                                                                                                                                                        |
| ------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Public `/api/v1/locations`      | Countries, country detail/types/hierarchy, roots, children, search, location path                                                                                 |
| Admin `/api/v1/admin/locations` | Country/type detail, lists, create/update/lifecycle; parent rules list/create/remove; location list/detail/create/update/move/lifecycle/children/tree/descendants |

Public functions use `apiRequest`; admin functions use `authenticatedApiRequest`. No additional auth or fetch abstraction is introduced. Read queries forward AbortSignals. Mutation retries follow the existing provider policy. Configuration selectors collect the small paginated country/type catalogs; location queries stay bounded and paginated. Tree/descendants functions are available explicitly but are not called automatically.

Query keys start with `locations` and distinguish public/admin data, country, record/parent, filters, search, and page. Mutation invalidation targets location country/structure/area/path families; it does not invalidate unrelated feature caches. Moves invalidate both source/destination child caches through the affected country's area family. Public selectors share the same cache and refresh after administrative mutations.

Contract differences handled explicitly:

- Public search returns `ApiResponse<LocationSummary[]>`, while country/root/children/admin lists return `PaginatedApiResponse` with `meta.total_items`.
- Summary records do not contain local names, coordinates, type names, parent names, or timestamps. Editing fetches detail; type labels come from configuration. Ancestry is fetched on selection/detail or for ambiguous search options, never for every table row.
- Decimal coordinates in detail responses are strings. Form input accepts those strings; validated writes send finite numbers with range checks and at most six decimal places.
- PATCH rejects `is_active`; lifecycle uses dedicated POST endpoints. A location move sends only `{ parent_id }`. A parent rule sends only its two type IDs and has a composite deletion URL.
- Admin inactive data requires `locations.read_inactive`; public lookup stays active-only. There is no admin inactive-path endpoint, so inactive selection context is identified as inactive rather than requesting a public path that cannot succeed.
- The supplied workbook provides 20 Dzongkhags, 205 Gewogs and 1,044 Chiwogs, with Dzongkhag -> Gewog -> Chiwog relationships. A separate snapshot adds 4 Thromdes and 25 Demkhongs (Dzongkhag -> Thromde -> Demkhong). The explicit seeder safely removes unused legacy Village configuration; referenced legacy nodes stop the transaction.

## Permissions and states

The existing PermissionGate and usePermissions are reused with the actual backend codes: `locations.read`, `locations.read_inactive`, `locations.countries.*`, `locations.types.*`, `locations.areas.*`, and `locations.parent_rules.manage`. Create/edit/move/delete/rule actions are hidden where permission is absent; lifecycle switches are disabled without the corresponding activate/deactivate permission. Inactive/all filters require read-inactive access. Backend authorization remains enforced by the existing endpoints.

Skeletons, empty messages, inline errors, and retry controls cover lists, child branches, configuration, and selectors. Empty out-of-range pages provide a return-to-first-page action. Unstructured countries show a configuration message and a permission-aware type configuration action. Icon controls have accessible names, tree expansion exposes `aria-expanded`, form inputs have associated labels and validation messages, and status has text as well as color. Existing theme radii/colors are used. Tabs scroll horizontally on narrow screens, toolbars wrap, tables scroll within their containers, and editors use full pages.

## Reusable public selectors

Import selectors and public hooks from `@/features/locations`. They work without admin access and have no authentication prerequisite.

```tsx
import { useState } from "react"
import {
  CountrySelect,
  LocationCascadeSelect,
  type LocationSummary,
} from "@/features/locations"

function AddressFields() {
  const [countryId, setCountryId] = useState("")
  const [locationId, setLocationId] = useState<string | null>(null)
  const [path, setPath] = useState<LocationSummary[]>([])

  return (
    <>
      <CountrySelect
        value={countryId}
        onValueChange={(id) => {
          setCountryId(id)
          setLocationId(null)
          setPath([])
        }}
        required
      />
      <LocationCascadeSelect
        countryId={countryId}
        value={locationId}
        onValueChange={(id, nextPath) => {
          setLocationId(id)
          setPath(nextPath)
        }}
        required
        showPath
      />
      {/* Submit locationId; path is available for a confirmation summary. */}
    </>
  )
}
```

`CountrySelect` supports controlled value, label/id, required/disabled, placeholder, and `structuredOnly`. It searches the active country catalog using the existing searchable Select.

`LocationCascadeSelect` supports controlled country/value, optional `onCountryChange` and `includeCountry`, required/disabled, `maxDepth` (default 12, bounded to 64), `allowedTypeCodes`, path display, and `onValueChange(id, path)`. When using its included country selector, supply `onCountryChange`. Existing selections resolve through the public path endpoint. External country changes clear mismatched selections. Changing an ancestor clears all descendants. With `allowedTypeCodes`, intermediate nodes remain navigable while the returned value stays null until a supported type is selected.

Each cascade level lazily pages 50 roots/children. Labels use actual child type metadata. Two child types are labelled together (for example "Gewog or Thromde"); more render a generic parent context. Options add their type unless the name already contains it ("Chang · Gewog", "Thimphu Thromde"). Bhutan is constrained to Dzongkhag -> Gewog -> Chiwog and Dzongkhag -> Thromde -> Demkhong; other countries retain configured generic hierarchies. No active children displays an informative message while preserving the valid selected parent.

`LocationSearchSelect` supports a controlled summary value, country, type metadata, allowed type IDs, excluded IDs, label, disabled, and optional clearing. Public mode searches active results with a limit of 20; admin mode pages 20 candidate parents. Duplicate active name/type results fetch cached ancestry only for those ambiguous candidates. It shows an on-demand selected path and clears a selection from a different country.

## Validation and report

From `client`:

```powershell
node scripts/verify-locations.cjs
pnpm typecheck
pnpm exec eslint features/locations app/dashboard/locations scripts/verify-locations.cjs
pnpm exec prettier --check features/locations app/dashboard/locations scripts/verify-locations.cjs
pnpm lint
pnpm build
```

The Node verification script uses the installed TypeScript compiler and Node assertions; it introduces no testing dependency. Its 28 checks cover schema validation, uppercase/optional fields, coordinate/integer boundaries, generic/multiple parent rules, root eligibility, descendant clearing, query enablement and country/filter isolation, actual request paths/payloads, cascade flags, and targeted invalidation.

Live browser validation used an isolated PostgreSQL database with the real backend, existing installed Playwright, and Chrome. Email/storage were disabled. Browser API requests were redirected to that disposable API; the configured application database and frontend environment were not changed. A temporary selector preview route was removed after validation.

Completed scenarios:

- Default Bhutan, original 20 roots, no eager child/tree calls; lazy expansion, empty children, cached reopen.
- Root/child creation, local-language name, invalid coordinate and missing-parent feedback, detail editing, expanded-child cache refresh.
- Confirmed move between valid parents, actual parent/path changes, source/destination refresh; a direct real-API descendant move rejected as cyclic without changing the hierarchy. The UI excludes invalid descendant types from parent choices.
- Leaf/parent activation and deactivation, real active-child 409, explicit cascade, retained inactive records and reactivation.
- Debounced search with on-demand path; country/type CRUD/lifecycle; generic country hierarchy; parent-rule add and confirmed removal.
- A parent deactivated after selection caused a real 409 in the form; values survived and retry succeeded after reactivation.
- A deliberately injected transient child-query failure stayed inside its branch and recovered with Retry. A read-only permission response fixture hid mutation controls and inactive filters and disabled lifecycle switches.
- Anonymous public selectors issued no auth/admin calls; mixed child types, existing path/leaf, ancestor clearing, external country clearing, unstructured country, allowed final types, disabled state, and ambiguous-name ancestry passed.
- All four dashboard tabs, form sheets, and public selectors were checked at 320, 390, 768, and 1440 pixels. Page overflow checks passed; final mobile sheet/popup bounds were also checked. No JavaScript page errors occurred in these tested workflows.

Final verification: the 28 Node checks, `pnpm typecheck`, focused feature/route/script ESLint, Prettier checks, and `pnpm build` passed. The production build includes `/dashboard/locations` and excludes the removed preview route. Whole-client ESLint completed with zero errors and five unused-variable/import warnings in the concurrently edited sidebar/account-menu files, outside this implementation. New-file whitespace checks passed; whole-worktree `git diff --check` reported a trailing-space line in the concurrent sidebar edit. Pre-existing file hashes were checked and remained unchanged. The disposable API was stopped and its test database removed after validation.

These checks do not claim complete production geography, production-database migration, exhaustive browser coverage, or a backend implementation change.

Recommended next task: integrate the public selectors into registration/address forms after mapping their persisted country/location IDs to the registration API contract. That integration is deliberately outside this change.

## Deleting unused records

Country, type, tree and table row menus expose Delete only with the corresponding `locations.{countries|types|areas}.delete` permission. The installed shadcn AlertDialog explains permanent removal, disables repeated confirmation/dismissal while pending, and retains backend conflict feedback for retry. DELETE blocks every reference, including inactive children, rules and historical assignments; use deactivation for referenced data. Success refreshes affected admin/public catalogs and retains a backend audit snapshot. Parent-rule removal remains independently protected.
