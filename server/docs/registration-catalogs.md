# Registration catalogs and country relationships

Volunteer, cluster coordinator, and Dzongkhag coordinator forms now obtain their choices from the backend. Qualifications have a new permission-controlled dashboard at `/dashboard/qualifications`; volunteer terms, organization types, countries, and locations retain their existing management interfaces.

## Public reads

| Endpoint | Registration use |
| --- | --- |
| `GET /api/v1/public/qualifications` | Active highest qualification choices |
| `GET /api/v1/public/volunteer-terms` | Active managed volunteer terms |
| `GET /api/v1/organization-types` | Active organization types |
| `GET /api/v1/organizations` | Accepted active organizations |
| `GET /api/v1/locations/countries` | Active countries, including those without configured geography |
| `GET /api/v1/locations/areas?country_id=...&location_type_code=DZONGKHAG` | Active Bhutan districts |
| `GET /api/v1/locations/{id}/children?location_type_code=GEWOG` | Selected district's Gewogs |
| `GET /api/v1/locations/{id}/children?location_type_code=VILLAGE` | Selected Gewog's villages |

These reads require no account. Lists are paginated except the existing small organization-type list. Registration collects all pages of choice catalogs and each selected parent's children; organization search remains paginated, with cancellation and debouncing.

Organization search defaults to the chosen country and includes historical organizations with neither country nor location (`include_unlocated=true`). This makes existing unlocated records such as GCIT discoverable. The optional district filter also includes descendant locations (`include_descendants=true`). Existing callers retain exact-location filtering unless they request descendants. Administrators can now set an organization's country independently of a location; do this for unlocated records when their country is known.

## Form behavior

Volunteer and both coordinator registration flows collect required first name, optional middle name and optional last name. Optional names are trimmed and blank values are stored as null. The same fields are supported by public account/volunteer registration and authenticated profile edits; PATCH omission preserves a name, while null/blank clears it. Full-name displays join only available names. Existing nullable database columns are reused without a migration. Missing middle/last names do not block participation profile completeness.

Country is required. Bhutan shows Dzongkhag, Gewog, and village selectors; changing a parent clears dependent values. Other countries hide these fields and submit `location_id=null`. Dzongkhag is required for Bhutan; Gewog and village are optional because the geography catalog may be incomplete. Empty child lists show a message and never manufacture values. Dzongkhag coordinator applications require Bhutan.

Qualification and volunteer-term selections submit catalog UUIDs through `/me/profile` and `/me/volunteer-profile`. Unknown/inactive selections are rejected. Existing references survive catalog deactivation and display the current catalog label. The legacy name-based profile API accepts names only when they resolve to an active catalog entry. The existing dashboard name-based user DTO remains compatible with historical qualification text.

## Persistence and permissions

Migration `20261007_0013_registration_catalog_relationships.py` adds:

- A managed qualification catalog, importing existing profile labels and seeding the previous eight choices; `user_profiles.qualification_id` references this catalog.
- Country foreign keys on organizations and organization proposals, backfilled from existing locations.
- Composite location/country foreign keys on personal profiles, organizations, and proposals, preventing mismatched country/location pairs. Historical unknown countries remain nullable.
- Country-aware organization and active-proposal identity indexes. Matching names in different countries are distinct; registered identities still enforce registration-number uniqueness.
- `qualifications.read`, `.create`, `.update`, and `.deactivate`, granted to the existing ADMIN role.

The existing volunteer-term FK and generic country/location hierarchy are reused. Qualification admin read-one, create, edit, and status operations use `/api/v1/admin/qualifications`, require their respective permissions, and emit audit/workflow records. There is no hard-delete action. The dashboard uses `/dashboard/qualifications/new` and `/dashboard/qualifications/{id}/edit` for its full-page forms; status is changed with the list toggle.

Run `uv run alembic upgrade head` when deploying the code. Apply the migration before serving the updated models. Downgrade preserves current qualification labels and refuses incompatible old organization identities rather than deleting data.

## Verified on 2026-10-07

- Fresh database upgrade from the first revision; `0013 -> 0012 -> 0013` on another disposable database; Alembic check reported no schema drift.
- 92 PostgreSQL/API integration tests across registration catalogs, registration, onboarding, and locations, on a clean database separate from browser data.
- Six real registration browser scenarios against the explicitly isolated test API: volunteer submission, existing volunteer coordinator application, cluster submission with upload retry, Dzongkhag submission, Bhutan organization proposal, and foreign-country organization proposal. Country switching clears dependent selections. Forms fit at 360px.
- Real qualification dashboard create, rename, deactivate, public registration-choice updates, and 360px layout.
- 60 existing management contract assertions and 23 controlled management browser scenarios.
- Frontend typecheck, focused ESLint, production build, backend Ruff, and diff whitespace checks.
- Migration applied to the configured local development database. Anonymous API reads returned both GCIT organization records, eight qualification choices, and the managed terms `1 Year` and `Year 2`.

Browser tests use disposable PostgreSQL data and injected storage; no live SMTP or storage was involved. Existing incomplete Gewog/village data remains an administrator-managed catalog concern.
