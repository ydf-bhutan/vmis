# Badge and Milestone Rule APIs

These endpoints manage recognition definitions, matching the supplied management mockups. They do **not** evaluate volunteer hours, compute coordinator tenure, issue awards/certificates, or create user recognition records. `AUTOMATIC` is a stored award strategy for a future verified-service award processor; saving an automatic rule does not schedule or issue awards.

Base path: `/api/v1/badge-rules`. All requests require an active bearer-authenticated account. Protected responses have `Cache-Control: no-store`. The Bruno folder inherits `{{access_token}}` from `auth/Login`; select an environment whose `base_url` ends in `/api/v1`.

| Method | Path | Required permission | Success |
| --- | --- | --- | --- |
| GET | `/badge-rules` | `badge_rules.read` | 200 paginated rules |
| GET | `/badge-rules/options` | Any of read/create/update | 200 form options and artwork policy |
| POST | `/badge-rules` | `badge_rules.create` | 201 definition and rule |
| GET | `/badge-rules/{rule_id}` | `badge_rules.read` | 200 record |
| PUT | `/badge-rules/{rule_id}` | `badge_rules.update` | 200 replaced definition/rule |
| PATCH | `/badge-rules/{rule_id}/status` | `badge_rules.deactivate` | 200 record |
| GET | `/badge-rules/{rule_id}/artwork-url` | `badge_rules.read` | 200 URL envelope or null |
| DELETE | `/badge-rules/{rule_id}` | `badge_rules.delete` | 200, `data: null` |

PUT additionally requires `badge_rules.deactivate` whenever a non-null `is_active` is supplied, including an unchanged value. Omit it to edit fields while preserving availability. The dashboard add form omits status, so new rules use POST's existing Active default; status is managed afterward in the list/edit pages. The API retains its optional initial is_active field for existing clients. Dashboard edits send status only when the user explicitly changes it, so editing other fields preserves the latest server availability. PATCH only accepts a strict JSON boolean `is_active`; both activation and deactivation use the deactivate permission.

## Request fields

```json
{
  "name": "Bronze Volunteer",
  "description": "Recognition for verified volunteer service.",
  "badge_file_id": null,
  "eligible_user_type": "VOLUNTEER",
  "measurement_type": "VERIFIED_VOLUNTEER_HOURS",
  "threshold_value": "100",
  "award_method": "AUTOMATIC",
  "effective_at": "2026-10-08T10:00:00+06:00",
  "expires_at": null,
  "display_order": 0
}
```

| Field | Contract |
| --- | --- |
| `name` | Required trimmed string, 1–150 characters; case-insensitive trimmed uniqueness including inactive definitions |
| `description` | Optional/null, max 10,000 characters; trimmed, blank becomes null; plain text |
| `badge_file_id` | Optional/null UUID of an owned, ready, validated `BADGE_ARTWORK` upload; unique to one level |
| `eligible_user_type` | Required `VOLUNTEER`, `COORDINATOR`, or `BOTH` |
| `measurement_type` | Required value from the table below |
| `threshold_value` | Positive finite decimal for hours/years, up to 10 integer and 2 decimal digits; JSON number or decimal string; bool rejected; null for reviewed achievements |
| `award_method` | Required `AUTOMATIC` or `MANUAL`; achievements require MANUAL |
| `effective_at` | Required ISO 8601 datetime with timezone offset; naive datetimes rejected |
| `expires_at` | Optional/null timezone-aware datetime strictly after effective_at |
| `display_order` | Optional strict integer 0–100,000; defaults to 0 |
| `is_active` | POST optional strict boolean, default true; PUT optional strict boolean/null, omitted/null preserves status and a supplied boolean requires status permission |

PUT replaces all editable fields: required fields must be supplied; omitted optional description/artwork/expiry clears them and omitted display_order resets it to 0. To retain artwork, include its current UUID. An unchanged existing artwork UUID can be retained by any authorized editor; replacing it requires the new upload to belong to that editor. Unknown fields (`id`, `code`, arbitrary metadata, etc.) are rejected.

