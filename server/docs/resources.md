# Resource Library

The Resource Library has authenticated management at `/api/v1/resources` and an anonymous, explicitly published projection at `/api/v1/public/resources`. It stores metadata and an optional validated YouTube video ID in PostgreSQL, reuses active `resource_categories`, and attaches verified private documents from the shared Files service. The website `/resources` and `/resources/{resourceId}` use this public projection.

## Public visibility

Revision `20261102_0083` adds `is_public`, defaulting to false for both existing and new records, a database constraint requiring `access_all` for public resources, and an index for the Active public feed. Apply it with `uv run alembic upgrade head` before deploying the matching API. No reset or seed is needed. Public publishing requires the existing resource create/update permissions. `access_all` alone still means all authenticated VMIS users.

Anonymous endpoints (all prefixed with `/api/v1`) are:

- `GET /public/resources`: bounded `page`/`page_size` (1–100), escaped `search`, `category_id`, `material_type`, allowlisted `sort_by`/`sort_order`; filters run before pagination and default to newest first.
- `GET /public/resources/categories`: paginated active categories represented in Active, public resources only.
- `GET /public/resources/{id}`: public metadata, sanitized description and attachment display metadata.
- `GET /public/resources/{id}/attachments/{attachment_id}`: an expiring download URL for an exact attachment of an Active, public resource.

All anonymous list/detail/download queries require `is_public = true`, `access_all = true` and `status = ACTIVE`. Unknown or hidden records return the same 404. Responses omit roles, creators, storage keys and file IDs. Public metadata uses bounded eager queries rather than one query per resource. The public download locks the resource through authorization and URL issuance, then uses the shared Files service to check purpose, permanence, READY state and stored object identity. Buckets remain private; no general anonymous file API is added. Responses, including errors, are `no-store`. Changing visibility or archiving prevents new URLs immediately; an already issued URL remains valid until its configured expiry. Downloaded copies cannot be revoked.

Management create/update accepts `is_public`. Public plus targeted roles is rejected. Omitting it during an update preserves existing visibility; restricting a public record to roles requires explicitly setting `is_public: false`. Management reads and summaries include `is_public`; their access label distinguishes Public from Everyone.

## API contract

All responses use `Cache-Control: no-store`. Successful single-record responses use `{success,message,data}`; the list also includes `meta`. Errors use `detail` and validation errors may be arrays.

| Method | Route                                         | Authorization                                                                              | Purpose                                                              |
| ------ | --------------------------------------------- | ------------------------------------------------------------------------------------------ | -------------------------------------------------------------------- |
| GET    | `/resources`                                  | Authenticated; `resources.read` sees every status, other users see matching Active records | Search, filter, sort and page resources                              |
| GET    | `/resources/categories`                       | Authenticated                                                                              | Categories represented in resources visible to the caller            |
| GET    | `/resources/options`                          | `resources.read`, `resources.create` or `resources.update`                                 | Active categories, supported access roles and upload policy          |
| GET    | `/resources/{id}`                             | Management read or matching Active access                                                  | Retrieve resource details                                            |
| POST   | `/resources`                                  | `resources.create`                                                                         | Create a Draft or Active resource and attach completed uploads       |
| PATCH  | `/resources/{id}`                             | `resources.update`                                                                         | Update a non-archived resource; optionally change Draft/Active state |
| POST   | `/resources/{id}/archive`                     | `resources.archive`                                                                        | Archive a Draft or Active resource                                   |
| POST   | `/resources/{id}/restore`                     | `resources.archive`                                                                        | Restore to the pre-archive Draft or Active state                     |
| POST   | `/resources/{id}/attachments`                 | `resources.update`                                                                         | Add an owned, completed resource attachment                          |
| GET    | `/resources/{id}/download`                    | Same visibility as the resource                                                            | Retrieve a signed URL for the first attachment                       |
| GET    | `/resources/{id}/attachments/{attachment_id}` | Same visibility as the resource                                                            | Retrieve a signed URL for an exact attachment                        |

There is deliberately no permanent-delete endpoint.

