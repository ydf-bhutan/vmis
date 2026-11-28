# GNH Pillars, SDGs, and Focus Areas API

This guide covers the authenticated catalogs used by the dashboard screens for GNH pillars, Sustainable Development Goals, and Focus Areas. Focus Areas are entries from the ERD `focus_areas` table; there is no separate Focus Area Type table.

## Authentication and role access

All endpoints require an active user and a bearer access token. In Bruno, open `server/vmis-api-docs`, select the catalog folder environment, and run **auth → Login**. The request saves `access_token`; **auth → Me** confirms the signed-in account and its permissions. The refresh-cookie flow and token lifecycle are documented in [auth folder docs](../vmis-api-docs/auth/folder.yml).

The required permission codes are listed below. Migration `20261009_0023` grants the five permissions for each catalog to `ADMIN`. For other roles, use **roles and permissions → List Permissions** to get permission IDs, **Get Role** to inspect the role, and **Update Role Permissions** to replace its permission set. These workflows and their authorization rules are in [roles and permissions folder docs](../vmis-api-docs/roles%20and%20permissions/folder.yml). Permissions are system-defined; the catalog APIs do not create roles or permissions.

| Catalog | Read | Create | Update | Activate/deactivate | Delete |
| --- | --- | --- | --- | --- | --- |
| GNH Pillars | `gnh_pillars.read` | `gnh_pillars.create` | `gnh_pillars.update` | `gnh_pillars.deactivate` | `gnh_pillars.delete` |
| SDGs | `sdgs.read` | `sdgs.create` | `sdgs.update` | `sdgs.deactivate` | `sdgs.delete` |
| Focus Areas | `focus_areas.read` | `focus_areas.create` | `focus_areas.update` | `focus_areas.deactivate` | `focus_areas.delete` |

## Endpoints

All routes use the `/api/v1` prefix. List and detail GETs require the catalog's `.read` permission. The remaining action permissions are shown in the table.

| Method | Path | Permission | Success |
| --- | --- | --- | --- |
| GET | `/gnh-pillars` | `gnh_pillars.read` | 200, paginated |
| POST | `/gnh-pillars` | `gnh_pillars.create` | 201, created record |
| GET | `/gnh-pillars/{id}` | `gnh_pillars.read` | 200, record |
| PUT | `/gnh-pillars/{id}` | `gnh_pillars.update` | 200, updated record |
| PATCH | `/gnh-pillars/{id}/status` | `gnh_pillars.deactivate` | 200, updated record |
| DELETE | `/gnh-pillars/{id}` | `gnh_pillars.delete` | 200, `data: null` |
| GET | `/sdgs` | `sdgs.read` | 200, paginated |
| POST | `/sdgs` | `sdgs.create` | 201, created record |
| GET | `/sdgs/{id}` | `sdgs.read` | 200, record |
| PUT | `/sdgs/{id}` | `sdgs.update` | 200, updated record |
| PATCH | `/sdgs/{id}/status` | `sdgs.deactivate` | 200, updated record |
| DELETE | `/sdgs/{id}` | `sdgs.delete` | 200, `data: null` |
| GET | `/focus-areas` | `focus_areas.read` | 200, paginated |
| POST | `/focus-areas` | `focus_areas.create` | 201, created record |
| GET | `/focus-areas/{id}` | `focus_areas.read` | 200, record |
| PUT | `/focus-areas/{id}` | `focus_areas.update` | 200, updated record |
| PATCH | `/focus-areas/{id}/status` | `focus_areas.deactivate` | 200, updated record |
| DELETE | `/focus-areas/{id}` | `focus_areas.delete` | 200, `data: null` |

## Fields and lifecycle

Create and replace requests accept `name` and optional plain-text `description`:

```json
{
  "name": "No Poverty",
  "description": "End poverty in all its forms."
}
```

Names are required, trimmed, 1-255 characters, and unique case-insensitively, including inactive records. Descriptions are nullable, trimmed plain text up to 10,000 characters. New records are active. Use `PATCH .../{id}/status` with `{"is_active": false}` or `true` to change availability; PUT replaces the editable name/description fields and does not change the identifier.

All three APIs accept and return catalog records without exposing a code or goal number. Create and replace accept name and description. Responses return `id`, `name`, `description`, and `is_active`; Focus Areas also return `created_at` and `updated_at`. The existing database columns remain internal storage fields and are not part of the API contract.

## List parameters and response

List endpoints accept `page` (default 1), `page_size` (default 20, maximum 100), `search` (case-insensitive substring over name and description), `is_active` (`true` or `false`), `sort_by` (`name`, `status`, or `created_at`; default `name`), and `sort_order` (`asc` or `desc`).

Successful responses use `{ "success": true, "message": null, "data": ... }`. Paginated responses also contain `meta` with `page`, `page_size`, `total_items`, `total_pages`, `has_next`, and `has_previous`.

## Errors and deletion

`401` means a missing/invalid token or inactive account; `403` means the account lacks the listed permission; `404` means the ID is unknown; `409` means a duplicate name or a referenced record cannot be deleted; `422` means the request or query parameters are invalid. Error responses use FastAPI's `detail` field.

Delete permanently removes an unreferenced record. Prefer deactivation when the record must remain available for historical or downstream references. The ERD's future `event_sdgs`, `event_gnh_pillars`, and `event_focus_areas` relationships are outside this catalog API.

## Client integration

The dashboard pages are wired to these endpoints through `authenticatedApiRequest` and TanStack Query. List pages support server-side search, active-state filtering, name/status/creation-time sorting, and pagination. Create/edit forms use plain-text descriptions and do not expose internal identifiers. Query keys are scoped by catalog and current account; successful writes invalidate that catalog's cached list/detail data. The UI gates pages and actions using the matching `*.read`, `*.create`, `*.update`, `*.deactivate`, and `*.delete` permissions.

Database and RBAC setup from `server/`:

```powershell
uv run alembic upgrade head
uv run python -m app.seeders.seed_rbac
```

The migration creates the three catalog tables and grants their catalog permissions to the existing `ADMIN` role. The seeder synchronizes permission metadata. The API does not insert sample catalog rows.
