# Private object storage and reusable Files module

> Current-reading note (10 October 2026): this guide began as the initial Files implementation and retains historical scope statements. Files is now used by onboarding, own-avatar and recognition-artwork workflows; durable audit/outbox and Celery notification infrastructure also exist. USER_AVATAR supports validated JPEG/PNG, and BADGE_ARTWORK supports validated PNG/static SVG under its strict policy. Read current [architecture](../../docs/ARCHITECTURE.md), [security](../../docs/SECURITY.md), [file policies](../app/modules/files/policies) and [notifications](notifications.md) alongside the lifecycle/configuration details below. Old statements about future-only domains, an avatar placeholder, no task queue, or SVG rejection describe the original scope, not every current purpose.

The Files module is reusable infrastructure for VMIS domain attachments. It implements private
upload sessions, verified file metadata, download authorization, lifecycle and
cleanup. Owning modules implement consent, organization, coordinator, avatar and
recognition-artwork workflows using this service; operational events remain planned.

## Optimized display images

Attached inline raster images (`BADGE_ARTWORK`, `USER_AVATAR`, `ORGANIZATION_LOGO`,
`COORDINATOR_PUBLIC_PORTRAIT`; JPEG/PNG/WebP, not SVG) get one background WebP
display variant, capped at the longest edge in `IMAGE_VARIANT_MAX_DIMENSION`.

- `FileService.promote_file` inserts a `file_image_variants` row in the owning
  domain's transaction. Migration `20261218_0170` backfills already attached images.
- The reconcile tick reserves due rows with a lease token and publishes
  `vmis.files.optimize_image` (file ID + token only) to the `<namespace>.files`
  queue. Standalone workers consume it unless started with `--email-only`;
  the development managed worker listens on it too.
- The task re-reads the verified original (ETag + SHA-256), auto-orients,
  downscales, drops EXIF/XMP (camera and GPS) while keeping the ICC profile,
  and stores `<object_key>.display.webp` beside the original. No transaction
  or lock is held during storage or CPU work.
- Outcomes: `READY`; `SKIPPED` when the file is no longer eligible or saving
  is under 10%; `FAILED` for undecodable or integrity failures or after
  `FILE_IMAGE_VARIANT_MAX_ATTEMPTS`. Storage outages retry with exponential backoff.
- Downloads sign the variant only when it is READY and its ETag, size and
  `file-id` metadata still match; otherwise they sign the original. Reads
  never wait for or depend on processing. Purging a file also deletes its variant.
- Settings: `FILE_IMAGE_VARIANTS_ENABLED` (default true),
  `FILE_IMAGE_VARIANT_QUALITY` (80), `FILE_IMAGE_VARIANT_MAX_ATTEMPTS` (5).

## Production malware scanning

Set `CLAMAV_HOST`, `CLAMAV_PORT` and, if needed, `CLAMAV_TIMEOUT_SECONDS`.
Run the unauthenticated ClamAV TCP listener on a private network reachable only
by the API. Update signatures regularly and configure `StreamMaxLength`,
`MaxFileSize`, and `MaxScanSize` to cover accepted uploads. Enable
`AlertExceedsMax` and encrypted archive/document alerts so files that cannot
be fully examined are rejected. Lower the VMIS upload limits to match scanner
capacity, and test a clean upload, a rejected test file, and scanner downtime
before launch.

VMIS scans the immutable final object before it marks a new upload READY.
Infected objects are rejected. A scanner outage leaves completion retryable.
On deployments that require scanning, authorized reads of older files without
a clean verdict must pass a scan before a URL or certificate image is returned.
Existing download URLs expire on their original schedule.

## Architecture

`app/integrations/object_storage/` owns the provider-neutral `ObjectStorageBackend`
Protocol and the S3 implementation. Boto3 calls use an AnyIO worker pool, SigV4,
explicit credentials, bounded timeouts, standard retries and path-style addressing
by default. Internal API calls and externally consumed signatures use separate
clients. Provider errors become safe integration exceptions.

`app/modules/files/` follows the existing models/repositories/schemas/services/
routers layout, with server-side policies and lifecycle constants. Repositories
use async SQLAlchemy and never call storage. Routers call `FileService`; future
domains should also use that service instead of Boto3.

