# Files API reference for Bruno

This folder contains **47 native Bruno requests** covering all **12 Files API
operations**, authentication, readiness, direct binary transfers, negative cases
and cleanup. Open any request's **Docs** tab for its permissions, inputs, response
fields, illustrative JSON response, prerequisites and expected errors.

## Configure and run

1. Open `server/vmis-api-docs` as the collection and select **files local**.
2. Configure storage and apply migration `20261005_0004` on your intended database,
   then run the RBAC seeder. Backend commands, dedicated credentials and RustFS
   IAM/CORS setup are documented in [storage.md](../../docs/storage.md).
3. Set `admin_email` and the secret `admin_password` in Bruno. The full example
   uses ADMIN because storage health and physical purge require `files.manage`.
4. From `server/`, generate the local samples:

   ```powershell
   uv run python scripts/prepare_file_upload_samples.py
   ```

   Defaults: `sample.pdf` is 608 bytes; `multipart.pdf` is 9 MiB; its exact slices
   are `part-1.bin` (8 MiB) and `part-2.bin` (1 MiB). They are written to gitignored
   `server/tmp/files-samples/`. Match the generator's `--part-size` to server
   `MULTIPART_PART_SIZE_BYTES` if you change it.
5. Check the environment's binary paths. They resolve relative to the collection
   root (`server/vmis-api-docs`), not this Files subfolder. Choose the generated
   absolute files in the Body tab if your client resolves paths differently.
6. Run folders **01 → 02 → 03 → 04** in order. Run selected **05** validation
   examples before **06** cleanup. Run **99 Manual Expiration** separately.

`base_url` is `http://localhost:8000/api/v1`, including `/api/v1` without a trailing
slash. `api_origin` is `http://localhost:8000`, without an API path. Changing the
server host/port requires updating both. The backend must have storage enabled and
a reachable private bucket for upload/download/health examples to succeed.

Login and Refresh save `access_token` in runtime memory. Refresh uses the opaque
HttpOnly `vmis_refresh` cookie in Bruno's cookie jar. Individual admin requests
explicitly use Bearer auth. Direct storage requests use their captured signed URL
and send no VMIS Authorization header. Logout clears the runtime access token.

## Endpoint catalog

All paths below are relative to `{{base_url}}`; all Files APIs require an active
authenticated user. Owner and administrative checks apply even when a UUID is known.

| Method and path | Authorization | Request |
| --- | --- | --- |
| POST `/files/uploads` | `files.upload` | [Create upload](02-single-upload/create-single-upload.yml) |
| POST `/files/uploads/{upload_session_id}/complete` | `files.upload`; own session or additional `files.manage` | [Complete single](02-single-upload/complete-single-upload.yml) |
| POST `/files/multipart/initiate` | `files.upload` | [Initiate multipart](03-multipart-upload/initiate-multipart.yml) |
| POST `/files/multipart/{upload_session_id}/parts/{part_number}/presign` | `files.upload`; own session or additional `files.manage` | [Presign a part](03-multipart-upload/presign-part-1.yml) |
| POST `/files/multipart/{upload_session_id}/complete` | `files.upload`; own session or additional `files.manage` | [Complete multipart](03-multipart-upload/complete-multipart.yml) |
| POST `/files/multipart/{upload_session_id}/abort` | `files.upload`; own session or additional `files.manage` | [Abort](04-abort/abort-multipart.yml) |
| GET `/files` | `files.view_own`; own records only | [List files](02-single-upload/list-own-files.yml) |
| GET `/files/{file_id}` | Owner: `files.view_own`, `files.view_all` or `files.manage`; foreign file: `files.view_all` or `files.manage` | [Metadata](02-single-upload/read-file-metadata.yml) |
| POST `/files/{file_id}/download-url` | Same read permissions; file must be READY and unexpired | [Download URL](02-single-upload/create-download-url.yml) |
| DELETE `/files/{file_id}` | Owner: `files.delete_own` or `files.manage`; foreign file: `files.manage`; temporary files only | [Soft delete](06-cleanup/soft-delete-single-test-file.yml) |
| POST `/files/{file_id}/purge` | `files.manage`; previously soft-deleted temporary file | [Purge](06-cleanup/purge-single-test-file-as-administrator.yml) |
| GET `/files/storage/health` | `files.manage` | [Storage health](01-authentication-and-health/storage-health.yml) |