| Measurement | Compatible recipients | Threshold | Award method |
| --- | --- | --- | --- |
| `VERIFIED_VOLUNTEER_HOURS` | VOLUNTEER or BOTH | Positive hours, e.g. 100 / 500 / 1000 | AUTOMATIC or MANUAL |
| `COORDINATOR_SERVICE_YEARS` | COORDINATOR or BOTH | Positive years, e.g. 1 or 1.50 | AUTOMATIC or MANUAL |
| `VERIFIED_ACHIEVEMENT` | Any recipient | Must be null | MANUAL |

Database checks enforce these combinations as well as API validation. Rule and level availability are updated together under row locks. Effective/expiry timestamps are stored independently of status: active configuration is intended to apply on `[effective_at, expires_at)` (without an upper bound if no expiry). A future effective date does not automatically change `is_active`. The dashboard labels datetime inputs as Bhutan time (UTC+06:00) and converts them to timezone-aware API values.

## List parameters

| Parameter | Default | Constraints |
| --- | --- | --- |
| `page` | 1 | Integer >= 1 |
| `page_size` | 20 | Integer 1–100; dashboard requests 10 |
| `search` | absent | Max 255 characters; trimmed, case-insensitive name/description substring; `%`, `_`, backslash are literal |
| `is_active` | absent | Boolean; absent returns all configured statuses |
| `eligible_user_type` | absent | Exact recipient enum; BOTH is a distinct configured recipient, not an implied VOLUNTEER/COORDINATOR match |
| `measurement_type` | absent | Exact measurement enum |
| `award_method` | absent | AUTOMATIC or MANUAL |
| `sort_by` | name | `name`, `created_at`, `status`, `threshold_value`, `effective_at`, `display_order` |
| `sort_order` | asc | asc or desc; null thresholds last |

Filters combine with AND. All sorts use a stable rule UUID tie-breaker. An out-of-range page is empty and still reports actual totals. The frontend debounces search by 350 ms and keeps caches isolated by signed-in account.

## Responses

```json
{
  "success": true,
  "message": "Badge rule created",
  "data": {
    "id": "2e71617d-3bf7-4c4c-9d38-34049c66c6c8",
    "recognition_level_id": "5932697b-b038-450e-a9fe-832eb7d1ac77",
    "code": "BADGE_a140f7d173784a7c86fd3e5293331154",
    "name": "Bronze Volunteer",
    "description": "Recognition for verified volunteer service.",
    "badge_file_id": null,
    "display_order": 0,
    "eligible_user_type": "VOLUNTEER",
    "measurement_type": "VERIFIED_VOLUNTEER_HOURS",
    "threshold_value": "100.00",
    "award_method": "AUTOMATIC",
    "effective_at": "2026-10-08T04:00:00Z",
    "expires_at": null,
    "is_active": true,
    "created_at": "2026-10-08T04:00:00Z",
    "updated_at": "2026-10-08T04:00:00Z"
  }
}
```

Examples are illustrative. `id` identifies the rule; `recognition_level_id` identifies its badge definition. The immutable code is generated by the server. Thresholds are serialized as decimal strings without requiring trailing zeroes. `updated_at` is the later level/rule update timestamp. List adds `meta: { page, page_size, total_items, total_pages, has_next, has_previous }`. Delete returns `{ success: true, message: "Badge rule deleted", data: null }`.

Options returns labeled `eligible_user_types`, `measurement_types` (with hours/years/null unit), `award_methods`, and `artwork: { purpose, max_size_bytes, mime_types }`. The endpoint accepts any of the three management permissions so create-only users can load a form.

Artwork URL returns null if none is attached, otherwise `{ file_id, download_url, expires_at }`. Access is checked against the exact badge file, works for authorized rule readers even when another manager uploaded it, and does not grant generic file access. Signed URLs are temporary and are never included in rule list/detail responses or persisted by the dashboard.

## Optional artwork workflow