The initial Files delivery added health endpoints, structured file audit events
and a cron-compatible cleanup CLI without introducing a queue. The current
application also has durable onboarding audit/outbox and Celery notification
workers, described in [notifications.md](notifications.md). No shared API rate
limiter or automatic file-cleanup deployment is established by this guide.

```mermaid
sequenceDiagram
    participant Client
    participant API as FastAPI / FileService
    participant DB as PostgreSQL
    participant Store as RustFS S3
    Client->>API: Authenticated create upload
    API->>Store: HeadBucket
    API->>DB: Commit File + UploadSession + generated keys
    API-->>Client: Presigned staging PUT + required headers
    Client->>Store: PUT bytes directly to staging key
    Client->>API: Complete session
    API->>DB: Lock File; reload session
    API->>Store: HEAD + bounded Range GET; optional checksum
    API->>Store: Conditional copy to immutable final key
    API->>Store: HEAD final object
    API->>DB: READY + verified metadata; COMPLETED session
    API-->>Client: Safe metadata
    Client->>API: Authorized download URL request
    API->>Store: HEAD integrity check
    API-->>Client: Short-lived GET with attachment disposition
    Client->>Store: Download directly
```

The upload URL targets a **staging key**, not the verified file's immutable key.
PUT URLs may be replayed until expiry. Replaying one after completion can only
change staging bytes; it cannot overwrite the verified final object. The copy
uses `CopySourceIfMatch`, and reads use `IfMatch`, to reject object changes during
verification. Final object keys contain environment, registered purpose, date and
UUID; staging keys contain generated session/file UUIDs. Neither contains names,
email, CID, telephone numbers or original filenames.

## Database and migration

Migration
[`20261005_0004_add_reusable_files_and_upload_sessions.py`](../alembic/versions/20261005_0004_add_reusable_files_and_upload_sessions.py)
follows `20261004_0003`. Historical migrations are preserved. The missing standard
Alembic revision template was added so future `alembic revision --autogenerate`
commands work.

| Table | Responsibilities |
| --- | --- |
| `files` | Provider, private bucket, immutable key, sanitized filename, declared/detected MIME, verified size/checksum, ETag/version, visibility, lifecycle, owner, purpose, temporary expiry, verification/deletion/purge timestamps and reserved JSON metadata |
| `file_upload_sessions` | File reference, staging key, upload type/status, private multipart ID, expected size/MIME/checksum, expected part layout, owner, session expiry, latest issued URL expiry and cleanup timestamps |

`metadata` is mapped as `File.attributes` because SQLAlchemy reserves `metadata`.
Enums use portable VARCHAR/check constraints. Checks enforce nonnegative sizes,
valid SHA-256, temporary expiry, verified READY records, deletion timestamps,
session lifetime and valid multipart layouts. Object identities and session/file
references are unique. Indexes support owner pagination, active expiry, staged
cleanup and pending physical purge. User deletion sets ownership references to
null; it does not cascade-delete files. Upload-session references restrict deletion
of file rows. There is no file-record hard-delete API.

The own-avatar workflow now links `user_profiles.profile_image_file_id` to
`files.id` through migration 0016, with SET NULL on physical file deletion.
The domain validates/promotes private USER_AVATAR files and enforces its own
replacement/retention rules. Other attachments must likewise use explicit domain
FKs and retention rules. See [account settings](../vmis-api-docs/account%20settings/README.md).

## Configuration

Copy the storage variables from `server/.env.example` into your local secret
configuration. `STORAGE_ENABLED=false` keeps the existing backend usable before
storage is configured. Enabling storage requires both endpoints, a private bucket
and dedicated service credentials. Missing/invalid settings fail configuration
validation without displaying secret input values.

```dotenv
STORAGE_ENABLED=true
STORAGE_PROVIDER=s3
S3_INTERNAL_ENDPOINT_URL=http://rustfs:9000
S3_PUBLIC_ENDPOINT_URL=https://storage.example.bt
S3_REGION=us-east-1
S3_ACCESS_KEY_ID=<dedicated-vmis-service-key>
S3_SECRET_ACCESS_KEY=<secret-from-your-secret-store>
S3_PRIVATE_BUCKET=vmis-private
S3_ADDRESSING_STYLE=path
STORAGE_AUTO_CREATE_BUCKETS=false
```