Authenticated helper requests are under `/auth`: Login, Me, Refresh and Logout.
Application readiness is `{{api_origin}}/health/ready`, outside `/api/v1`.

## Single upload

1. **Create single upload** creates a private temporary PENDING_UPLOAD file and
   captures `file_id`, `upload_session_id`, `upload_url`, `single_required_headers`.
2. **PUT binary directly to storage** reads the selected PDF and sends all required
   headers captured from creation. Its URL is the storage endpoint, not FastAPI.
3. **Complete single upload** performs HEAD/content/size verification, copies from
   staging to an immutable key, verifies the final bytes and marks the file READY.
4. **Repeat completion safely** returns the existing result without another copy.
5. **Read file metadata** and **List own files** return safe JSON.
6. **Create download URL** captures `download_url`; **GET binary directly from storage**
   downloads an attachment without VMIS bearer authentication.

Example upload body with the generated single file:

```json
{
  "filename": "sample.pdf",
  "content_type": "application/pdf",
  "size_bytes": 608,
  "purpose": "GENERAL_PRIVATE_DOCUMENT"
}
```

Optional `checksum_sha256` is exactly 64 hexadecimal characters. An expected
checksum is verified by the backend, not inferred from ETag. With default limits,
checksum requests above 64 MiB are rejected. Unknown fields are forbidden: do not
send bucket, object_key, credentials, owner, status or visibility.

The `/uploads` endpoint automatically chooses MULTIPART for sizes at/above the
configured threshold (default 25 MiB). In that case `upload_url` and `upload_method`
are null; use the returned multipart session/part layout. The supplied single
example intentionally stays below the threshold.

## Multipart upload

The 9 MiB example explicitly calls `/multipart/initiate`, so it uses multipart
even below the automatic threshold. Its two parts match default server settings.

1. **Initiate multipart** captures file/session IDs and returned part layout.
2. Presign part 1, PUT `part-1.bin` directly, and capture its ETag.
3. Presign part 2, PUT `part-2.bin` directly, and capture its ETag.
4. The optional **Invalid part number rejected** example expects 422 for part 3
   while this two-part session is still active.
5. **Complete multipart** submits `part_number` and ETag for every expected part,
   in ascending unique order. The server verifies the actual storage parts too.
6. Repeat completion, request a download URL and GET the assembled file directly.

The configured completion body uses captured runtime ETags:

```json
{
  "parts": [
    {"part_number": 1, "etag": "{{part_1_etag}}"},
    {"part_number": 2, "etag": "{{part_2_etag}}"}
  ]
}
```

Do not upload the whole PDF twice as its parts. Nonfinal parts must equal the
returned `part_size_bytes`; the final part is the exact remaining bytes. ETags may
be submitted quoted or unquoted. Completion accepts no duplicate/missing/out-of-
range part numbers. Provider multipart IDs stay out of metadata responses but
necessarily appear in signed part URLs.

## Inputs, defaults and limits

| Input or control | Contract |
| --- | --- |
| `filename` | Required, 1..500 characters; sanitized and kept as metadata |
| `content_type` | Required; normalized lowercase and checked against the purpose policy |
| `size_bytes` | Required strict integer >0; schema ceiling 5 GiB, actual configured policy maximum applies |
| `purpose` | Required registered policy: GENERAL_PRIVATE_DOCUMENT, GENERAL_PRIVATE_IMAGE, USER_AVATAR, GUARDIAN_CONSENT, ORGANIZATION_DOCUMENT or COORDINATOR_DOCUMENT. USER_AVATAR permits only fully decoded static JPEG/PNG up to 5 MiB and 4096 pixels per side, without multipart. See account settings / Set My Avatar. |
| `GENERAL_PRIVATE_DOCUMENT` | PDF/JPEG/PNG; default maximum 1 GiB; multipart permitted |
| `GENERAL_PRIVATE_IMAGE` | JPEG/PNG; default maximum 10 MiB; multipart rejected |
| `checksum_sha256` | Optional 64-character hex digest; default verification limit 64 MiB |
| `page`, `page_size` | Own-file list defaults 1/20; page >=1, size 1..100 |
| UUID path fields | Must be valid UUIDs for authorized existing records/sessions |
| Part numbers | Schema range 1..10000; must also fit the specific session's expected count |
| Part size / maximum count | Default 8 MiB / 1000; server returns actual layout |
| PUT URL / session expiry | Default 15 minutes / 1 hour; part URLs never outlive the session |
| Download URL expiry | Default 5 minutes; capped by remaining temporary lifetime |
| Temporary file expiry | Default 24 hours after successful completion |

