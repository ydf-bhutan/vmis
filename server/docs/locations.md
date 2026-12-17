# Location master geography

## Architecture

`app/modules/locations/` follows the existing async FastAPI/SQLAlchemy architecture:
one table per model, Pydantic schemas, query repositories, business services and
separate public/admin routers. Countries, country-specific types and configurable
parent rules describe a generic location tree. Future modules can reference
`countries.id` or `locations.id` using restrictive foreign keys.

Tables: `countries`, `location_types`, `location_type_parent_rules`, `locations`.

## Public Bhutan network map

`GET /api/v1/locations/network` returns current national totals and one summary per
active Bhutan Dzongkhag. `GET /api/v1/locations/network/{dzongkhag_id}` returns
the selected Dzongkhag summary plus its active Gewogs/Chiwogs and Thromdes/Demkhongs, including the
volunteer count at each level. Both endpoints are public, read-only, and use the
standard `ApiResponse` envelope. Dzongkhags, Gewogs and Chiwogs use their
location UUIDs in these responses. An unknown Dzongkhag ID returns 404.

Counts come from VMIS records at request time. National volunteers are active,
non-deleted users with a volunteer profile and Bhutan as their profile country.
Male and female subtotals use the corresponding profile gender; other or missing
gender values remain in the overall volunteer count. A Dzongkhag/Gewog/Chiwog
total rolls up the user's registered location through the active location tree.
Volunteers with no registered location appear only in the national total; a
Gewog's count can therefore exceed the sum of its Chiwog counts.

Organizations count active Bhutan organizations. Schools are active organizations
with type code `SCHOOL`. An active cluster is a distinct active organization with
an active, unended organization coordinator assignment held by an active user.
Coordinators count distinct active users with a current organization or
administrative-area assignment, so a person assigned twice is counted once in
the national total and once within each Dzongkhag where assigned. A national
event is published, `OPEN` or `COMPLETED`, and visible to all volunteers. A
Dzongkhag event is a published `OPEN` or `COMPLETED` event explicitly targeted to
that Dzongkhag. These are separate event scopes; the national figure is not the
sum of the Dzongkhag figures. The response contains aggregate numbers only.

Migration: `alembic/versions/20261004_0003_locations.py`, revision
`20261004_0003`, following `20260927_0002`. It adds composite country-local FKs,
coordinate/name/code checks and case-insensitive partial unique indexes for roots
and siblings. No extensions or country-specific database enums are required.
Migration `20261023_0046` removes the optional `locations.code` column and its
create/update and read fields. Country and location-type codes remain separate.
The migration discards existing location-code values; its downgrade restores an
empty nullable column and cannot recover them.

Unused countries, location types and locations have permission-protected DELETE
APIs. All foreign-key references block deletion, including inactive/historical
references and parent rules. There is no cascade or automatic detachment. Retain
referenced records using deactivation. Actor, timestamp and a before snapshot are
retained atomically in audit logs. Migration `20261008_0017` adds the delete
permissions and grants them to ADMIN; custom roles need explicit grants.

## Lifecycle and hierarchy rules

- Active nodes require active countries/types/parents. Country deactivation is
  blocked by active locations; type deactivation is blocked by active dependents.
- Parent deactivation with active children returns 409; `cascade=true` deactivates
  the subtree in one transaction. Reactivation proceeds explicitly from ancestors
  to children and does not automatically activate descendants.
- Parent level must be lower than child level. Multiple types can share a level.
  Without configured rules, increasing levels are allowed; once any country rules
  exist, every edge must be permitted. A type with an incoming rule cannot be a root.
- A first rule cannot invalidate existing edges. Used rules cannot be removed,
  including edges involving inactive nodes. Type order updates check existing
  edges and rules, including inactive records.
- Country ownership is immutable through PATCH. Parent changes use the separate
  move operation. Moves reject self-parenting, descendants, cycles and invalid
  type edges, and validate the resulting subtree depth.
- Every writer, including imports, locks its country with `FOR UPDATE`. This
  serializes concurrent hierarchy mutations within a country. Errors roll back;
  database conflicts return safe 409 responses without exposing stack traces.
  Deletion also locks the target row: foreign-key key-share locks serialize
  concurrent references from modules outside the country-lock protocol.
- Names are trimmed and compared case-insensitively within country/parent/type.
  Duplicate inactive names are also rejected. Internal whitespace is preserved.
