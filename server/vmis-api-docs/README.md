# VMIS API documentation for Bruno

## Announcements

The **Announcements** folder covers draft creation and editing, immediate/scheduled publication, rescheduling, cancellation, archiving, audience-filtered reads, and private attachment upload/download. See the [Announcement API contract](announcements/README.md). Run through migration `20261012_0027`, use an account with the relevant `announcements.*` permissions for management requests, and keep signed storage transfers free of VMIS bearer credentials.

## Resource Library

The **Resource Library** folder covers management and role-filtered listing, detail, Draft/Active creation, update, private attachment upload/download, archive, restore, and an unauthenticated rejection check. See the [Resource Library contract](../docs/resources.md). Apply migration `20261011_0025`; no permanent-delete request exists.

## Notifications and Celery

[Notifications API](notifications/README.md) contains own-inbox/read/dismiss/preferences/SSE and authorized admin sending for in-app only, email only or both, with separate email copy when needed. Existing **Emails** admin requests remain compatible. See [Celery/Redis setup and architecture](../docs/notifications.md) for managed API startup, standalone workers/Beat, templates, retention and migration prerequisites.

## Account settings

The **Account Settings** folder documents the authenticated own-account summary, personal/volunteer profile updates and private avatar upload/display/removal used by `/dashboard/settings`. The **auth / Change Password** request documents current-password verification, lockout, atomic audit and credential revocation used by the Security tab. **auth / Me** includes split/full names and nullable avatar_file_id for account navigation. See [Account settings API](account%20settings/README.md) for the endpoint map, permissions and avatar migration/deployment prerequisites.

Open this directory as a collection in Bruno. The collection uses native
OpenCollection YAML, matching the existing requests. The **Locations** folder
contains 58 runnable requests covering all 36 location operations, plus login,
current-user, refresh and logout helpers. Every request has Markdown documentation
in its **Docs** tab: purpose, permissions, prerequisites, all supported parameters,
JSON fields, examples, response shape and errors.

The existing `auth` and `users` folders are present. Older implementation notes
refer to Postman exports, but `server/postman/` is absent in this checkout;
the checked-in runnable collection is Bruno/OpenCollection YAML.

## GNH, SDG, and Focus Areas

The **GNH Pillars**, **SDGs**, and **Focus Areas** folders contain authenticated
catalog CRUD requests. Lists support search, active-state filtering, pagination,
and catalog ordering; these APIs do not expose internal codes or SDG goal numbers. See the [shared API contract](../docs/gnh-sdg-api.md)
and [implementation report](../docs/gnh-sdg-implementation-report.md) for ERD
fields, permissions, payloads, lifecycle, errors, and migration setup.
Each folder documents the Login/Me workflow and points to **auth** and **roles and permissions** for granting the required catalog permission codes. The `Focus
Areas` API backs the existing Focus Areas screen; the ERD does not define a
separate focus-area-type lookup.

## Events

The **Events** folder contains Bruno requests for creating a draft, listing and
retrieving events, submitting for approval, and reviewing a pending event. The
API also supports draft updates, cancellation, archive, and draft deletion. See
[Events API](events/README.md) and the complete contract in
[server/docs/events-api.md](../docs/events-api.md). Registration, attendance,
and volunteer-hour tracking are outside this management API.

## Files setup

The **Files** folder adds 47 documented requests for private single/multipart
uploads, direct binary transfers, verification, downloads, authorization failures,
abort, logical deletion and administrative purge. See the local
[Files API reference](files/README.md) for the endpoint catalog, permissions,
response contracts and request links. The Files folder Docs display that same guide;
see [storage.md](../docs/storage.md) for IAM, CORS and backend configuration.

1. Configure storage in the backend `.env`, migrate and run the RBAC seeder as
   described in storage.md. Use dedicated bucket-scoped credentials.
2. From `server/`, run `uv run python scripts/prepare_file_upload_samples.py`.
   This creates a valid 608-byte PDF, a 9 MiB PDF and 8 MiB/1 MiB part slices in
   gitignored `tmp/files-samples/`.
3. Open this collection and select **files local**. Set `admin_email` and the
   secret `admin_password`. The complete demonstration uses ADMIN for purge/health;
   ordinary seeded users can exercise their own-file operations.
