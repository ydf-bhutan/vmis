# Deploy VMIS to Vercel and Coolify

Use two HTTPS domains on the same site, for example `volunteer.example.org`
for Vercel and `api.example.org` for Coolify. VMIS uses Lax authentication
cookies. Pairing a default `*.vercel.app` address with an unrelated API
domain breaks browser session refresh. Keep production data and credentials
out of Vercel previews. Use an isolated staging stack and same-site domains
for authenticated preview tests.

## 1. Deploy the API in Coolify

1. Connect the repository to a **Docker Compose from Git** application.
   Select the release branch, use `/` as the base directory, and use
   `/compose.production.yml` as the Compose location. The API, notification
   worker, and Beat scheduler use the same [backend Dockerfile](../server/Dockerfile).
2. Under **Domains**, select the `api` service and enter
   `https://api.example.org:8000`. Coolify routes public HTTPS traffic on 443
   to internal port 8000. Give the other services no domain or host port.
   Leave **Connect to Predefined Network** off unless a separate service
   requires it. If the proxy requires forwarded-header handling, set
   `FORWARDED_ALLOW_IPS` to the trusted Coolify proxy address or subnet.
3. Populate the runtime environment variables from the
   [Coolify example](../deploy/coolify.env.example). Generate independent
   URL-safe values for `POSTGRES_PASSWORD`, `VMIS_DATABASE_PASSWORD`, and
   `REDIS_PASSWORD`, for example by running `openssl rand -hex 32` separately
   for each one. Keep the values stable after the volumes are initialized.
   Set secrets as runtime variables in Coolify.
   Set `FRONTEND_URL` to the exact Vercel custom origin with no trailing slash.
   It also supplies the CORS origin.
4. Set up SMTP and a private S3-compatible bucket before deploying. Scope IAM
   to that bucket. Configure bucket CORS for the frontend origin and the
   presigned upload methods/headers, with `ETag` exposed for multipart uploads.
   The public object-storage origin must use HTTPS and be reachable by
   browsers. The Compose scanner is private and its signature volume persists.
   The stack limits each upload to 20 MiB. Match both the API and scanner
   limits if you change that size.
5. For a **new database**, set `VMIS_BOOTSTRAP_ADMIN=true` and
   `VMIS_SEED_REFERENCE_DATA=true`, and supply `ADMIN_*`. Deploy and check
   that `database-release` exits successfully before logging in. After the
   first successful login, clear the admin bootstrap values and set both flags
   to `false`. They are only passed to the release container.

The release job upgrades PostgreSQL to Alembic `head` under an advisory lock,
reconciles built-in permission definitions, and optionally seeds the official
Bhutan geography and Organization / Institution types. Existing role grants
and admin passwords are preserved. The first-admin option only creates an
account in an empty users table. For a populated database with no usable
administrator, use the existing [administrator recovery procedure](DATABASE.md).
On subsequent deployments, an exited `database-release` with status 0 is
expected. Keep one Beat instance per stack.

The bundled PostgreSQL initializes a dedicated non-superuser VMIS owner and
stores data in `postgres-data`. Changing an environment password alone does
not rotate the credentials already stored in PostgreSQL. For an existing
deployment, rehearse on a copy, restore into the intended volume before
running the release job, verify ownership and grants, and confirm the Alembic
revision. Review migration compatibility before deploying over live traffic.

## 2. Deploy the frontend in Vercel

Import the same repository and select **Next.js**, the **`client`** root
directory, and **Node.js 22.x**. Assign the custom frontend domain.
[Vercel configuration](../client/vercel.json) uses Corepack to run the pnpm
version pinned in `package.json`. Set these Production environment variables
before building:

| Variable | Value |
| --- | --- |
| `ENABLE_EXPERIMENTAL_COREPACK` | `1` |
| `NEXT_PUBLIC_API_BASE_URL` | The Coolify HTTPS API origin, e.g. `https://api.example.org`. Leave off `/api/v1`. |
| `NEXT_PUBLIC_TURNSTILE_SITE_KEY` | The matching public site key if Turnstile is enabled on the API. |

Configure DNS using the records provided by each platform. Check the deployed
client with a synthetic account, including sign-in, cookie refresh on reload,
and email verification. Rebuild when a `NEXT_PUBLIC_*` value changes.

## 3. Initialize Vimo guidance

The Compose stack runs Ollama and Qdrant as private services with persistent
model and index volumes. `guide-index` downloads `nomic-embed-text:v1.5` on
first use and publishes the checked-in guide catalog to Qdrant. On later
deploys it reuses the downloaded model and updates the versioned collection.
Check the job logs for the number of published guides. An index failure
leaves the API running, with keyword search available in place of semantic
guidance.

