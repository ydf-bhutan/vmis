# Files subsystem implementation report

Date: 2026-10-05. Scope: generic private object storage and Files infrastructure,
before domain onboarding/attachment workflows.

Local implementation checks passed. **Deployed RustFS compatibility, browser CORS,
optional encryption and bucket-versioning behavior are not verified.** No RustFS
endpoint/bucket/service credentials were available in the backend development
configuration. The opt-in live test was skipped. The configured application DB
was not migrated; database verification used `vmis_locations_validation` only.

## Requested implementation inventory

| # | Topic | Result |
| --- | --- | --- |
| 1 | Repository architecture discovered | FastAPI, Pydantic 2 settings, async SQLAlchemy, layered modules, PostgreSQL, existing bearer/refresh auth, RBAC, wrappers and pagination. No existing Files table/integration/audit service/scheduler/metrics/rate limiter found. |
| 2 | Architecture implemented | Provider-neutral ObjectStorageBackend Protocol and S3 adapter; independent Files models/repositories/schemas/services/routers/policies/constants. No Boto3 in routers, repositories or business domains. |
| 3 | Files created | Object-storage adapter package, Files module, health/model-registration helpers, cleanup CLI, migration/template, file permissions, samples/collection/local-verification tools, seven test/support modules, storage docs, 47 Bruno requests and new Postman assets. See footprint below. |
| 4 | Files modified | Settings, application wiring/lifespan, DB session model registration, Alembic imports, RBAC seeder, shared authentication dependency, dependency manifest/lock, .env.example and README guides. Four existing User/Role model files gained TYPE_CHECKING imports for previously unresolved type annotations. |
| 5 | Database tables | New files and file_upload_sessions. Restrictive file/session references, user SET NULL retention, enums/checks, unique object identities and query/cleanup indexes. No existing File table was duplicated. |
| 6 | Alembic migration | 20261005_0004_add_reusable_files_and_upload_sessions.py follows 20261004_0003. Historical migrations are unchanged. Missing standard revision template restored. |
| 7 | Configuration | STORAGE_ENABLED/PROVIDER, internal/public S3 endpoints, region, dedicated credentials, private/optional public bucket, addressing style, SDK pool/timeouts/retries, upload/download TTL, optional AES256, dev-only auto-create, file/policy/checksum limits, temporary/session TTL and multipart layout. Full defaults in storage.md and .env.example. |
| 8 | Packages | Runtime filetype 1.2.0 added; existing Boto3 reused. Development boto3-stubs with S3 extras added; their Botocore/S3/transfer typing dependencies are locked. |
| 9 | S3/RustFS integration | Explicit SigV4 clients; internal operations/public presigning; path addressing; AnyIO thread workers; safe exception translation; no ACL, MinIO-specific or RustFS admin APIs. SDK calls tested with Stubber; live RustFS not tested. |
| 10 | Upload APIs | POST /api/v1/files/uploads; POST /uploads/{upload_session_id}/complete. Uploads automatically select multipart above threshold; completed results are idempotent. |
| 11 | Download APIs | GET /api/v1/files; GET /{file_id}; POST /{file_id}/download-url. Metadata omits bucket/key/credentials; downloads require READY/unexpired state, authorization and object consistency. |
| 12 | Multipart APIs | POST /multipart/initiate; POST /multipart/{session}/parts/{number}/presign; POST /multipart/{session}/complete; POST /multipart/{session}/abort. Actual parts/count/ETags/sizes verified before assembly. |
| 13 | Lifecycle | File PENDING_UPLOAD, UPLOADED, VALIDATING, READY, REJECTED, FAILED, DELETED. Sessions INITIATED, UPLOADING, COMPLETED, ABORTED, EXPIRED, FAILED. Intermediate verification states are transactional. |
| 14 | Permissions | files.upload, files.view_own, files.delete_own, files.view_all, files.manage. |
| 15 | Role grants | ADMIN receives all five; COORDINATOR/VOLUNTEER receive only upload/view_own/delete_own. Seeder idempotency and grants tested. |
| 16 | Security | Authenticated private uploads, server policy/keys/owner, strict inputs/size/type, sanitized filenames, short-lived URLs, no-store/nosniff, protected metadata, hidden other-user IDs, explicit admin authority, SDK error sanitization, secret-safe settings/logs, no bucket ACLs. Staging prevents post-verification PUT replay. |
| 17 | File validation | Declared size/type/extension checked before initialization; HEAD identity/size/MIME and bounded signature checks afterward. Optional expected SHA-256 is streamed and verified within a configurable limit. The immutable final copy is verified again; ETag is never treated as an integrity checksum. |
| 18 | Temporary handling | Uploads default temporary with expiry; verified temporary lifetime begins at completion. require_attachable_file and transactional promote_file validate ownership, READY, purpose, deletion and expiry. Promotion does not commit independently. |
| 19 | Cleanup | Bounded idempotent CLI/service, SKIP LOCKED, expiry/abort/deletion, latest-signature grace, staging cleanup, known orphan multipart-ID recovery and retryable physical delete. Persistent files are protected from generic deletion/purge and automatic sweeps. |
| 20 | Health | GET /health/live, GET /health/ready, protected GET /api/v1/files/storage/health. Disabled storage is explicit; required dependency failures are 503 without infrastructure secrets. |
| 21 | Unit tests | Filenames/headers, generated keys, purpose/MIME/size limits, signatures, multipart ordering, TLS/settings/secrets, safe JSON events; SDK presigning, exact calls, error translation, bounded reads and worker-thread execution. |
| 22 | Database/API tests | Real PostgreSQL with injected storage Protocol fake; single/multipart flows, ownership/admin boundaries, expiry, checksums/signatures, rejection, promotion, delete/purge/cleanup, recovery, scanner rejection, UUID collision retry and independent-session concurrent completion. |
| 23 | Real RustFS operations | Not executed: configuration absent. Opt-in test covers HeadBucket, PUT/GET signatures, HEAD, conditional range/copy, streamed digest, private anonymous denial, delete, multipart create/upload/list/complete/abort and test-prefix cleanup. |
| 24 | Postman/Bruno | 47 new Files requests each, including binary body templates and manual expiry. Native Bruno converter/schema and JavaScript checked; 47 Bruno requests replayed with 90 assertions against PostgreSQL/API + fake storage. Existing Locations Postman hashes unchanged. |
| 25 | Bucket requirements | Preprovision a private VMIS bucket. No anonymous/public-read policy. Default application startup does not create production buckets. Install staging/incomplete-multipart lifecycle safety nets; account for noncurrent versions if enabled. |
| 26 | CORS requirements | Separate RustFS S3 listener/bucket allowlist, explicit production frontend origins, PUT/GET/HEAD, signed header allowlist and exposed ETag. FastAPI CORS is not a substitute. Actual browser preflights remain unverified. |
| 27 | IAM/service identity | Dedicated bucket/prefix-scoped account; only required S3 read/write/delete/multipart/bucket-inspection actions. Optional version actions only when needed. No root/Console/admin permission. Provisioned identity/policy cannot be attested without deployment access. |
| 28 | Assumptions | S3 API served at origin endpoints; configured private bucket/policy; operator-managed IAM/CORS/lifecycle; current policies PDF/JPEG/PNG; maximum 5 GiB configured object size for ordinary copy publication; checksum cap 64 MiB by default. |
| 29 | Deferred | Volunteer/coordinator/consent/organization/event workflows, public media/CDN, Office/archive/video support, antivirus deployment, persistent audit ledger, metrics exporter, rate-limit framework, processing queues and domain-specific retention policy. |
| 30 | Recommended next task | Configure dedicated RustFS identity/bucket/CORS, run exact live compatibility tests and browser upload checks, then implement onboarding domains using file IDs and FileService attachment/promotion/download authorization. |

