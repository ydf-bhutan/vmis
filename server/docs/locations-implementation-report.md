# Locations implementation report

Historical verification snapshot from 2026-10-05. The 2026-10-08 workbook import
replaces the earlier incomplete Bhutan seed: 20 Dzongkhags, 205 Gewogs and
1,044 Chiwogs, with 3 types/2 rural parent rules on new installations. See
[the current seed provenance and commands](../app/seeders/data/README.md).

Verified on 2026-10-05 against **local PostgreSQL 17**, database
`vmis_locations_validation`. The configured application database was not migrated
or seeded. Existing client work and API-development edits were preserved.

| Deliverable | Result |
| --- | --- |
| A. Architecture | Async layered locations module: models, schemas, repositories, services, public/admin routers; country-configurable type rules and hierarchical nodes. |
| B. Tables | `countries`, `location_types`, `location_type_parent_rules`, `locations`; restrictive FKs, composite country consistency constraints, coordinate/code/name checks and sibling/root unique indexes. |
| C. Migration | `alembic/versions/20261004_0003_locations.py`, revision `20261004_0003`, following `20260927_0002`. Historical migrations unchanged. |
| D. Permission model | Added non-null `module`, `is_active`, `updated_at`; module indexes; backfilled recognized code prefixes or `system`; disabled permissions excluded from effective authorization. |
| E. New permissions | 17 using the existing dot-separated convention: read/read_inactive; country/type/area create, update, activate, deactivate; parent_rules.manage; areas.move; reserved areas.bulk_manage. Exact list in `locations.md`. |
| F. Roles | Existing `ADMIN` receives all 17; confirmed by database query. `COORDINATOR` and `VOLUNTEER` receive no new grants. No new admin role. |
| G. APIs | 8 public and 25 admin operations under `/api/v1/locations` and `/api/v1/admin/locations`. Countries, types, rules, roots, children, search, paths, moves, lifecycle, bounded tree/descendants. Every admin operation verified to reject anonymous/unprivileged users. |
| H. Seeders | Existing `seed_rbac` extended; new `seed_countries`, `seed_bhutan_locations`; reusable transactional `upsert_locations` importer. Each CLI seeder was run twice. |
| I. Official sources | GovTech-hosted Royal Government Data Standards, section 1, pages 2–3, for Dzongkhag names/codes; DLGDM CEP page and ECB 2021 notification for corroboration/conflict analysis. Exact URLs below and full provenance in `app/seeders/data/README.md`. Countries use the pycountry/Debian ISO snapshot. |
| J. Seed counts | 249 countries; Bhutan: 5 types, 6 rules, 20 Dzongkhags; 0 Gewog, Thromde, Chiwog or Village nodes. Reruns created zero additional geography rows. Country/type/parent mismatches and active children under inactive parents: zero. |
| K. Tests | `tests/test_location_schemas.py`, `tests/test_locations_integration.py`: validation, CRUD, country/type consistency, rules, duplicate roots/siblings, moves/cycles, lifecycle/cascade, paths/search/filtering/pages, traversal limits/query counts, disabled permissions, all admin route guards, real login/cookie contract, seed idempotency/rollback, concurrency, OpenAPI and the 51-request Postman flow. |
| L. Results | Full backend suite: **71 passed**, including existing auth tests. Ruff checks/formatting passed for changed Python files. Mypy passed for 41 files covering locations, permissions and seeders, with untyped bodies checked. Alembic upgrade, safe downgrade/upgrade and legacy permission backfills passed. `alembic check`: no drift. Mapper configuration/OpenAPI import passed with warnings treated as errors. Postman JavaScript syntax valid for all 51 scripts. |
| M. Postman | `postman/VMIS_Locations.postman_collection.json`, plus `VMIS_Locations.postman_environment.json`; 51 requests, status/envelope/ID-capture scripts, no bundled secrets. Manual sequence in `locations.md`. |
| N. Assumptions | Positive increasing type levels; configured incoming rules prohibit roots of that type; inactive edges also protect rules/order; 64-node maximum paths; trees depth 1–10 and 1,000-node maximum; names normalize outer whitespace/case only. Insert-preserving seeds do not overwrite administrator edits. Bulk HTTP API omitted; importer and reserved permission supplied. |
| O. Unseeded data | Complete current 205-Gewog mapping and reliable comprehensive villages could not be verified. No Gewogs, urban nodes, Chiwogs or villages fabricated. Older government list includes Thimphu Thromde among 206 Gewogs; NSB/ECB full-table downloads were inaccessible. Corrupted extracted local-language glyphs and unknown coordinates were not imported. |
| P. Next steps | Apply migration and explicit seeds to the intended deployment database; obtain/review the authoritative 205-Gewog mapping; integrate cascading selects using public hierarchy/children endpoints; add address/event/organization references only in later modules. |

Official source links:

- Royal Government Data Standards, hosted by GovTech:
  <https://tech.gov.bt/wp-content/uploads/2024/09/data_standards.pdf>
- Department of Local Governance and Disaster Management:
  <https://www.dlgdm.gov.bt/cep>
- Election Commission's 2021 notification:
  <https://www.ecb.bt/local-government-elections-2021-third-local-government-elections-under-the-constitution-of-the-kingdom-of-bhutan/>

The API's existing response/pagination/auth conventions were retained. An existing
RBAC model omitted the permission-side index already created by migration 0002;
the metadata declaration now matches that index. Browser CORS was extended for
the required PATCH/DELETE methods. No unrelated module was rewritten.

Validation limitations: Postman requests were exercised through FastAPI's ASGI
transport with real PostgreSQL; the Postman desktop UI/runner was not opened.
Two deprecation warnings originate in the existing FastAPI/Starlette TestClient
stack. The configured application DB/deployment remains outside this verification.

Executable setup, seed commands, API details and manual Postman steps:
[locations.md](locations.md). Dataset provenance and conflict details:
[seed data README](../app/seeders/data/README.md).