Keep Ollama on CPU unless your Coolify host has a configured GPU runtime.
Allow model downloads from the Ollama registry and budget disk for the
image and model. To defer indexing, set `VMIS_INDEX_GUIDES=false`. To retry
the job after fixing its service or registry access, recreate `guide-index`
or execute this command in the API container:

```sh
python -m app.modules.assistant.guidance.index --apply --pull-private-model
```

Select the online chat provider and model in **Assistant Settings** after
provider approval. The embedding service is dedicated to guidance and the
existing chat provider choice is independent.

## 4. Verify and operate

- Check `/health/ready` and `/health/worker` on the Coolify API URL. Test
  inbox delivery, private upload/preview, and a worker restart with synthetic
  accounts before opening registration.
- Set the stable certificate signing PEM if certificates are enabled and
  verify issuance, download and public verification. The backend image
  includes Chromium and LibreOffice for PDF output.
- Schedule `python -m app.scripts.cleanup_files` against the API service in
  Coolify. Back up PostgreSQL and protected key material, and periodically
  verify a restore. Retain the named volumes when redeploying.
- For local validation of the configuration, run this without loading any
  production secrets:

  ```sh
  docker compose --env-file deploy/coolify.env.example -f compose.production.yml config --quiet
  ```

## What exists

The repository provides Vercel build configuration and a Coolify Compose stack.
Live hosting, DNS, provider accounts, secrets and monitoring are configured
in the deployment environment.

[Local Redis compose](../server/compose.notifications.yml) uses Redis 8-alpine, localhost-only 6379, persistent volume/AOF, health check and no-eviction configuration. It is development infrastructure; it is not a complete secure production Redis deployment.

### Public API read cache

Apply migration `20261213_0149` before starting the updated API. The read cache defaults to enabled and uses the existing `REDIS_URL`. Set `READ_CACHE_ENABLED=false` and restart the API workers to bypass the cache. PostgreSQL continues recording revisions while reads are bypassed. The cache is optional for API readiness. Keep the existing Redis eviction policy for Celery and Vimo.

| Cached read | Cache scope | Base TTL |
| --- | --- | --- |
| Landing map overview and district details | One shared public aggregate snapshot | 60 seconds |
| Public Resource Library and represented categories | First page only. Browse uses 12 or 20 rows, newest-first order, and a fixed format filter. Categories use 20 rows. | 120 seconds |
| Public qualifications | First unfiltered page of 20 active qualifications | 300 seconds |

Keys are prefixed with `vmis:read-cache:` and use `APP_ENV`, `NOTIFICATION_NAMESPACE`, and a payload format version. Keep deployment namespaces distinct when sharing Redis. There are 13 fixed data keys and at most one short-lived fill lease per key. The combined payload limit per namespace is 896 KiB, before Redis key and allocator overhead. TTL jitter spreads out expiry. Searches, deeper pages, arbitrary category filters, resource details and downloads, and authenticated or scoped reads use their existing paths. The existing HTTP cache headers and visibility checks still apply.

PostgreSQL stores a separate revision for each public projection. Triggers collect changes to its source tables, including visibility, status, deletes, and related records. They update the revision in the same transaction as the source changes, with write locks deferred until commit. Each Redis hit checks the current PostgreSQL revision. A committed change therefore makes old entries unusable even if Redis was offline during the write. Rolling back a write keeps the prior revision. API and database migrations should use compatible versions through deployment.

Each API worker uses a pool of up to eight connections for the cache. Redis commands have a 60 ms deadline and workers briefly bypass Redis after connectivity or command failures. Workers waiting on another fill can wait up to 150 ms before reading PostgreSQL. This bounds cache wait time and can still allow concurrent PostgreSQL reads during slow fills or Redis outages. Monitor Redis memory, API latency and database load during rollout. Enable DEBUG logging to sample hit, miss and rejected-payload events during investigation. The warning `read_cache_redis_unavailable` identifies periods when the API bypasses Redis. Neither log includes data values or credentials.

## Configuration and process responsibilities

Vimo stores settings-page credentials encrypted server-side; retain the stable encryption secret separately from database backups and use the same secret on every server instance. Generic endpoints remain operator-configured; see [Vimo setup](../client/features/assistant/README.md). All API workers must share the same private Redis URL, Vimo stream namespace and maximum active-stream limit for consistent shared admission. Redis is required for chat and admission fails closed when unavailable. Use appropriate no-eviction and availability configuration; Redis state loss can briefly weaken admission guarantees until live streams detect lost leases. HTTP connection pool limits are per worker. Size provider quotas, concurrency and PostgreSQL for the deployment, then validate with load tests. Apply migrations only to the confirmed target, and configure provider data-handling terms before enabling chat.

