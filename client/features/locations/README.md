# Locations

VMIS covers Bhutan only. This feature manages its areas at `/dashboard/locations` and provides the location selectors used by every address field. There is no country anywhere in the data, the API or the screens.

## Management

| Tab            | Behaviour                                                                                                                                                    |
| -------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Locations      | Type and status filters, search, tree and table views, paginated roots and children, create, edit, move, activate, deactivate and the full path of each area |
| Location types | Names, codes, categories, level and sort order, required flag, create, edit, activate and deactivate                                                         |
| Parent rules   | Which type may sit under which, create and confirmed removal                                                                                                 |

- The open tab is in the URL as `?tab=`. Filters, pages and expanded nodes are local.
- Forms replace the list with a full page editor. Back restores the filters and page.
- The tree loads top level areas first and one page of children for each node that is opened. Search, type and inactive filters show matching table rows instead.
- A type with no incoming parent rule may be at the top level. With rules, a parent must match one of them; without rules, any lower level type is a candidate.
- **Move** is separate from editing, needs a different parent and asks for confirmation because the paths below it change. The server decides on cycles, depth, duplicates and dependencies.
- Deactivating a parent first asks with `cascade=false`. An active child returns 409 and opens a separate **Deactivate all** confirmation. Nothing cascades on its own.
- Delete is only for unused records. Any reference, including inactive children and old assignments, blocks it; deactivate those instead.
- Selecting rows uses the [shared bulk actions](../catalog-management/README.md#shared-bulk-actions). Tree selection covers only the top level areas on the page.

Actions follow `locations.read`, `locations.read_inactive`, `locations.types.*`, `locations.areas.*` and `locations.parent_rules.manage`. The server enforces all of them.

## API and cache

| API                             | Operations                                                                                                                         |
| ------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------- |
| Public `/api/v1/locations`      | `hierarchy` (types and parent rules), `roots`, `areas`, `search`, `{id}/children`, `{id}/path`                                     |
| Admin `/api/v1/admin/locations` | Types, parent rules and areas: lists, detail, create, update, lifecycle and delete; move, children, tree and descendants for areas |

Query keys start with `locations` and separate public from admin data. A write refreshes only the affected families, plus the registration Dzongkhag lists.

- Search returns a plain list. Roots, children and admin lists are paginated.
- Summary rows have no type name, parent name or coordinates. Type names come from the hierarchy; the path is loaded when needed.
- Updates reject `is_active`; use the lifecycle endpoints. A move sends only `{ parent_id }`.
- The public lookup has active areas only, so an inactive area has no public path.

## Selectors

Import these from `@/features/locations`. They need no sign in.

```tsx
const [locationId, setLocationId] = useState<string | null>(null)

<LocationCascadeSelect
  value={locationId}
  onValueChange={(id, path) => setLocationId(id)}
  required
/>
```

`LocationCascadeSelect` shows one field per level: Dzongkhag, then Gewog or Thromde, then Chiwog or Demkhong. Each level loads 50 areas at a time. Changing a level clears the ones below it, and a saved value is restored from its path. Options: `layout="grid"`, `maxDepth`, `allowedTypeCodes` (the value stays empty until an allowed type is chosen), `showPath` and `disabled`.

`LocationSearchSelect` is one searchable field for a single area. It accepts allowed type IDs and excluded IDs, and shows the path when two results have the same name and type.

## Checks

From `client/`:

```powershell
pnpm exec vitest run --project unit features/locations
node scripts/verify-locations.cjs
pnpm typecheck
```

The script checks schemas, parent rules, the cascade path, request URLs and bodies, and which caches a write refreshes.
