# Locations

VMIS works in Bhutan only. A location is a Dzongkhag, Gewog, Chiwog, Thromde or
Demkhong; there are no countries, and people are not asked for a nationality.

## Architecture

`app/modules/locations/` follows the existing async FastAPI/SQLAlchemy architecture:
one table per model, Pydantic schemas, query repositories, business services and
separate public/admin routers. Location types and parent rules describe one tree.
Other modules reference `locations.id` using restrictive foreign keys.

Tables: `location_types`, `location_type_parent_rules`, `locations`. The five type
codes and four parent rules are fixed in `app/modules/locations/bhutan.py`; names,
order and status stay editable.

## Public Bhutan network map

`GET /api/v1/locations/network` returns current national totals and one summary per
active Bhutan Dzongkhag. `GET /api/v1/locations/network/{dzongkhag_id}` returns
the selected Dzongkhag summary plus its active Gewogs/Chiwogs and Thromdes/Demkhongs, including the
volunteer count at each level. Both endpoints are public, read-only, and use the
standard `ApiResponse` envelope. Dzongkhags, Gewogs and Chiwogs use their
location UUIDs in these responses. An unknown Dzongkhag ID returns 404.

Counts come from VMIS records at request time. National volunteers are active,
non-deleted users with a volunteer profile.
Male and female subtotals use the corresponding profile gender; other or missing
gender values remain in the overall volunteer count. A Dzongkhag/Gewog/Chiwog
total rolls up the user's registered location through the active location tree.
Volunteers with no registered location appear only in the national total; a
Gewog's count can therefore exceed the sum of its Chiwog counts.

Organizations count active organizations. Schools are active organizations
with type code `SCHOOL`. An active cluster is a distinct active organization with
an active, unended organization coordinator assignment held by an active user.
Coordinators count distinct active users with a current organization or
administrative-area assignment, so a person assigned twice is counted once in
the national total and once within each Dzongkhag where assigned. A national
event is published, `OPEN` or `COMPLETED`, and visible to all volunteers. A
Dzongkhag event is a published `OPEN` or `COMPLETED` event explicitly targeted to
that Dzongkhag. These are separate event scopes; the national figure is not the
sum of the Dzongkhag figures. The response contains aggregate numbers only.

Migration `20270102_0185` removed countries and nationality. It clears addresses
outside Bhutan, records "I don't have a CID" for people of another nationality who
were never asked, and stops without changes while an Organization / Institution or a
request is outside Bhutan. Its downgrade is refused: restore a backup instead.
Coordinates, names and codes have database checks, and names are unique within a
parent and type through two partial indexes, one for Dzongkhags and one for the rest.

Unused location types and locations can be deleted with their own permissions. Every
foreign-key reference blocks deletion, including inactive and historical records and
parent rules. Nothing is cascaded or detached. Deactivate records that are in use.
The audit log keeps who deleted a record, when, and its last values.

## Lifecycle and hierarchy rules

- Only Dzongkhags have no parent. Every other location needs a parent of the type
  that the parent rules allow.
- Active locations require an active type and parent. Type deactivation is blocked by
  active locations of that type.
- Parent deactivation with active children returns 409; `cascade=true` deactivates
  the subtree in one transaction. Reactivation proceeds explicitly from ancestors
  to children and does not automatically activate descendants.
- Parent level must be lower than child level. Gewog and Thromde share a level, and
  so do Chiwog and Demkhong.
- A first rule cannot invalidate existing edges. Used rules cannot be removed,
  including edges involving inactive nodes. Type order updates check existing
  edges and rules, including inactive records.
- Parent changes use the separate move operation, not PATCH. Moves reject self-parenting, descendants, cycles and invalid
  type edges, and validate the resulting subtree depth.
- Every writer, including the seeder, first takes one transaction advisory lock
  (`lock_locations`), so moves, rule changes and status changes run one after
  another. Two moves checked at the same time could otherwise create a loop. Errors roll back;
  database conflicts return safe 409 responses without exposing stack traces.
  Deletion also locks the target row: foreign-key key-share locks serialize
  concurrent references from modules outside the location lock.
- Names are trimmed and compared case-insensitively within parent and type.
  Duplicate inactive names are also rejected. Internal whitespace is preserved.
- Maximum path: 64 nodes. Trees/descendants allow depth 1–10, default 3, and at
  most 1,000 total nodes including roots. Depth counts edges below the root.
  Overlarge trees return 409; callers should select a narrower root/depth.
- Tree reads issue one capped frontier query per level, never one query per node.
  Lists join types without lazy loads; paths/cascade use bounded CTEs.

## Permissions and auth

Access tokens remain bearer tokens returned in JSON. Refresh tokens remain opaque
HttpOnly cookies scoped to `/api/v1/auth`. Disabled permissions no longer grant
access. `Permission` now includes non-null `module`, `is_active`, and `updated_at`,
with module and module/activity indexes. Backfill uses existing lower-case resource
prefixes, falling back to `system`; existing codes are unchanged.

Routes check `locations.*` operation codes. Roles receive them through the
**Catalogs** permissions; see [permissions](../../docs/PERMISSIONS.md).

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
| Hierarchy | `/hierarchy`: active types in order, and the parent rules |
| Locations | `/roots`, `/areas?location_type_code=…`, `/{location_id}/children`, `/{location_id}/path`, `/search?q=…` |
| Map | `/network`, `/network/{dzongkhag_id}` |

Public endpoints expose active records only. Children accept `search` and
`location_type_code`; search accepts type and parent filters and limit 1–100. Paths
return the locations from the Dzongkhag down. Types are ordered by level/sort/name.

| Admin prefix `/api/v1/admin/locations` | Methods |
| --- | --- |
| `/types`, `/types/{type_id}` | GET/POST, GET/PATCH/DELETE |
| `/types/{type_id}/activate`, `/deactivate` | POST |
| `/parent-rules` | GET, POST |
| `/parent-rules/{parent_type_id}/{child_type_id}` | DELETE |
| Empty prefix, `/{location_id}` | GET/POST, GET/PATCH/DELETE |
| `/{location_id}/move` | POST `{ "parent_id": "uuid or null" }` |
| `/{location_id}/activate`, `/deactivate` | POST; deactivation accepts cascade |
| `/{location_id}/children`, `/descendants` | GET; inactive/depth options |
| `/tree` | GET; optional root/depth/inactive |

Location sort: name/sort_order/created_at. Prefix with `-` for descending order. Type
filters: category/level/activity/search. Location filters: type ID/type code/parent/
activity/root-only/search. OpenAPI is available at `/docs` and `/openapi.json`.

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
uv run python -m app.seeders.seed_bhutan_locations
# Repeat each seed command to confirm zero newly created geography rows.
uv run uvicorn app.main:app --reload
```

Seeds preserve matched records and activation. The matching
admin password is preserved. Geography seeds commit once per command and roll
back on invalid records. Source codes are used only inside the checked-in workbook
to link parents and children; database locations are matched by name within their
type and parent. Renaming a seeded location can prevent a future seed from matching
it, so a rerun may fail for manual review. Expected clean counts: 5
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
before retrying. Unknown additional types require manual review. Use `--dry-run` to validate and roll back before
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
uv run alembic check
```

The helper provisions `vmis_locations_validation` on local PostgreSQL. The
gitignored `.locations-test.env` contains connection credentials.

## Trying the API

The **Locations** folder of the Bruno collection in `server/vmis-api-docs` covers the
public and admin requests in run order, with the expected errors. Its Docs tab
describes the setup and variables.