Endpoints are origins, without credentials, path prefixes, queries or fragments.
The public endpoint must be accessible by the browser, preserve signed host/port/
scheme and use HTTPS in production. Do not rewrite an already signed internal URL
to an external hostname; that invalidates the signature. The public endpoint must
serve the S3 API, not the RustFS console. Use TLS certificate verification; the
adapter does not disable it.

| Setting | Default and meaning |
| --- | --- |
| `S3_REGION` / `S3_ADDRESSING_STYLE` | `us-east-1` / `path` |
| `S3_CONNECT_TIMEOUT_SECONDS` / `S3_READ_TIMEOUT_SECONDS` | 3 / 30 seconds |
| `S3_MAX_POOL_CONNECTIONS` | 16, also bounds worker-thread SDK concurrency |
| `S3_RETRY_MAX_ATTEMPTS` | 3 total SDK attempts, standard retry mode |
| `S3_PRESIGNED_UPLOAD_TTL_SECONDS` | 900; permitted 30..3600 |
| `S3_PRESIGNED_DOWNLOAD_TTL_SECONDS` | 300; permitted 30..900 |
| `S3_PRIVATE_BUCKET` | Required when enabled; all current upload APIs use it |
| `S3_PUBLIC_BUCKET` | Reserved optional configuration; not used for current uploads |
| `S3_SERVER_SIDE_ENCRYPTION` | Unset; optionally AES256 only after deployment verification |
| `STORAGE_AUTO_CREATE_BUCKETS` | false; explicit development-only opt-in |
| `FILE_MAX_UPLOAD_SIZE_BYTES` | 1 GiB global maximum; configuration caps at 5 GiB for single-operation publication copy |
| `FILE_DOCUMENT_MAX_SIZE_BYTES` | 1 GiB, capped by the global maximum |
| `FILE_IMAGE_MAX_SIZE_BYTES` | 10 MiB, capped by the global maximum |
| `FILE_CHECKSUM_MAX_SIZE_BYTES` | 64 MiB; optional checksum requests above it are rejected at initiation |
| `FILE_TEMPORARY_TTL_HOURS` | 24 hours; refreshed once upon successful completion |
| `FILE_UPLOAD_SESSION_TTL_SECONDS` | 3600; must cover the upload URL TTL |
| `FILE_CLEANUP_GRACE_SECONDS` | 300 after the last issued upload URL expires |
| `MULTIPART_UPLOAD_THRESHOLD_BYTES` | 25 MiB; `/uploads` selects multipart at/above this size |
| `MULTIPART_PART_SIZE_BYTES` | 8 MiB; configurable between 5 MiB and 5 GiB |
| `MULTIPART_MAX_PARTS` | 1000; configurable up to 10,000 |

Changing credentials in the environment/secret store and restarting the backend
rotates the configured clients without changing file records. Credentials and
presigned URLs are never stored in PostgreSQL.

Standard SigV4 presigned URLs necessarily contain the signing key's public
identifier in `X-Amz-Credential`. That identifier is not a usable secret key. The
API never exposes separate credential fields or the secret access key; the entire
signed URL is nevertheless a temporary bearer credential and must remain private.

## Private bucket and dedicated service identity

An infrastructure operator should create the private bucket and a named VMIS IAM
user/service account in the RustFS Console, attach a bucket-scoped policy and
place its credentials in the backend secret store. Do not reuse RustFS root
credentials or grant Console/admin APIs. FastAPI does not provision IAM, change
bucket policies/CORS, or create production buckets during startup.