4. Check binary file paths in the environment/Body tab. Defaults are relative to
   this collection directory; choose the generated absolute paths if your client
   resolves them differently. Match sample sizes and part size to the running server.
5. Run **01 Authentication and Health**, **02 Single Upload**, **03 Multipart Upload**
   and **04 Abort** in order. Single PUT sends every returned required header;
   multipart PUTs capture ETags. These transfers go directly to RustFS without VMIS
   bearer auth. Refresh the access token with the cookie-jar helper when necessary.
6. Run **05 Validation and Access** before cleanup if you want the failure examples.
   Its other-user cases require a valid secret `other_access_token` from a different
   account without `files.view_all`/`files.manage`. Skip those two when unavailable;
   a missing/expired token does not demonstrate ownership denial.
7. Run **06 Cleanup** after validation. If you skipped the whole Validation folder,
   also skip its pending-file delete/purge requests because `pending_file_id` was
   never created. Logical deletion retains bytes; purge needs `files.manage`, and
   staging cleanup waits for signatures to expire plus grace.

**99 Manual Expiration** is deliberately outside the normal run. Create a separate
single session, wait beyond its `session_expires_at`, set `expired_upload_session_id`
and send that request. It asserts an actual expiry message, not just a missing-object 409. Select the intended folders in the runner instead of running the whole collection.
Signed URLs, tokens and captured IDs remain runtime variables; do not export them.

The historical `../postman/VMIS_Files.postman_collection.json` export and environment
are not included in this checkout. Use the Bruno Files requests and select the
prepared binary files; multipart slices are not JSON/form uploads.

## Locations setup

1. In Bruno, choose **Open Collection** and select `server/vmis-api-docs`.
2. Select the **locations local** environment.
3. Set `admin_email` and the secret `admin_password` locally to an active account
   with location permissions. Passwords and tokens are intentionally not stored
   in these files.
4. Send **Locations â†’ 01 Authentication â†’ Admin Login**. It saves the access JWT
   as the runtime variable `access_token`; subsequent admin requests use it.
5. Send **Me** to inspect permissions. Bruno's cookie jar stores the opaque
   HttpOnly refresh token; **Refresh using cookie jar** rotates it and replaces
   `access_token`. Keep cookies enabled.
6. Run the public examples independently, or run the numbered Locations folders
   in order for the complete QA workflow below. Select the **Locations** folder
   in the runner, so unrelated existing collection requests are not included.

`base_url` already includes `/api/v1`: `http://localhost:8000/api/v1`.
`api_origin` is only `http://localhost:8000`, without an API path. Login, refresh
and logout send it as `Origin`; supplied origins must be allowed by the server.
Change both variables when switching host or port. Do not add a second `/api/v1`
to individual URLs.

Requests use a 30-second timeout and do not follow redirects. Check **Tests** for
the expected status and response assertions. Before-request scripts report
missing credentials, tokens or IDs; after-response scripts save values only from
successful responses and clear a failed capture. Configure the runner to stop on
errors or failed tests before continuing with dependent operations.

## Server preparation

From `server/`, configure `.env` from `.env.example` for the database you intend
to use. The full mutation workflow creates synthetic QA data; use a disposable
database for it. See [location setup and architecture](../docs/locations.md) for
the complete setup, database verification and seeding details.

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
uv run uvicorn app.main:app --reload
```

Use the same administrator credentials in Bruno. The RBAC seed assigns the
location permissions to ADMIN; it preserves an existing administrator password.
The public examples discover Bhutan by ISO2 `BT` and Thimphu by name, so UUIDs
do not need to be copied from a database. The supplied geography contains the
20 Dzongkhags, 205 Gewogs and 1,044 Chiwogs with Dzongkhag -> Gewog -> Chiwog
relationships. Thimphu has 8 seeded Gewogs. Thromdes are excluded. Use
`uv run python -m app.seeders.seed_bhutan_locations --dry-run` before applying.

Interactive server-generated schemas are also available at
`http://localhost:8000/docs` and `http://localhost:8000/openapi.json`.

## Ordered QA workflow