## Verification evidence

| Check | Outcome |
| --- | --- |
| Full pytest suite, disposable PostgreSQL + native Bruno packages | **134 passed, 1 skipped**. The skipped test is live RustFS; two pre-existing dependency deprecation warnings remain. |
| Mypy | **123 application source files passed**. Existing missing User/Role forward annotation imports were fixed; untyped filetype import is narrowly configured, without disabling application checking. |
| Focused Ruff lint/format | All created/modified implementation, helper and test files passed. |
| Broad ruff check app alembic tests | Nine existing issues remain in untouched code: six import-order findings and three generic-syntax modernization suggestions in shared responses. They were not represented as passing or changed incidentally. |
| Alembic | Upgrade, verified-empty file-table downgrade to 20261004_0003, re-upgrade to head and alembic check passed on the disposable DB. Existing app database unchanged. |
| TCP FastAPI smoke | Temporary localhost server started and stopped; liveness, DB readiness, OpenAPI, login/refresh/logout, cookie behavior, file permission grants, anonymous denial and disabled-storage 503s passed. |
| RBAC seeds | Actual disposable seed command executed twice, plus transaction-isolated role-scope/idempotency tests. Generated test admin was removed. |
| Logs/keys | TCP logs contained no generated test password, access JWT or signed URL. Safe event formatter excludes sensitive extra fields. Database duplicate bucket/object-key query returned zero. |
| Concurrency | Two independent sessions completed one file; both returned READY and storage copy happened once. |
| Collections | All 12 Files HTTP operations covered; 47 native requests accepted; 90 JavaScript assertions passed. Postman scripts syntax-checked; real Postman UI execution was not performed. |
| Live infrastructure | No RustFS networking, browser CORS, optional encryption/versioning, real IAM provisioning or real object cleanup was claimed. |