Example policy for a dedicated account (replace bucket and environment prefixes):

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "InspectConfiguredBucket",
      "Effect": "Allow",
      "Action": ["s3:ListBucket", "s3:GetBucketLocation", "s3:ListBucketMultipartUploads"],
      "Resource": "arn:aws:s3:::vmis-private"
    },
    {
      "Sid": "VMISPrivateObjects",
      "Effect": "Allow",
      "Action": ["s3:GetObject", "s3:PutObject", "s3:DeleteObject", "s3:AbortMultipartUpload", "s3:ListMultipartUploadParts"],
      "Resource": ["arn:aws:s3:::vmis-private/production/files/*", "arn:aws:s3:::vmis-private/production/staging/*"]
    }
  ]
}
```

`HeadBucket` requires bucket inspection access; copy uses GetObject on its source
and PutObject on its destination, not a made-up `s3:CopyObject` permission.
`ListBucketMultipartUploads` is used to recover known staging sessions whose
provider upload ID was not committed. Add `s3:GetObjectVersion` and
`s3:DeleteObjectVersion` on the same object resources if bucket versioning is
enabled. No S3 ACLs, canned ACLs or public-read headers are used.

For development, scope object permissions to `development/files/*` and
`development/staging/*`. Live compatibility tests additionally need access to
`integration-tests/*`; grant that to a test identity or dedicated test bucket.
Never test by replacing or deleting existing application objects.

Install a lifecycle rule to abort incomplete multipart uploads and expire
`<environment>/staging/` objects after a conservative retention window (for
example two days). For versioned buckets, also expire **noncurrent staging
versions**. Keep a separate retention policy for verified final objects. This
safety net handles requests still in flight past their signature expiry and
process failure around external side effects; application cleanup remains the
primary mechanism. Test lifecycle behavior on your deployed RustFS version.

## Browser CORS and reverse proxy

FastAPI CORS and RustFS CORS are separate. The browser sends file bytes directly
to RustFS, so the S3 listener/bucket must allow your exact frontend origins.
RustFS documents the S3 listener allowlist as `RUSTFS_CORS_ALLOWED_ORIGINS`; the
Console has a separate setting. See the
[RustFS CORS reference](https://docs.rustfs.com/en/administration/cors).

Example bucket CORS document, applied explicitly by an infrastructure operator
with a compatible S3 API/CLI after confirming version support:

```json
{
  "CORSRules": [
    {
      "AllowedOrigins": ["https://vmis.example.bt"],
      "AllowedMethods": ["PUT", "GET", "HEAD"],
      "AllowedHeaders": ["Content-Type", "x-amz-meta-file-id", "x-amz-server-side-encryption"],
      "ExposeHeaders": ["ETag", "Content-Disposition", "Content-Length"],
      "MaxAgeSeconds": 300
    }
  ]
}
```

Use a separate development allowlist with `http://localhost:3000`. Do not use a
wildcard production origin. OPTIONS preflights must be handled by the S3 listener/
proxy; OPTIONS is not an S3 bucket AllowedMethods entry. Preserve the public Host,
query, path and signed headers through TLS termination. Expose ETag so multipart
clients can retain it. Send only headers returned by the upload response; never
send the VMIS Authorization bearer header to a presigned storage request.

To inspect the private bucket's rules and explicitly apply a VMIS rule using the
frontend origins in `CORS_ORIGINS`, run from `server/`:

```powershell
uv run python -m scripts.configure_storage_cors
uv run python -m scripts.configure_storage_cors --apply
```

The command retains unrelated bucket rules, uses explicit origins, and does not
change the bucket access policy or make documents public. The configured storage
credentials must permit `s3:GetBucketCORS` and `s3:PutBucketCORS`. This is an
operator command, never an automatic application-startup change. Verify the
actual browser preflight response after applying it; a reverse proxy must also
pass through the resulting CORS headers.

PUT signatures do not provide a POST-policy content-length range. Initiation and
completion enforce declared/observed limits, and wrong multipart sizes are
rejected, but a client can still consume staging storage before rejection. Set
appropriate body/time limits at the storage reverse proxy, staging lifecycle,
tenant quotas and monitoring. The API currently has no shared rate-limit system;
recommended initial gateway limits are about 30 session creations/minute/user
and 300 part-presign requests/minute/user, adjusted for actual workload.

## Policies and validation

Initial server-recognized policies:

| Purpose | Types | Default maximum | Multipart |
| --- | --- | --- | --- |
| `GENERAL_PRIVATE_DOCUMENT` | PDF, JPEG, PNG | 1 GiB | yes |
| `GENERAL_PRIVATE_IMAGE` | JPEG, PNG | 10 MiB | no |
| `USER_AVATAR` | Fully decoded static JPEG, PNG | 5 MiB; 4096 pixels per side | no |

All files are PRIVATE and temporary initially. Clients cannot choose bucket,
object key, owner, status, arbitrary metadata or PUBLIC visibility. Future domains
register a known `UploadPolicy`; the S3 adapter never knows those business purposes.

Validation checks declared size/purpose/MIME/extension before issuing a URL, then
HEAD size, exact expected length, metadata file identity and Content-Type afterward.
The S3 adapter normalizes case-insensitive metadata header names to lowercase,
including RustFS responses such as `File-Id`. Values remain exact; conflicting
case-duplicate keys, missing/wrong file identity and extra metadata are rejected.
It reads at most 8 KiB to detect the actual signature using `filetype`. PNG/JPEG/PDF
signatures must match the declared allowlisted type. SHA-256, when supplied within
the configured verification limit, is streamed in 64 KiB chunks and compared to
the expected digest. Only verified SHA-256 is stored on File. ETag is an object
identity/concurrency token, **not** an MD5 claim.

Signature detection is not a complete image/PDF structural validator and does not
prove a document is benign. HTML, archives, Office documents and arbitrary
OTHER content are not supported by current policies. General downloads force attachment
disposition and an octet-stream response override. General-purpose uploads reject SVG; the dedicated BADGE_ARTWORK purpose separately validates static SVG/PNG. USER_AVATAR additionally verifies structure and pixel decoding using Pillow and rejects animated or oversized images; only these verified images use inline disposition with the detected JPEG/PNG response MIME. Images remain private. See [avatar upload workflow](../vmis-api-docs/account%20settings/README.md). Filename control characters
are rejected, path components removed and unsafe header characters sanitized;
UTF-8 download names use RFC 5987 encoding.

`FileScanner` accepts a ClamAV verdict when configured. Production storage
requires CLEAN for new files and for legacy-file reads. Development can use the
default scanner, which records **NOT_CONFIGURED**.

## Permissions

| Permission | Effect |
| --- | --- |
| `files.upload` | Create own uploads, presign parts and finalize/abort authorized sessions |
| `files.view_own` | List/read/download own private files |
| `files.delete_own` | Soft delete own unattached temporary files |
| `files.view_all` | Read/download another user's private file, with an access event |
| `files.manage` | Cross-owner management of temporary files, explicit purge and storage health |

The RBAC seeder grants all five to ADMIN and the three own-file permissions to
COORDINATOR and VOLUNTEER. Roles/permission activation and role expiry continue to
use existing RBAC checks. Anonymous requests receive 401; permission denial is
403. Another user's file/session is hidden with 404 unless the operation has an
explicit administrative grant. Private filenames/metadata are not disclosed to
unauthorized users. Upload operations still require `files.upload` even with a
cross-owner management grant.

## HTTP API

Prefix `/api/v1/files`. API successes use the existing `{success,message,data}`
wrapper, pagination adds `meta`, and errors use FastAPI `{detail}`. All file API
responses use `Cache-Control: no-store` and `X-Content-Type-Options: nosniff`.

| Method | Suffix | Behavior |
| --- | --- | --- |
| POST | `/uploads` | 201; chooses SINGLE below threshold, MULTIPART at/above it |
| POST | `/uploads/{upload_session_id}/complete` | Verify/publish SINGLE; repeated successful completion returns existing metadata |
| POST | `/multipart/initiate` | 201; explicitly create MULTIPART where policy allows it |
| POST | `/multipart/{upload_session_id}/parts/{part_number}/presign` | Sign one expected part on demand |
| POST | `/multipart/{upload_session_id}/complete` | Verify actual parts, complete S3, validate and publish |
| POST | `/multipart/{upload_session_id}/abort` | Abort active/failed multipart; repeated abort is safe; completed upload cannot be aborted |
| GET | Empty suffix | Paginated own undeleted files |
| GET | `/{file_id}` | Safe metadata; no bucket, key, credentials, multipart ID or URL |
| POST | `/{file_id}/download-url` | Verify READY object exists/unchanged, then sign an attachment GET |
| DELETE | `/{file_id}` | Logical deletion only; retains DB and storage records |
| POST | `/{file_id}/purge` | `files.manage`; physical deletion of an already logically deleted object |
| GET | `/storage/health` | `files.manage`; lightweight HeadBucket status, no bucket details |

There is no public promotion endpoint. Physical purge can defer staging deletion
until its last PUT URL expires plus grace; the final object can be removed sooner.

### Single upload

```json
{
  "filename": "document.pdf",
  "content_type": "application/pdf",
  "size_bytes": 483920,
  "purpose": "GENERAL_PRIVATE_DOCUMENT"
}
```

1. Log in and keep the access JWT in memory/runtime; refresh stays in the cookie jar.
2. POST `/uploads`; capture `file_id`, `upload_session_id`, `upload_url` and
   `required_headers`. For a large document, use the returned multipart layout instead.
3. PUT the original bytes directly to `upload_url` with every returned required
   header. Do not wrap binary data in JSON or multipart/form-data.
4. POST `/uploads/{upload_session_id}/complete`; READY follows verification, not URL generation.
5. GET `/{file_id}`, POST `/{file_id}/download-url`, then GET that URL without VMIS bearer auth.
6. Use a different authenticated account without `files.view_all` to verify metadata/
   download denial. DELETE the test file logically; ADMIN may explicitly purge it.

### Multipart

1. POST `/multipart/initiate` with the same upload fields; retain session, part size/count.
2. Split the original bytes at exactly the returned `part_size_bytes`.
3. Presign each expected part on demand, PUT it directly and record its ETag.
   All nonfinal parts must have the expected size; only the last can be smaller.
4. POST `/multipart/{session}/complete` with all part numbers, ascending and unique:

```json
{"parts":[{"part_number":1,"etag":"0123456789abcdef0123456789abcdef"},{"part_number":2,"etag":"fedcba9876543210fedcba9876543210"}]}
```

The server lists actual uploaded parts, checks count, ETags and sizes, then asks
S3 to assemble them. It verifies the assembled object and publishes it using the
same immutable-key flow. ETags may be submitted with or without their surrounding
quotes; replace the illustrative values above with actual returned ETags.
Abort unfinished sessions explicitly, or let expiry cleanup abort them.

## Lifecycle, transactions and recovery

File: PENDING_UPLOAD → UPLOADED → VALIDATING → READY, or REJECTED/FAILED; logical
deletion sets DELETED and `deleted_at`. UPLOADED/VALIDATING are intermediate states
inside finalization's transaction. Session: INITIATED → UPLOADING → COMPLETED, or
ABORTED/EXPIRED/FAILED. Aborted, failed or expired sessions cannot finalize or
receive new part URLs. Completed uploads return their existing result idempotently.

All writers lock File first and reload its upload session afterward. Cleanup uses
SKIP LOCKED. PostgreSQL and S3 do not share an ACID transaction:

- Initialization commits known UUID/key references before external multipart creation.
  Failed initialization is marked FAILED and the adapter attempts abort compensation.
- Missing staging bytes return 409 so a still-active session can be uploaded/retried.
  Policy/type/size/checksum failure persists REJECTED + FAILED; rejected bytes are not downloadable.
- If S3 multipart completion succeeded before a DB failure, retry validates the
  already assembled staging object rather than completing the provider session twice.
- If publication copy succeeded before a DB failure, retry verifies the final object
  and commits metadata without recopying it. Both keys remain linked to durable records.
- The final immutable copy is signature/checksum-verified again before READY; a
  configured scanner inspects that final copy. ETag preconditions alone are not
  treated as cryptographic proof that scanned/hashed source bytes were preserved.
- Purge records success after storage deletion. If its DB commit fails, repeated
  deletion is safe; a storage failure leaves cleanup retryable.
- Lost multipart IDs are recovered by listing only the exact known staging key.
  Bucket lifecycle is a second safety net for process death/in-flight uploads.

Clients must retain session/file IDs. Do not blindly retry a creation request after
an uncertain response: each create intentionally produces a new file identity.

## Future domain integration

```python
from app.modules.files.services import FileService

service = FileService(session, settings)
file = await service.require_attachable_file(
    actor, file_id, allowed_purposes={"GENERAL_PRIVATE_DOCUMENT"}
)
# Create the future domain record referencing file.id in this same transaction.
await service.promote_file(
    actor, file.id, allowed_purposes={"GENERAL_PRIVATE_DOCUMENT"}
)
await session.commit()
```

Promotion requires a ready, undeleted, unexpired, purpose-compatible file owned by
the attaching user. It sets `is_temporary=false`, clears expiry and **does not commit**;
the caller commits/rolls back its domain reference and promotion together. Generic
delete/purge endpoints reject promoted files even for administrators; future domain
services must authorize retention/deletion before changing their lifecycle. The
cleanup service has an explicit internal allow_persistent_purge option for such
authorized future retention jobs; the ordinary sweep never enables it.

For cross-user domain downloads, use `create_domain_download_url(file_id,
actor=authenticated_actor, authorize=your_async_domain_authorizer)`. The required callback must authorize
that exact record using the future domain relationship. It is an internal service
method, never an unauthenticated HTTP bypass. Retain domain authorization/retention
rules in the domain, and keep provider details inside Files.

## Cleanup and observability

```powershell
uv run python -m app.scripts.cleanup_files --limit 100
```

Run from `server/` via cron, Task Scheduler or an existing future worker, for
example every five minutes. Each run handles at most 100 candidates by default
(maximum 1000), aborts expired multipart sessions, purges expired temporary/deleted
objects, and removes staging only after the last issued signature expiry plus
grace. Successful staged/purged timestamps prevent duplicate work. DB file/session
records are retained. Failures produce safe events and exit code 1; retry later.
Persistent/promoted files are not expired by the temporary-file sweep.
Existing presigned GET links remain usable until their short expiry or physical
object deletion; soft deletion prevents new links but does not revoke prior signatures.

Structured JSON events include operation, file/session UUID, actor UUID and safe
status fields. Admin metadata/download access, initialization, completion,
rejection, abort, logical deletion, purge and promotion requests have events.
They exclude object keys, filenames, content, Authorization, credentials and full
signed URLs. Boto3/botocore/HTTP debug logging is suppressed during app/CLI startup.
Send these events to your deployment's log collector for retention; there is no
new durable database audit ledger or metrics exporter. Add those through existing
infrastructure when available.

`GET /health/live` reports process liveness. `GET /health/ready` checks PostgreSQL
and, when enabled, HeadBucket; an unavailable required dependency gives 503.
Disabled storage is explicitly reported as disabled. Neither health endpoint
reveals keys, signed URLs, endpoints or bucket names. Metadata operations can
continue while storage is down; upload/download/storage operations fail safely.

## Verification and manual collections

From `server/`, run static/unit checks without a real storage deployment:

```powershell
uv sync --group dev
uv run mypy app
uv run pytest tests/test_file_validation.py tests/test_object_storage.py -q
```

For real PostgreSQL/API tests, use the already migrated disposable validation DB,
not an application DB:

```powershell
$env:DATABASE_URL = (Get-Content '.locations-test.env').Substring(13)
$env:TEST_DATABASE_URL = $env:DATABASE_URL
uv run alembic upgrade head
uv run alembic check
uv run pytest -q -p no:cacheprovider
```

Files integration tests inject `FakeObjectStorage` at the service boundary. Adapter
tests use Botocore Stubber for exact calls and exercise real local SigV4 signing.
These tests do not prove compatibility with a deployed RustFS instance.

Configure the real/test endpoint and dedicated test-prefix permissions, then opt in:

```powershell
$env:RUN_STORAGE_INTEGRATION_TESTS = 'true'
uv run pytest tests/test_storage_live.py -q -p no:cacheprovider
```

The live test creates only `integration-tests/<UUID>/` objects and exercises
HeadBucket, presigned PUT/GET, HEAD, conditional Range GET, streamed SHA-256,
conditional copy, delete, multipart creation/part PUT/list/complete and abort.
The externally signed hostname must be reachable from the test machine.
No automatic IAM/bucket/CORS changes are made.

RustFS publishes a [tested subset of S3 behavior](https://docs.rustfs.com/en/reference/s3-compatibility),
not a promise of full AWS equivalence. Live validation must pass on your exact
deployment before production rollout, including response overrides, copy
preconditions, metadata, multipart listing and any optional encryption/versioning.

See the checked-in **Files** Bruno folder. The historically referenced
`postman/VMIS_Files.postman_collection.json` export is absent in this checkout.
Prepare local sample PDF/part
files with `uv run python scripts/prepare_file_upload_samples.py`, then follow the
collection Docs; byte transfers go directly to presigned URLs. Expiration tests
require intentionally waiting beyond a test session expiry; they are not faked
as ordinary missing-upload errors.

Common failures: 401 means login/token trouble; 403 means permission/Origin denial;
404 hides missing or unauthorized private records; 409 indicates lifecycle or
object consistency; 413 means configured size/part-count limit; 422 means unsafe
input/content; 503 means configuration/storage/scanning availability. Signature
errors usually indicate mismatched host, signed headers, proxy rewriting or clock
skew. Empty CORS/ETag exposure prevents browser multipart even when SDK tests pass.