- Maximum path: 64 nodes. Trees/descendants allow depth 1–10, default 3, and at
  most 1,000 total nodes including roots. Depth counts edges below the root.
  Overlarge trees return 409; callers should select a narrower root/depth.
- Tree reads issue one capped frontier query per level, never one query per node.
  Lists join countries/types without lazy loads; paths/cascade use bounded CTEs.

## Permissions and auth

Access tokens remain bearer tokens returned in JSON. Refresh tokens remain opaque
HttpOnly cookies scoped to `/api/v1/auth`. Disabled permissions no longer grant
access. `Permission` now includes non-null `module`, `is_active`, and `updated_at`,
with module and module/activity indexes. Backfill uses existing lower-case resource
prefixes, falling back to `system`; existing codes are unchanged.

The existing `resource.action` convention is retained. All 20 permissions are
assigned to the existing `ADMIN` role; `COORDINATOR`/`VOLUNTEER` receive none:

```text
locations.read
locations.read_inactive
locations.countries.create
locations.countries.update
locations.countries.activate
locations.countries.deactivate
locations.countries.delete
locations.types.create
locations.types.update
locations.types.activate
locations.types.deactivate
locations.types.delete
locations.parent_rules.manage
locations.areas.create
locations.areas.update
locations.areas.move
locations.areas.activate
locations.areas.deactivate
locations.areas.delete
locations.areas.bulk_manage
```

All admin reads require `locations.read`; inactive-data requests additionally need
`locations.read_inactive`. Admin lists default to active records; use
`include_inactive=true` for all or `is_active=false` for inactive records.
PATCH rejects activity flags, timestamps, IDs, ownership changes and parent_id.
Anonymous admin requests return 401; users missing permission receive 403.
The bulk permission is reserved: no HTTP bulk endpoint is exposed. The reusable
transactional `upsert_locations` importer uses normal validation for seeders.

## APIs

Responses use existing `{success, message, data}` wrappers, with `meta` for pages.
Errors preserve FastAPI's `{detail}` convention. Pagination: page 1, size 20,
maximum size 100. Search is a literal case-insensitive substring (SQL wildcard
characters are escaped). Sort options are whitelisted, with stable UUID tie breaks.

| Public prefix `/api/v1/locations` | GET endpoints |
| --- | --- |
| Countries | `/countries`, `/countries/{country_id}`, `/{country_id}/types` and `/{country_id}/hierarchy` under `/countries` |
| Areas | `/roots?country_id=…`, `/{location_id}/children`, `/{location_id}/path`, `/search?q=…` |

Public endpoints expose active country/type/node records only. Countries accept
`search`/`structured_only`; children accept `search`/`location_type_code`; search
accepts country/type/parent filters and limit 1–100. Paths return a country object
and root-to-leaf location summaries. Types are ordered by level/sort/name.

| Admin prefix `/api/v1/admin/locations` | Methods |
| --- | --- |
| `/countries`, `/countries/{country_id}` | GET/POST, GET/PATCH/DELETE |
| `/countries/{country_id}/activate`, `/deactivate` | POST |
| `/types`, `/types/{type_id}` | GET/POST, GET/PATCH/DELETE |
| `/types/{type_id}/activate`, `/deactivate` | POST |
| `/parent-rules` | GET (country required), POST |
| `/parent-rules/{parent_type_id}/{child_type_id}` | DELETE |
| Empty prefix, `/{location_id}` | GET/POST, GET/PATCH/DELETE |
| `/{location_id}/move` | POST `{ "parent_id": "uuid or null" }` |
| `/{location_id}/activate`, `/deactivate` | POST; deactivation accepts cascade |
| `/{location_id}/children`, `/descendants` | GET; inactive/depth options |
| `/tree` | GET; required country, optional root/depth/inactive |

Country sort: name/iso2/created_at; area sort: name/sort_order/created_at. Prefix
with `-` for descending order. Type filters: country/category/level/activity/search.
Area filters: country/type ID/type code/parent/activity/root-only/search. CORS now
permits PATCH/DELETE. OpenAPI is available at `/docs` and `/openapi.json`.

## Setup and seed commands

From `server/`, configure the existing `.env` from `.env.example`:

```powershell
uv sync --group dev
uv run alembic upgrade head
$env:ADMIN_EMAIL = 'admin@example.com'
$env:ADMIN_USERNAME = 'admin'
$env:ADMIN_PASSWORD = 'replace-with-a-strong-unique-password'
$env:ADMIN_FIRST_NAME = 'System'
$env:ADMIN_LAST_NAME = 'Administrator'
uv run python -m app.seeders.seed_rbac
uv run python -m app.seeders.seed_countries
uv run python -m app.seeders.seed_bhutan_locations
# Repeat each seed command to confirm zero newly created geography rows.
uv run uvicorn app.main:app --reload
```

Seeds preserve matched records and activation. The matching
admin password is preserved. Geography seeds commit once per command and roll
back on invalid records. Source codes are used only inside the checked-in workbook
to link parents and children; database locations are matched by name within their
type and parent. Renaming a seeded location can prevent a future seed from matching
it, so a rerun may fail for manual review. Expected clean counts: 249 countries, 5 Bhutan
types, 4 rules, 20 Dzongkhags, 205 Gewogs, 1,044 Chiwogs, 4 Thromdes and 25
Demkhongs. The rural hierarchy is Dzongkhag -> Gewog -> Chiwog, imported from the
supplied workbook. The urban hierarchy is Dzongkhag -> Thromde -> Demkhong
(Thromde Tshogpa Demkhong) for Thimphu, Phuentsholing, Gelephu and Samdrup
Jongkhar, from `bhutan_thromdes.json`. Thromde shares the Gewog level and Demkhong
the Chiwog level, so a profile's `location_id` may be either branch and rolls up to
its Dzongkhag. The network detail adds `thromdes`, `thromde_count` and
`demkhong_count`. No villages are imported. The seeder removes unused legacy Village
nodes, their type and unsupported parent rules atomically, with system audit entries. If any legacy node is still
referenced, the entire import fails and rolls back; migrate its references explicitly
before retrying. Unknown additional Bhutan types require manual review. Use `--dry-run` to validate and roll back before
applying. Provenance, refresh instructions and conflict behavior are documented
in `app/seeders/data/README.md`.

## Disposable verification

Pure schema tests need no DB. Integration tests require migrated PostgreSQL and
roll back an outer transaction; the independent-session concurrency test cleans
up its own rows. Never use an application database for TEST_DATABASE_URL.

```powershell
$env:PYTHONPATH = '.'
uv run python scripts/prepare_location_test_db.py
$env:DATABASE_URL = (Get-Content '.locations-test.env').Substring(13)
$env:TEST_DATABASE_URL = $env:DATABASE_URL
uv run alembic upgrade head
uv run python -m app.seeders.seed_bhutan_locations
uv run pytest -q -p no:cacheprovider
# This helper refuses any other DB and drops/recreates location tables:
uv run python scripts/verify_location_migrations.py
uv run python -m app.seeders.seed_bhutan_locations
uv run alembic check
```

The helper provisions `vmis_locations_validation` on local PostgreSQL. The
gitignored `.locations-test.env` contains connection credentials. Implementation
verification used PostgreSQL 17; the configured application DB was not migrated.

## Manual Postman test

Import `postman/VMIS_Locations.postman_collection.json` and the accompanying
environment. Set base_url (no trailing slash), admin_email, admin_password and an
unprivileged_access_token from an active user lacking location permissions.
For HTTP development, configure REFRESH_COOKIE_SECURE=false. Postman retains
refresh tokens in its cookie jar; login/refresh save data.access_token.

1. Run Auth, then Public Locations. Scripts discover Bhutan and Thimphu IDs, check
   20 Dzongkhags and retrieve types/hierarchy/path. Thimphu has 8 seeded Gewogs.
   Use paginated children reads for Gewogs/Chiwogs; the complete national tree
   exceeds the 1,000-node limit, so choose depth 1 or a specific Dzongkhag root.
2. On a disposable QA DB, run Countries, Types, Rules and Locations in folder order.
   Requests save the country/type/root/child IDs. ZZ/ZZZ is a QA placeholder, not
   seeded geography. All test names start with VMIS TEST.
3. Run validation requests: 401 anonymous, 403 unprivileged, 422 coordinates/depth,
   409 duplicates/cross-country parents/invalid hierarchy/cycles/used-rule removal.
4. Deactivate QA records. Rows remain available for historical references; rerunning
   Create QA Country deliberately returns 409. Reuse IDs or reset a disposable DB.

The 51 requests never mutate seeded Dzongkhags. Regenerate JSON with
`uv run python scripts/build_locations_postman.py` if the collection is edited.