1. Fetch rule options for the actual upload cap. Artwork is optional; a milestone can be saved without an icon.
2. With `files.upload`, POST `/api/v1/files/uploads` using `purpose: "BADGE_ARTWORK"`, matching filename/content type, actual `size_bytes`, and optional SHA-256. PNG uses `image/png`, SVG uses `image/svg+xml`. This creates an owned, temporary upload, not a badge attachment.
3. If SINGLE, PUT bytes to `upload_url` with **every** `required_headers` value. Do not send your API Authorization header or cookies to storage. Then POST `/api/v1/files/uploads/{upload_session_id}/complete`.
4. If MULTIPART, follow the [Files multipart APIs](../files/README.md): presign each numbered part, PUT it, capture the ETag (storage CORS must expose it), then POST `/api/v1/files/multipart/{upload_session_id}/complete` with ordered `{ part_number, etag }` values. The configured multipart threshold may be below 10 MiB.
5. Completion must return READY. The server checks declared size, MIME, content, object identity, configured malware scan and optional checksum. Badge attachment also requires `files.view_own` and ownership; broad file permissions do not bypass ownership.
6. Set `badge_file_id` to the returned `file_id` in Create/Update. Promotion and badge persistence commit in the same database transaction. Duplicate/validation failures leave a successfully uploaded temporary file available for retry until its TTL expires. The frontend reuses the uploaded ID for a retry of the same selected file.
7. Replacing/removing artwork or deleting an unreferenced rule retires the old file in the same transaction; the existing cleanup worker later purges bytes. Generic Files DELETE cannot delete attached artwork. In-use badge deletion returns 409 and retains the level, rule and artwork.

Maximum is 10 MiB or the lower configured global upload limit. PNG must fully decode, be static and have dimensions at most 4096×4096. SVG must be UTF-8, static, at most 2000 elements and 32 nesting levels, with bounded dimensions/viewBox. Supported vector tags: svg, g, path, rect, circle, ellipse, line, polyline, polygon, defs, linearGradient, radialGradient, stop, clipPath, title, desc. Presentation attributes and local `url(#id)` paint/clip references are supported. Scripts, event handlers, style/CSS, CSS escape sequences, XML stylesheet instructions, entities/DTDs, other namespaces, animation, embedded images, links/use/href and external resources are rejected. These validations apply both to staging and published bytes before permitting inline display. Malware scanning follows the existing configured scanner; `NOT_CONFIGURED` does not mean antivirus scanning occurred.

## Errors and recovery

| HTTP | Meaning |
| --- | --- |
| 401 | Missing, invalid or expired bearer token / unavailable account |
| 403 | Missing endpoint permission; PUT status change without deactivate permission |
| 404 | Unknown rule, file, or another user's attachment upload |
| 409 | Duplicate name/artwork reference, referenced definition/rule, file not READY, expired temporary file, or missing/changed verified object |
| 413 | Upload exceeds allowed byte limit |
| 422 | Invalid UUID, enum, field, date, threshold combination, extra fields, malformed/unsafe artwork, or wrong upload purpose |
| 503 | Object storage or configured scanner is unavailable |

Errors use `{ detail: "message" }` or FastAPI's validation-error array. Failed frontend saves retain fields and selected artwork. Status switches display the last server-confirmed value. Failed deletes keep their confirmation open. Integrity conflicts roll back definition/rule/status/file state together.

## Setup, Bruno and ERD decisions

From `server/`, run `uv sync` (adds the hardened `defusedxml` parser) and `uv run alembic upgrade head`. Migration `20261008_0020` creates `recognition_levels` and `recognition_rules` and grants the five badge-management permissions to the existing ADMIN role. The existing idempotent `app.seeders.seed_rbac` includes these permissions for new installations. Configure the existing private object storage and CORS for uploads; see [Files](../files/README.md). No application environment or storage credentials are embedded in requests.

In Bruno: Login, Rule Options, Create Rule, List/Get/Update/Status, optional Artwork URL, then Delete only a disposable rule. Create captures `badge_rule_id` and `recognition_level_id`. For icons, use Initiate Artwork Upload, supply your actual bytes using the Files storage PUT/multipart workflow, complete, and insert `{{badge_artwork_file_id}}` into the rule body. The sample initiating byte count is illustrative and must match the selected file.

The draft ERD's level/rule split is preserved, with one rule per level for this management flow. Its untyped `rule_type`/metadata and date-only active windows are replaced by constrained typed recipient/measurement/award fields and timezone-aware effective/expiry timestamps matching the supplied form. Code is immutable and generated, artwork is optional and a restricted UUID foreign key, and status is mirrored atomically on level and rule. `user_recognitions`, certificate issuance, verified service-hour tracking and award execution remain separate future modules; this migration creates none of those tables and schedules no awarding worker.