List requests accept `category_id` and `material_type` (`DOCUMENTS`, `VIDEOS`, or `ANY`) alongside search, status, sort and pagination. Material filters are applied before pagination; `DOCUMENTS` means at least one supported document attachment, `VIDEOS` means a validated YouTube video is linked, and `ANY` matches either. Omitting the filter includes resources without materials. The categories filter endpoint returns only active categories attached to resources visible to the authenticated caller. It accepts escaped name `search` (up to 200 characters), `page`, and `page_size` (1–100, default 20), and returns the standard paginated envelope with `meta`. Categories use deterministic name/ID ordering; the selector requests 20 at a time and loads more only on demand.

## Create and update bodies

Create requires `name` (trimmed, 1–200 characters), `resource_category_id`, ISO date `resource_date`, `access_all`, `role_ids`, `action` (`DRAFT` or `ACTIVE`), and `attachment_file_ids`; `description` is optional sanitized rich HTML and `youtube_url` is an optional validated HTTPS YouTube link. Update uses the same metadata and may include `status` (`DRAFT` or `ACTIVE`) plus new `attachment_file_ids`. Existing attachments are preserved. Extra fields and duplicate IDs are rejected. Responses expose only the validated 11-character `youtube_video_id`; clients build the privacy-enhanced embed URL from that ID.

List summaries include `attachment_count` and the validated nullable `youtube_video_id` so table and card views can show available materials and render video thumbnails without loading each resource detail.

Each resource uses one material format: documents or a YouTube video. Create/update bodies that combine a video URL with new document IDs are rejected. Updates also check saved document references under the resource lock, and the attachment service rejects adding documents to a video resource before promoting a file. To change a video resource to documents, explicitly clear `youtube_url` when adding documents. Existing document references are preserved; the editor keeps that format once documents have been saved and directs video content to a separate resource. Resources may still be saved without materials.

`access_all: true` requires an empty role list. Targeted access accepts only active `VOLUNTEER`, `CLUSTER_COORDINATOR` (displayed as School Coordinator), `DZONGKHAG_COORDINATOR`, and `ADMIN` roles. `ADMIN` is exclusive: combining Admin Only with another role is rejected. Effective, non-expired role assignments are checked on every list, detail and download request. Draft and Archived records return 404 to non-management users.

The referenced category must be active during creation and updates. Existing records remain retained if a category is later deactivated because the foreign key is restrictive.

## Lifecycle and files

Lifecycle states are `DRAFT`, `ACTIVE`, and `ARCHIVED`. Archiving records both `archived_at` and the previous state. Restore returns to that exact previous state, so restoring a Draft never publishes it. Archived records cannot be edited or receive new attachments until restored.

Uploads use `/api/v1/files/uploads` with purpose `RESOURCE_ATTACHMENT`. PDF, DOCX, XLSX, and PPTX documents are accepted, limited to 10 MiB per file or a lower global cap. OOXML Office files are checked as ZIP packages and must contain their expected document part; they are never extracted during verification. Videos are linked from YouTube and embedded in the authenticated dashboard resource detail page; video files are not accepted. The Files service checks the declared extension/MIME, stored size, object identity, detected content type, checksum when supplied, and configured malware scanner. The resource service checks the detected MIME again when attaching so unsupported uploads cannot be attached. Complete the signed upload before creating or attaching a resource. Promotion and the owning attachment reference commit in one database transaction; storage keys are never returned.

Downloads first authorize the resource state and current user's roles, then verify that the exact attachment belongs to the resource and has the correct file purpose. Signed URLs are short-lived and must not be logged or persisted.

Common errors: 401 authentication, 403 management permission, 404 hidden or unknown resource/attachment, 409 invalid lifecycle or file state, 413 upload too large, 422 request/category/access/file validation, and 503 unavailable storage.

Apply Alembic revision `20261011_0025` and run the idempotent RBAC seeder so ADMIN receives `resources.read`, `resources.create`, `resources.update`, and `resources.archive`. Use the Bruno `Resource Library` folder for runnable examples. Database integration tests require a migrated disposable `TEST_DATABASE_URL`.