| Folder                          | What it exercises                                                                                                             | Prerequisite                                         |
| ------------------------------- | ----------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------- |
| 01 Authentication               | Login, current user, cookie-based refresh                                                                                     | Active administrator credentials                     |
| 02 Public Locations             | Countries, types, hierarchy, roots, children, path, search                                                                    | Country and Bhutan seeds                             |
| 03 Admin Countries              | List/create/get/PATCH/deactivate/activate a synthetic `ZZ` / `ZZZ` country                                                    | Administrator token                                  |
| 04 Admin Location Types         | List, create REGION and LOCALITY, get/PATCH/deactivate/activate                                                               | `country_id`                                         |
| 05 Parent Rules                 | List, create, remove unused rule, restore REGION â†’ LOCALITY                                                                 | Both type IDs; no QA nodes yet                       |
| 06 Admin Locations              | List, create two roots and a child, get/PATCH, move to the alternate root and back, children/tree/descendants, leaf lifecycle | QA country, types and restored rule                  |
| 07 Validation and Authorization | Expected 401, 403, 409 and 422 cases                                                                                          | Active QA nodes; unprivileged token for the 403 case |
| 08 Cleanup                      | Cascade-deactivate the QA subtree, deactivate alternate root and country, logout                                              | QA IDs and administrator token                       |

The create requests capture IDs automatically. To call an operation individually,
run its prerequisite discovery/creation requests first or set the corresponding
UUID variable in your local environment. A full run expects the synthetic ISO2
`ZZ` and ISO3 `ZZZ` to be unused. These are test placeholders, not seeded real
countries. The requests read seeded Bhutan records and mutate only the QA country.

Cleanup retains inactive records because there is no master-data hard-delete API.
Repeating creation with `ZZ` / `ZZZ` therefore returns **409**, even after cleanup.
For another full creation run, reset the disposable database or choose a different
unused pair of two-letter/three-letter QA codes in the Create Country request.
Public requests can be repeated without creating data.

For **User without permission rejected**, set the secret
`unprivileged_access_token` to an access JWT obtained by logging in as an active
account without `locations.areas.create`. Keep the administrator runtime token
separate. The validation request explicitly uses the unprivileged token and
expects **403**. A missing, invalid or expired token cannot demonstrate permission
denial: it gives **401**. If that account is unavailable, skip only this example;
do not interpret the skipped assertion as a passing check.

The negative examples deliberately expect errors. They do not create records:
out-of-range coordinates, duplicate sibling names, a cross-country parent,
same-level parenting, a cycle, parent deactivation without cascade, removal of a
used rule and excessive tree depth are rejected.

## Variables

| Variable                    | Source and use                                                   |
| --------------------------- | ---------------------------------------------------------------- |
| `base_url`                  | Environment; API prefix including `/api/v1`                      |
| `api_origin`                | Environment; origin without `/api/v1` for cookie-auth requests   |
| `admin_email`               | Locally configured administrator email                           |
| `admin_password`            | Bruno secret; locally configured administrator password          |
| `unprivileged_access_token` | Bruno secret; only the permission-denial example uses this token |
| `access_token`              | Runtime; Admin Login / Refresh capture it; Logout removes it     |
| `bt_country_id`             | Runtime; public country discovery finds ISO2 `BT`                |
| `bt_root_id`                | Runtime; public roots discovery finds Thimphu                    |
| `country_id`                | Runtime; Create QA-only Country                                  |
| `location_type_id`          | Runtime; Create Root Type (REGION)                               |
| `child_type_id`             | Runtime; Create Child Type (LOCALITY)                            |
| `root_location_id`          | Runtime; Create Root                                             |
| `alternate_root_id`         | Runtime; Create Alternate Root                                   |
| `child_location_id`         | Runtime; Create Child                                            |

The password and unprivileged token are declared with `secret: true`; enter their
values in Bruno's local secret storage. Access tokens and captured IDs are set
with `bru.setVar`, not written to the collection environment. The refresh token
is never placed in an environment variable or JSON body.

## Response contracts and common controls

Successful responses use:

```json
{
  "success": true,
  "message": null,
  "data": {}
}
```

`data` may be an object, array or null depending on the operation. Country, type
and location creation return **201**; other successful requests return **200**.
Removing an unused parent rule returns **200** with `data: null`, not 204.
Authentication responses include a descriptive message.

Paginated lists additionally contain:

```json
{
  "meta": {
    "page": 1,
    "page_size": 20,
    "total_items": 1,
    "total_pages": 1,
    "has_next": false,
    "has_previous": false
  }
}
```

Pagination defaults to `page=1`, `page_size=20`; maximum page size is 100.
Public country-type lists, parent-rule lists, hierarchy, paths, trees, descendants and public
search have their own array/object shapes rather than pagination; see their Docs.
Search matches literal case-insensitive substrings. Country sort supports
`name`, `iso2`, `created_at`; location sort supports `name`, `sort_order`,
`created_at`. Prefix a sort with `-` for descending order.

Every supported query parameter appears in each request's Params tab. Parameters
used by the example are enabled; optional filters are disabled until you choose
them. Public children/search use `location_type_code`; admin children use
`type_code`, and admin location listing also accepts `location_type_id`.

Errors follow FastAPI's `detail` contract:

| Status | Meaning                                                                            |
| ------ | ---------------------------------------------------------------------------------- |
| 401    | Missing/invalid/expired bearer token, login credentials or refresh session         |
| 403    | Missing permission, inactive-data access denied or invalid supplied Origin         |
| 404    | Referenced geography absent, or inactive geography hidden by public access         |
| 409    | Duplicate, invalid hierarchy/lifecycle, in-use configuration or traversal conflict |
| 422    | UUID, JSON field, range, required-input or query validation error                  |

Business/auth errors have `{"detail": "reason"}`; validation errors have
`{"detail": [{"loc": ["body", "field"], "msg": "reason", "type": "..."}]}`.
Error responses do not use the success envelope.

## Permissions and hierarchy rules

All admin reads require `locations.read`. Reading inactive records additionally
requires `locations.read_inactive`; use `include_inactive=true` for all records
or `is_active=false` for inactive list results. Public APIs expose only active
country/type/location records.

| Operation                                              | Permission                                                                   |
| ------------------------------------------------------ | ---------------------------------------------------------------------------- |
| Country create / PATCH / activate / deactivate         | `locations.countries.create` / `.update` / `.activate` / `.deactivate`       |
| Type create / PATCH / activate / deactivate            | `locations.types.create` / `.update` / `.activate` / `.deactivate`           |
| Parent-rule create / remove                            | `locations.parent_rules.manage`                                              |
| Location create / PATCH / move / activate / deactivate | `locations.areas.create` / `.update` / `.move` / `.activate` / `.deactivate` |

`locations.areas.bulk_manage` is reserved; there is no bulk HTTP endpoint.

- Parent/child country ownership must match. A parent's type level must be lower
  than its child's. Once a country has rules, every edge must match a rule.
  A type with an incoming rule cannot be used for a root.
- Active nodes require active country, type and parent. Country/type deactivation
  is blocked by active dependent locations.
- Deactivating a parent with active children returns 409 unless `cascade=true`.
  Cascading deactivation is atomic. Activation is explicit and does not reactivate
  descendants automatically.
- PATCH preserves omitted fields; use separate move and lifecycle endpoints for
  parent/activity changes. Only the nullable fields documented on a PATCH request
  can be cleared with explicit null. Unknown body fields are rejected.
- Names are trimmed and unique case-insensitively within country/parent/type,
  including inactive records. Moves reject cycles, self-parenting, incompatible
  edges and excessive resulting path depth.
- Coordinates permit up to six decimal places: latitude -90..90, longitude
  -180..180. Country ISO codes and type codes are normalized to uppercase.
- Tree and descendant depth counts edges below the root: default 3, range 1..10.
  Results are capped at 1,000 total nodes including roots. Choose a narrower
  root/depth after a 409 traversal-limit response. Stored paths allow 64 nodes.

## Endpoint coverage

Public prefix: `/api/v1/locations` (no bearer token).

| Method | Path                                | Request folder      |
| ------ | ----------------------------------- | ------------------- |
| GET    | `/countries`                        | 02 Public Locations |
| GET    | `/countries/{country_id}`           | 02 Public Locations |
| GET    | `/countries/{country_id}/types`     | 02 Public Locations |
| GET    | `/countries/{country_id}/hierarchy` | 02 Public Locations |
| GET    | `/roots`                            | 02 Public Locations |
| GET    | `/search`                           | 02 Public Locations |
| GET    | `/{location_id}/children`           | 02 Public Locations |
| GET    | `/{location_id}/path`               | 02 Public Locations |