For an initial release, leave Vimo disabled in Assistant Settings and leave external tracing off until the organization has approved the provider's data handling, conversation retention and deletion, and trace access. Set a separate `VIMO_CREDENTIAL_ENCRYPTION_KEY` before storing provider credentials. Size the shared Vimo admission budget for combined chat, AI shortlist interpretation, and Y-VIA drafting traffic. Validate that mix through the staging proxy with synthetic data before enabling the production provider.

| Component       | Actual repository mechanism                                | Operator responsibility                                                                                |
| --------------- | ---------------------------------------------------------- | ------------------------------------------------------------------------------------------------------ |
| Client          | `pnpm build`, then `pnpm start`                            | Approved hosting and the deployed HTTPS API origin at build time                                      |
| API             | `uv run uvicorn app.main:app --host 127.0.0.1 --port 8000` | Supervision, compatible network binding/proxy, private configuration, capacity and TLS                 |
| PostgreSQL      | Async URL/session, Alembic history and schema constraints  | Correct target, credentials/backups, current applied revisions, pool sizing and restores               |
| Private storage | Provider-neutral S3 adapter and Files policies             | Buckets/IAM, internal/public endpoints, HTTPS, storage CORS/ETag exposure, lifecycle/quotas/encryption |
| Redis/Celery    | JSON ID-only queues, workers/Beat and reconciliation       | Private/authenticated broker, process supervision, one Beat per namespace, availability and monitoring |
| SMTP            | TLS/STARTTLS adapter and durable SQL jobs/quotas           | Approved mailbox/provider, sender limits, secret rotation and delivery monitoring                      |

Values in `.env.example` and Settings are defaults/examples, not proof of deployed configuration. Do not expose real credentials in a release checklist or terminal transcript.

## Production-sensitive settings

- Set `APP_ENV=production` with a deployment-specific JWT secret, an HTTPS `FRONTEND_URL`, explicit HTTPS CORS origins including the frontend, and secure refresh cookies. Host the frontend and API on the same schemeful site or use one HTTPS origin with path-based routing so the Lax cookies work. Build with the deployed HTTPS API origin.
- Enable email delivery and verify the production sender and inbox delivery for registration verification, invitation and staff-initiated recovery.
- Production private-storage public endpoint requires HTTPS. Automatic bucket creation is development-only; provision production buckets/permissions independently.
- Production with private storage requires a private ClamAV daemon. Keep signatures current, limit network access to the VMIS API, and match ClamAV stream and scan limits to accepted object sizes. See the [storage guide](../server/docs/storage.md).
- Set NOTIFICATIONS_WORKER_IN_APP=false outside development. Supervise workers separately using the current notification runtime, not the old EMAIL_WORKER_IN_APP documentation path.
- Keep browser NEXT_PUBLIC values free of secrets; build-time origin changes require a new client build.
- Choose connection pool/worker concurrency, namespace and transport timeouts according to actual capacity; defaults are not load-test evidence.

### Enable Turnstile

Create a Managed widget with the hostname of `FRONTEND_URL`. Set
`TURNSTILE_SECRET_KEY` in the API environment and build the client with the
matching `NEXT_PUBLIC_TURNSTILE_SITE_KEY`. Deploy both together. Environments
with both values unset can run without Turnstile. A deployment with a Content
Security Policy must allow `https://challenges.cloudflare.com` for scripts and
frames.

The API checks signup, password sign-in, password-based verification sessions,
initial or repeated requests for an email verification code, and self-service
password reset requests, and password setup using invitation or recovery links. It requires a
fresh token in the `X-Turnstile-Token` header for each protected request. Keep
existing lockouts and verification code limits in place.

Self-service password reset requires both Turnstile keys, `EMAIL_ENABLED=true`,
a running email worker, and Redis. The existing email queue sends reset links
that expire after 30 minutes. Configure trusted proxy forwarding so the API
receives the client's IP for request limits.

Current worker entry points from `server/`:

```sh
uv run python -m app.scripts.notification_worker
uv run python -m app.scripts.notification_worker --beat
```

The compatibility email entry point forwards to the same worker CLI. `--once` publishes a reconciliation tick and exits; it is not a guarantee every job was synchronously delivered. The same durable tick publishes due announcements, so deployments using scheduled announcements must supervise the worker and Beat even when email delivery is not needed. See [notifications](../server/docs/notifications.md) and [announcements](../server/docs/announcements.md).

## Release checks to establish, not claimed results

