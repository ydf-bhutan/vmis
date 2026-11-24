# Deployment and operations boundaries

## What exists

The repository provides Next build/start commands, a FastAPI/Uvicorn entry point, Alembic/seeding workflows, private S3-compatible integration, Celery/email workers, health endpoints and a local Redis compose file. It does not provide a verified full production application deployment, application Dockerfiles, production proxy/IaC or a running GovTech environment.

[Local Redis compose](../server/compose.notifications.yml) uses Redis 8-alpine, localhost-only 6379, persistent volume/AOF, health check and no-eviction configuration. It is development infrastructure; it is not a complete secure production Redis deployment.

## Configuration and process responsibilities

Vimo stores settings-page credentials encrypted server-side; retain the stable encryption secret separately from database backups and use the same secret on every server instance. Generic endpoints remain operator-configured; see [Vimo setup](../client/features/assistant/README.md). All API workers must share the same private Redis URL, Vimo stream namespace and maximum active-stream limit for consistent shared admission. Redis is required for chat and admission fails closed when unavailable. Use appropriate no-eviction and availability configuration; Redis state loss can briefly weaken admission guarantees until live streams detect lost leases. HTTP connection pool limits are per worker. Size provider quotas, concurrency and PostgreSQL for the deployment, then validate with load tests. Apply migrations only to the confirmed target, and configure provider data-handling terms before enabling chat.

| Component       | Actual repository mechanism                                | Operator responsibility                                                                                |
| --------------- | ---------------------------------------------------------- | ------------------------------------------------------------------------------------------------------ |
| Client          | `pnpm build`, then `pnpm start`                            | Approved hosting, frontend origin, network/font build needs; public API origin set before build        |
| API             | `uv run uvicorn app.main:app --host 127.0.0.1 --port 8000` | Supervision, compatible network binding/proxy, private configuration, capacity and TLS                 |
| PostgreSQL      | Async URL/session, Alembic history and schema constraints  | Correct target, credentials/backups, current applied revisions, pool sizing and restores               |
| Private storage | Provider-neutral S3 adapter and Files policies             | Buckets/IAM, internal/public endpoints, HTTPS, storage CORS/ETag exposure, lifecycle/quotas/encryption |
| Redis/Celery    | JSON ID-only queues, workers/Beat and reconciliation       | Private/authenticated broker, process supervision, one Beat per namespace, availability and monitoring |
| SMTP            | TLS/STARTTLS adapter and durable SQL jobs/quotas           | Approved mailbox/provider, sender limits, secret rotation and delivery monitoring                      |

Values in `.env.example` and Settings are defaults/examples, not proof of deployed configuration. Do not expose real credentials in a release checklist or terminal transcript.

## Production-sensitive settings

- Set APP_ENV=production and correct JWT issuer/secret, explicit CORS origins, frontend URL and secure refresh cookies for HTTPS.
- Production private-storage public endpoint requires HTTPS. Automatic bucket creation is development-only; provision production buckets/permissions independently.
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
and initial or repeated requests for an email verification code. It requires a
fresh token in the `X-Turnstile-Token` header for each protected request. Keep
existing lockouts and verification code limits in place.

Current worker entry points from `server/`:

```sh
uv run python -m app.scripts.notification_worker
uv run python -m app.scripts.notification_worker --beat
```

The compatibility email entry point forwards to the same worker CLI. `--once` publishes a reconciliation tick and exits; it is not a guarantee every job was synchronously delivered. The same durable tick publishes due announcements, so deployments using scheduled announcements must supervise the worker and Beat even when email delivery is not needed. See [notifications](../server/docs/notifications.md) and [announcements](../server/docs/announcements.md).

## Release checks to establish, not claimed results

Before a real release, validate the approved environment, schema/grants, auth/cookie/origin paths, private upload/complete/domain-download flows, workers and retry recovery, backup/restore, retention/cleanup and real browser workflows. Existing scripts can mutate data/storage; inspect isolation first. Do not run application DB downgrades or bucket changes merely as documentation checks.

`/health/live` verifies process liveness. `/health/ready` checks DB and enabled private storage; it does not prove broker/worker/SMTP health. Queued/SENT/inbox-delivered are distinct states. Add operational checks only under a separate authorized implementation task.

No automatic cleanup deployment was found: file-cleanup CLI needs an operator schedule. Existing presigned capabilities survive until expiry; account/role changes prevent new URLs but are not instant revocation of issued ones.

## CI state

[Client workflow](../.github/workflows/client-ci.yml) defines frozen pnpm installs, tests, lint, typecheck and build. [Server workflow](../.github/workflows/server-ci.yml) defines unit tests and selected PostgreSQL integration tests. Both include `development`; workflow files do not establish successful hosted runs or deployment. See [testing](TESTING.md) for scope.

## Unknown production facts

Actual infrastructure access, domains/proxy, provider/IAM configuration, backups/recovery tests, production permissions/retention, capacity, monitoring and YDF/GovTech acceptance were not verified. Hosting direction in the proposal is an intention, not a deployed architecture. [Status snapshot](PROJECT_STATUS.md) and [security](SECURITY.md) identify implementation limits requiring release-specific work.

## Event document exports

After `uv sync --locked`, install the matching browser runtime for event certificate PDFs with `uv run playwright install chromium`. On Linux deployment images, use `uv run playwright install --with-deps chromium` during image provisioning. Install the browser under the account/cache used by the API process.

Event report DOCX exports use the checked-in Y-VIA template. Report PDF exports additionally require LibreOffice on the API host. Set `LIBREOFFICE_PATH` to the `soffice` executable or make `soffice`/`libreoffice` available on PATH. Standard Windows LibreOffice installations are also discovered automatically. A missing converter produces an explicit 503 response; DOCX downloads continue to work. No conversion service is started by migrations or application startup.

Apply migrations through `20261102_0082`, then run the idempotent RBAC seeder so existing administrators receive event-wide management and certificate-template permissions. Existing custom-role grants are retained; assign new capabilities deliberately.
