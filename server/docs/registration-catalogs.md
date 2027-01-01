# Registration catalogs

Volunteer, cluster coordinator, and Dzongkhag coordinator forms now obtain their choices from the backend. Qualifications have a new permission-controlled dashboard at `/dashboard/qualifications`; organization types and locations retain their existing management interfaces.

## Public reads

| Endpoint | Registration use |
| --- | --- |
| `GET /api/v1/public/qualifications` | Active highest qualification choices |
| `GET /api/v1/organization-types` | Active organization types |
| `GET /api/v1/organizations` | Accepted active organizations |
| `GET /api/v1/locations/areas?location_type_code=DZONGKHAG` | Active Dzongkhags |
| `GET /api/v1/locations/{id}/children?location_type_code=GEWOG` | Gewogs of the selected Dzongkhag |
| `GET /api/v1/locations/{id}/children?location_type_code=CHIWOG` | Chiwogs of the selected Gewog |

These reads require no account. Lists are paginated except the existing small organization-type list. Registration collects all pages of choice catalogs and each selected parent's children; organization search remains paginated, with cancellation and debouncing.

Organization search with `include_unlocated=true` also returns Organizations / Institutions that have no location. The Dzongkhag filter with `include_descendants=true` includes the locations below it. Callers get exact-location matches unless they ask for more.

## Form behavior

Volunteer and both coordinator registration flows collect a required first name and an optional last name. The last name is trimmed and a blank value is stored as null. The same fields are supported by public account/volunteer registration and authenticated profile edits; PATCH omission preserves a name, while null/blank clears it. Full-name displays join only available names. Revision `20261216_0154` removed the middle-name column and merged existing values into the last name. A missing last name does not block participation profile completeness.

Addresses use Dzongkhag, Gewog and Chiwog selectors; changing a parent clears the values below it. Dzongkhag is required where an address is required, for example for a new Organization / Institution request; Gewog and Chiwog are optional. Empty lists show a message and never invent values. Instead of a nationality, people enter their CID or choose "I don't have a CID". Phone numbers keep their country calling code, so a foreign number is still accepted.

Qualification selections submit catalog UUIDs through the profile and portfolio APIs. Unknown/inactive selections are rejected. Existing references survive catalog deactivation and display the current catalog label. The legacy name-based profile API accepts names only when they resolve to an active catalog entry. The existing dashboard name-based user DTO remains compatible with historical qualification text.

## Persistence and permissions

Migration `20261007_0013_registration_catalog_relationships.py` adds:

- A managed qualification catalog, importing existing profile labels and seeding the previous eight choices; `user_profiles.qualification_id` references this catalog.
- `qualifications.read`, `.create`, `.update`, and `.deactivate`, granted to the existing ADMIN role.

Migration `20270102_0185_bhutan_only.py` later removed countries and nationality. An Organization / Institution is identified by its type, location and name, so the same name can exist in two Dzongkhags. Qualification admin read-one, create, edit, and status operations use `/api/v1/admin/qualifications`, require their respective permissions, and emit audit/workflow records. There is no hard-delete action. The dashboard uses `/dashboard/qualifications/new` and `/dashboard/qualifications/{id}/edit` for its full-page forms; status is changed with the list toggle.

Run `uv run alembic upgrade head` when deploying the code. Apply the migration before serving the updated models. Downgrade preserves current qualification labels and refuses incompatible old organization identities rather than deleting data.
