# Event Types API

Base path: `/api/v1/event-types`. All endpoints require an active authenticated account and the indicated permission. Use `Authorization: Bearer <access_token>`. There are no anonymous catalog endpoints.

| Method | Path relative to base | Permission | Success |
| --- | --- | --- | --- |
| GET | `/` | `event_types.read` | 200 paginated list |
| POST | `/` | `event_types.create` | 201 created record |
| GET | `/{id}` | `event_types.read` | 200 record |
| PUT | `/{id}` | `event_types.update` | 200 replaced name/description |
| PATCH | `/{id}/status` | `event_types.deactivate` | 200 record |
| DELETE | `/{id}` | `event_types.delete` | 200, `data: null` |

## List parameters

| Parameter | Default | Constraints |
| --- | --- | --- |
| `page` | 1 | Integer >= 1 |
| `page_size` | 20 | Integer 1-100 |
| `search` | absent | At most 255 characters; trimmed, case-insensitive substring of name or description. `%`, `_`, and backslash are literal characters. |
| `is_active` | absent | Boolean; absent returns both active and inactive records |
| `sort_by` | `name` | `name`, `status`, `created_at` |
| `sort_order` | `asc` | `asc`, `desc` |

Sorting has a stable UUID tie-breaker. An out-of-range page returns an empty list with the real totals. The dashboard requests 10 records per page and debounces search by 350 ms.

## Create and replace

```json
{
  "name": "Community Service",
  "description": "Optional plain-text description."
}
```

`name`: required string, trimmed before length validation, 1-100 characters. Names are unique per catalog after trimming and case folding, including inactive records. Duplicates return 409, including concurrent writes enforced by the database unique index.

`description`: optional string or null, up to 10,000 characters. Leading/trailing whitespace is trimmed; empty text becomes null. PUT requires a name and replaces description (omitting it clears it). Descriptions are stored as plain text; HTML-looking text is displayed as text by the dashboard. Unknown fields are rejected.

New records are active. Create/PUT reject `is_active`; availability is changed exclusively through PATCH `/{id}/status` so update permission cannot bypass the separate status permission.

```json
{ "is_active": false }
```

Status requires a JSON boolean and rejects additional properties. Both activation and deactivation require `event_types.deactivate`. Changes serialize through a row lock. Deactivation preserves the record; management GET/list can still retrieve it. Repeating the same status is safe.

## Response examples

```json
{
  "success": true,
  "message": "Event type created successfully",
  "data": {
    "id": "cf18f0a1-58dc-46e1-84e9-69975dfb1496",
    "name": "Community Service",
    "description": "Optional plain-text description.",
    "is_active": true,
    "created_at": "2026-10-08T00:00:00Z",
    "updated_at": "2026-10-08T00:00:00Z"
  }
}
```

List returns `data: [record, ...]` and `meta: { page, page_size, total_items, total_pages, has_next, has_previous }`. Delete returns `{ "success": true, "message": "Event type deleted successfully", "data": null }`. Protected responses include `Cache-Control: no-store`.

| Error | Meaning |
| --- | --- |
| 401 | Missing/invalid/expired bearer token or unavailable account |
| 403 | Account lacks the endpoint permission |
| 404 | Valid UUID does not identify a record |
| 409 | Duplicate name; or a foreign-key reference prevents deletion |
| 422 | Blank/oversized name, oversized description, invalid UUID, unexpected fields, non-boolean status, invalid pagination/filter/sort |

Errors use `{ "detail": "message" }` or FastAPI's validation-error array. Failed dashboard saves keep entered values. Failed status updates retain the last server-confirmed switch value. Failed deletes keep the confirmation open with an error.

## Bruno workflow

1. From `server/`, run `uv run alembic upgrade head` against the intended application database. Migration `20261008_0018` creates both catalogs and grants their five action permissions to the existing ADMIN role. For a fresh setup, run the configured `uv run python -m app.seeders.seed_rbac` as documented in the server README.
2. Start the API and authenticate with `auth/Login`; use the inherited bearer token/environment with `base_url` ending in `/api/v1`.
3. Run Create; its after-response script sets `event_type_id`. Run List, Get, Update and Status.
4. Set Status's `is_active` to true to activate again. Filter List using `is_active=false` to inspect inactive records.
5. Delete only a disposable record. Repeat Get to verify 404. List should no longer contain it.
6. Verify 401 without a token, 403 with an account lacking permissions, 409 for a duplicate trimmed/case-insensitive name, and 422 for a blank name or `is_active` in PUT.

## ERD and existing-project decisions

The draft ERD's dedicated `event_types` catalog is implemented with UUID ID, name, nullable description, active state, and timestamps. A separate `code` field is omitted to match the current resource-catalog architecture and supplied name/description-only form; UUID is the stable identifier.

The draft's `events`, `event_required_skills`, and `user_skills` relationships are future modules. This change does not create those tables or reinterpret the existing free-text `volunteer_profiles.skills` JSON list as managed catalog IDs. Editing, deactivating or deleting a skill does not rewrite free-text profile skills. Future managed relationships should use UUID foreign keys with `ON DELETE RESTRICT`; deletion already reports 409 for foreign-key references.
