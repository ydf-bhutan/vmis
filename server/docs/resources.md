# Resource Library

The managed Resource Library is an authenticated domain at `/api/v1/resources`. It stores metadata in PostgreSQL, reuses active `resource_categories`, and attaches verified private objects from the shared Files service. The public `/resources` page remains a separate static public-information surface.

## API contract

All responses are private/no-store. Successful single-record responses use `{success,message,data}`; the list also includes `meta`. Errors use `detail` and validation errors may be arrays.

| Method | Route                                         | Authorization                                                                              | Purpose                                                              |
| ------ | --------------------------------------------- | ------------------------------------------------------------------------------------------ | -------------------------------------------------------------------- |
| GET    | `/resources`                                  | Authenticated; `resources.read` sees every status, other users see matching Active records | Search, filter, sort and page resources                              |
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

## Create and update bodies

Create requires `name` (trimmed, 1–200 characters), `resource_category_id`, ISO date `resource_date`, `access_all`, `role_ids`, `action` (`DRAFT` or `ACTIVE`), and `attachment_file_ids`; `description` is optional sanitized rich HTML. Update uses the same metadata and may include `status` (`DRAFT` or `ACTIVE`) plus new `attachment_file_ids`. Existing attachments are preserved. Extra fields and duplicate IDs are rejected.

`access_all: true` requires an empty role list. Targeted access accepts only active `VOLUNTEER`, `CLUSTER_COORDINATOR` (displayed as School Coordinator), `DZONGKHAG_COORDINATOR`, and `ADMIN` roles. `ADMIN` is exclusive: combining Admin Only with another role is rejected. Effective, non-expired role assignments are checked on every list, detail and download request. Draft and Archived records return 404 to non-management users.

The referenced category must be active during creation and updates. Existing records remain retained if a category is later deactivated because the foreign key is restrictive.

## Lifecycle and files

Lifecycle states are `DRAFT`, `ACTIVE`, and `ARCHIVED`. Archiving records both `archived_at` and the previous state. Restore returns to that exact previous state, so restoring a Draft never publishes it. Archived records cannot be edited or receive new attachments until restored.

Uploads use `/api/v1/files/uploads` with purpose `RESOURCE_ATTACHMENT`. Supported formats are PDF, MP3, M4A, OGG, MP4, MOV and WebM, limited to 10 MiB per file or a lower global cap. The Files service checks the declared extension/MIME, stored size, object identity, detected content type, checksum when supplied, and configured malware scanner. Complete the signed upload before creating or attaching a resource. Promotion and the owning attachment reference commit in one database transaction; storage keys are never returned.

Downloads first authorize the resource state and current user's roles, then verify that the exact attachment belongs to the resource and has the correct file purpose. Signed URLs are short-lived and must not be logged or persisted.

Common errors: 401 authentication, 403 management permission, 404 hidden or unknown resource/attachment, 409 invalid lifecycle or file state, 413 upload too large, 422 request/category/access/file validation, and 503 unavailable storage.

Apply Alembic revision `20261011_0025` and run the idempotent RBAC seeder so ADMIN receives `resources.read`, `resources.create`, `resources.update`, and `resources.archive`. Use the Bruno `Resource Library` folder for runnable examples. Database integration tests require a migrated disposable `TEST_DATABASE_URL`.