## Source footprint

Created implementation:

- `app/integrations/__init__.py` and `app/integrations/object_storage/{__init__,base,config,exceptions,s3}.py`.
- `app/modules/files/`: two separate model files; schemas, constants, policy/access
  registry, repositories, thin routers/dependencies, and file/allocation/validation/
  verification/scanning/cleanup/logging services.
- `app/core/health.py`, `app/db/models.py`, `app/scripts/cleanup_files.py`,
  `app/scripts/__init__.py`, `app/seeders/file_permissions.py`.
- `alembic/script.py.mako`, `alembic/versions/20261005_0004_add_reusable_files_and_upload_sessions.py`.
- `scripts/prepare_file_upload_samples.py`, `scripts/build_files_collections.py`,
  `scripts/validate_files_bruno.cjs`, `scripts/verify_files_local_api.py`.
- `tests/fake_object_storage.py`, `tests/test_file_validation.py`,
  `tests/test_object_storage.py`, `tests/test_files_integration.py`,
  `tests/test_files_concurrency.py`, `tests/test_file_collections.py`, `tests/test_storage_live.py`.
- `docs/storage.md`, this report; `vmis-api-docs/files/`,
  `vmis-api-docs/environments/files local.yml`,
  `postman/VMIS_Files.postman_collection.json`, `postman/VMIS_Files.postman_environment.json`.

Modified integration points:

- `app/core/config.py`, `app/main.py`, `app/db/session.py`, `alembic/env.py`.
- `app/modules/permissions/services/authorization.py` and `app/seeders/seed_rbac.py`.
- Type-only imports in `app/modules/users/models/{user,user_profile}.py` and
  `app/modules/roles/models/{role,user_role}.py`.
- `.env.example`, `pyproject.toml`, `uv.lock`, `README.md`, `vmis-api-docs/README.md`.

Generated binary sample files and verifier logs are confined to gitignored `tmp/`.
No `.env` credentials, presigned URLs or private byte contents were committed.
Frontend and unrelated existing requests remain outside this implementation.

## Practical boundaries

Metadata and domain service interfaces hide infrastructure fields from HTTP clients.
Presigned protocol URLs necessarily contain the public signing identifier, bucket/
key path and, for multipart, provider upload ID; they never contain the secret key.
Treat the entire URL as a secret capability, rather than exporting it with collection
environments or logging it.

Signature checks are not full document/image validation or malware scanning.
The default scan result is NOT_CONFIGURED. Source/final SHA checks run only when
requested and within the configured cap; larger files do not receive a fabricated
checksum. A configured scanner inspects the final immutable copy before READY.

Uploaded staging bytes can consume storage before completion rejects a dishonest
declared size. Apply proxy limits, quotas, staging lifecycle and monitoring. This
implementation does not claim a PUT signature provides a POST-policy size range.

Soft deletion blocks new metadata/download access but previously issued GET
capabilities last until expiry/object removal. Generic deletion/purge and automatic
cleanup protect promoted files; future domains must explicitly authorize their
retention lifecycle. Versioned buckets require appropriate version permissions and
noncurrent-version lifecycle handling; purge removes the recorded published version.

Structured audit events go to deployment logs, not a new durable audit table. Log
collection/retention and any future transactional domain audit records remain
deployment/domain responsibilities.

Setup, commands, API shapes and infrastructure policy examples are in
[storage.md](storage.md); manual collection setup is in
[the Bruno README](../vmis-api-docs/README.md). Compatibility assumptions follow
the [RustFS S3 reference](https://docs.rustfs.com/en/reference/s3-compatibility),
and must be verified on the actual deployment.