Names/extensions and Content-Type are not sufficient proof: completion checks
stored length, identity metadata and detected signatures. Signature checks do not
prove a PDF/image is benign. Malware scanning currently reports NOT_CONFIGURED.

## Responses

API successes use `{success:true,message:null,data:...}`. Authentication returns
descriptive messages. Create/initiate return 201; other successes return 200.
Lists add pagination `meta`: page, page_size, total_items, total_pages, has_next,
has_previous. Empty lists return `data: []` and total_pages=0 when there are no results.

Upload responses distinguish URL `expires_at` from `session_expires_at`.
`required_headers` must be sent exactly on single PUT; include encryption headers
if the server returns them. Metadata never includes separate credentials, bucket,
key, provider upload ID or signed URL fields. Download responses contain only the
file ID, ephemeral URL and expiry.

File lifecycle: PENDING_UPLOAD → UPLOADED → VALIDATING → READY, or REJECTED/FAILED;
logical deletion marks DELETED. Session lifecycle: INITIATED → UPLOADING →
COMPLETED, or ABORTED/EXPIRED/FAILED. Already completed/aborted operations are
idempotent where documented. Finalizing a missing object does not manufacture READY.

Direct RustFS PUT/GET responses have their own HTTP headers and binary/empty
bodies, not VMIS JSON. Multipart scripts retain the storage ETag header. GET uses
an attachment disposition and an octet-stream response override for general files. Verified USER_AVATAR images instead use inline disposition and the detected JPEG/PNG response MIME; see Account Settings for upload, attachment, display and removal.

## Validation and cleanup

Folder **05** covers anonymous upload (401), unsupported/forbidden input (422),
oversized files (413), completion before PUT (409), foreign-owner denial (404),
and duplicate part numbers (422). The other-user cases require a valid
`other_access_token` without `files.view_all`/`files.manage`; a missing or expired
JWT tests authentication instead. The oversize example assumes default limits.

Folder **04** creates a separate session to abort, repeats abort and checks that
aborted sessions cannot presign or complete. Folder **06** deletes/purges only
the captured synthetic test IDs and then logs out. If you skipped all of **05**,
skip the pending-file cleanup pair because its ID was never created.

Soft deletion retains bytes and DB records. Purge requires ADMIN permission and
an already deleted temporary file; `purged_at` records removal of the verified
object/version. Staging deletion waits until issued PUT URLs expire plus grace.
Promoted files are protected from generic deletion/purge and need future domain
retention authorization. The explicit cleanup command can be scheduled separately:

```powershell
uv run python -m app.scripts.cleanup_files --limit 100
```

Folder **99** tests an actual expired session. Create a separate single upload,
do not PUT, wait beyond `session_expires_at`, refresh the access JWT if necessary,
set `expired_upload_session_id` and run it manually. Exclude this folder from
normal runs; the script requires an expiry error rather than an ordinary missing
object error. Native folder names show the run order, including expected failures.

## Troubleshooting

| Status | Meaning |
| --- | --- |
| 401 | Missing/expired/invalid token, inactive account, or invalid auth credentials/cookie |
| 403 | Required permission or permitted auth Origin is missing |
| 404 | Missing record or foreign private file concealed from the caller |
| 409 | Wrong upload type/lifecycle, expiry, missing bytes, integrity inconsistency or protected promoted file |
| 413 | Configured size or part-count maximum exceeded |
| 422 | Invalid UUID/schema, unsupported purpose/type, forbidden field, incorrect content or multipart input |
| 503 | Storage unconfigured/unavailable, or another required dependency unavailable |

Business errors use `{"detail":"reason"}`; schema errors usually have an array
with `loc`, `msg` and `type`. Signed storage failures can be XML. Inspect status
and safe messages without logging the signed URL. Readiness explicitly reports
disabled storage rather than claiming configured storage is healthy.

## Regenerate this documentation

From `server/`:

```powershell
uv run python -m scripts.build_files_collections --bruno-only
```

This updates the native Files requests, folder Docs and environment descriptions
without writing Postman files. The existing Locations and user-auth requests are
preserved. Configuration and deployment details remain in [storage.md](../../docs/storage.md).