Admin prefix: `/api/v1/admin/locations` (permission-protected bearer access).

| Method     | Path                                                                     | Request folder          |
| ---------- | ------------------------------------------------------------------------ | ----------------------- |
| GET, POST  | `/countries`                                                             | 03 Admin Countries      |
| GET, PATCH | `/countries/{country_id}`                                                | 03 Admin Countries      |
| POST       | `/countries/{country_id}/activate`, `/countries/{country_id}/deactivate` | 03 Admin Countries      |
| GET, POST  | `/types`                                                                 | 04 Admin Location Types |
| GET, PATCH | `/types/{type_id}`                                                       | 04 Admin Location Types |
| POST       | `/types/{type_id}/activate`, `/types/{type_id}/deactivate`               | 04 Admin Location Types |
| GET, POST  | `/parent-rules`                                                          | 05 Parent Rules         |
| DELETE     | `/parent-rules/{parent_type_id}/{child_type_id}`                         | 05 Parent Rules         |
| GET, POST  | Empty suffix                                                             | 06 Admin Locations      |
| GET, PATCH | `/{location_id}`                                                         | 06 Admin Locations      |
| POST       | `/{location_id}/move`                                                    | 06 Admin Locations      |
| POST       | `/{location_id}/activate`, `/{location_id}/deactivate`                   | 06 Admin Locations      |
| GET        | `/{location_id}/children`, `/{location_id}/descendants`                  | 06 Admin Locations      |
| GET        | `/tree`                                                                  | 06 Admin Locations      |

Auth prefix `/api/v1/auth`: POST `/login`, GET `/me`, POST `/refresh` in
01 Authentication; POST `/logout` in 08 Cleanup so the runner retains its token
throughout the mutation workflow.

## Further reading

- [Backend location documentation](../docs/locations.md)
- [Implementation report](../docs/locations-implementation-report.md)
- [Seed data sources and gaps](../app/seeders/data/README.md)
- [Bruno YAML and scripting reference](https://github.com/bruno-collections/ai-assistant-prompts/blob/main/prompts/general/bruno-ai-context.md)

## Onboarding requests

Select **onboarding local** and open **Onboarding** for the API reference and
scenarios Aâ€“G. Set account credentials locally; login requests capture separate
Volunteer, applicant, Admin and Cluster Coordinator bearer variables. Select
organization type/location UUIDs from public discovery and upload documents through
the existing Files requests with the required domain purpose. Details and policy
defaults are in [onboarding.md](../docs/onboarding.md).

## Email delivery

The **Emails** folder has Admin queue statistics, job inspection, failed-job retry
and queued-job cancellation. Use **onboarding local** and its Admin login. Configure
Google SMTP and choose API-managed or separate delivery using [email.md](../docs/email.md).

## Geography deletion

Locations / **99 Manual Deletion** documents country, location type and location DELETE APIs. Exclude that manual folder from normal QA runs. Deletion requires separate delete permissions, blocks all active and historical references with HTTP 409, and retains an atomic audit snapshot. Bhutan uses only Dzongkhag -> Gewog -> Chiwog; run the explicit seeder to remove unused legacy Village/Thromde configuration safely.

## Badge and Milestone Rules

[Badge Rules API](<badge rules/README.md>) documents recognition definitions/rules, measurement and recipient constraints, dates, status permissions, and private PNG/SVG artwork. The native Bruno folder contains eight management requests and two optional artwork-upload requests. Apply migration `20261008_0020` and install the updated server dependencies. This module configures rules; it does not issue awards or certificates automatically.

## Event Type, Skill, and Occupation Management

Authenticated catalog APIs are documented in [Event Types](<event types/README.md>) and [Skills](skills/README.md), with six runnable Bruno requests per catalog: list, create, get, update, status, and delete. Apply migration `20261008_0018` before using these endpoints. Each action has a separate permission; existing ADMIN roles receive the grants in the migration.

[Occupations](occupations/README.md) provides the same six operations with its own read/create/update/deactivate/delete permissions. Migration `20261008_0019` adds the occupation catalog and grants those permissions to the existing ADMIN role. The folder contains full contracts and runnable Bruno requests using the shared bearer token.