Before a real release, validate the approved environment, schema/grants, auth/cookie/origin paths, private upload/complete/domain-download flows, workers and retry recovery, backup/restore, retention/cleanup and real browser workflows. Existing scripts can mutate data/storage; inspect isolation first. Do not run application DB downgrades or bucket changes merely as documentation checks.

`/health/live` verifies process liveness and `/health/ready` checks the database, enabled private storage and the configured malware scanner. Monitor `/health/worker` separately. It reports unavailable Redis or a missing recent successful reconciliation heartbeat from the worker. Use the restricted `/api/v1/admin/emails/stats` endpoint to alert on the oldest pending email and undispatched event. Verify SMTP inbox delivery using a synthetic account.

Schedule `uv run python -m app.scripts.cleanup_files` from `server/` on one supervised host and enable bucket lifecycle rules for abandoned staging uploads. Existing presigned downloads remain usable until expiry.

## CI state

[Client workflow](../.github/workflows/client-ci.yml) defines frozen pnpm installs, tests, lint, typecheck and build. [Server workflow](../.github/workflows/server-ci.yml) defines unit tests and selected PostgreSQL integration tests. Both include `development`; workflow files do not establish successful hosted runs or deployment. See [testing](TESTING.md) for scope.

## Unknown production facts

Actual infrastructure access, domains/proxy, provider/IAM configuration, backups/recovery tests, production permissions/retention, capacity, monitoring and YDF/GovTech acceptance were not verified. Hosting direction in the proposal is an intention, not a deployed architecture. [Status snapshot](PROJECT_STATUS.md) and [security](SECURITY.md) identify implementation limits requiring release-specific work.

## Event document exports

After `uv sync --locked`, install the matching browser runtime for certificate PDFs with `uv run playwright install chromium`. On Linux deployment images, use `uv run playwright install --with-deps chromium` during image provisioning. The API and notification reconciliation worker both need the rendering runtime. Keep the worker and its scheduler running so approved event requests and badge entitlements are processed. Supply the signing key and passphrase to the worker through the deployment secret manager. The production Compose backend image installs Chromium and LibreOffice for both processes.

Event report DOCX exports use the checked-in Y-VIA template. Report PDF exports additionally require LibreOffice on the API host. Set `LIBREOFFICE_PATH` to the `soffice` executable or make `soffice`/`libreoffice` available on PATH. Standard Windows LibreOffice installations are also discovered automatically. A missing converter produces an explicit 503 response; DOCX downloads continue to work. No conversion service is started by migrations or application startup.

From `server/`, verify the target, take a restorable backup, and run `uv run alembic upgrade head`. Rehearse the upgrade against a restored copy and compare record counts and existing role grants, especially across the role consolidation and catalog removals. Bootstrap an empty installation using the [database seeding instructions](DATABASE.md). Verify event management and certificate-template access for intended roles before enabling issuance.

### Authenticator app sign-in

Apply revision `20261128_0123` before deploying the updated API. Set
`MFA_ENCRYPTION_KEYS` on every API replica to the same independent Fernet key
from the deployment secret store. Generate it in a trusted environment with
`uv run python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`
from `server/`. Store the output directly in the secret store. Back up the keys
separately from the database and maintain accurate time synchronization on API hosts.

Enrollment remains unavailable until keys are configured. Existing enrolled
accounts fail closed if their secret cannot be decrypted. To rotate a key,
deploy the new key alongside the old keys on all replicas, then make the new key
first in the comma-separated list on all replicas. Successful factor verification
rewraps the secret with the first key. Keep earlier keys available while any
stored secret or usable backup still requires them. The migration rejects
downgrade while authenticator state exists.

Users enroll under **Account settings → Security** and save the recovery codes
outside VMIS. A recovery code plus the password can restore sign-in or disable
the old factor so a replacement can be enrolled. Support operators must verify
identity using an approved account recovery process when both factors and all
recovery codes are lost. There is no application-level support reset.

## Presentation event seed

For a test deployment, set `VMIS_SEED_PRESENTATION_EVENTS=true` in Coolify and deploy. The database release creates the remaining same-day [Demo] events using Asia/Thimphu time. An existing active administrator, an active event type, and SDGs 3, 4, 11, and 13 are required. Set `VMIS_SEED_REFERENCE_DATA=true` for the same release if the reference catalogs are missing. Set the presentation flag back to false after the release succeeds. Repeating the seed on the same day leaves existing demo events and registrations intact.

The seed creates genuine published events and does not create volunteer registrations or attendance. Volunteers must satisfy the configured participation requirements, register, and have their attendance recorded or reviewed before submitting feedback. The regular notification worker and scheduler finalize attendance after an event ends.
