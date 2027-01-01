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
   requires it. Set `FORWARDED_ALLOW_IPS` to the exact ingress proxy IPs
   seen by Uvicorn. See [redis admission and rollout](#redis-admission-and-rollout)
   for the required forwarding checks.
3. Populate the runtime environment variables from the
   [Coolify example](../deploy/coolify.env.example). Generate independent
   URL-safe values for `POSTGRES_PASSWORD`, `VMIS_DATABASE_PASSWORD`, and
   `REDIS_PASSWORD`, `RATE_LIMIT_REDIS_PASSWORD` and `RATE_LIMIT_HMAC_KEY`.
   Run `openssl rand -hex 32` separately for each secret. Keep the values
   stable after the volumes are initialized.
   Set secrets as runtime variables in Coolify.
   Set `FRONTEND_URL` to the exact Vercel custom origin with no trailing slash.
   It also supplies the CORS origin.

   When upgrading the testing stack to the Redis ACL configuration, add
   `RATE_LIMIT_REDIS_PASSWORD` and `RATE_LIMIT_HMAC_KEY` in Coolify and
   verify `FORWARDED_ALLOW_IPS` before deploying. The two Redis passwords
   must be distinct hexadecimal strings of at least 32 characters each.
   Keep the existing `REDIS_PASSWORD` if it meets this requirement. If it
   needs rotation, update any explicit `REDIS_URL` that uses it in the same
   release. Redis keeps its existing `redis-data` volume.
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

By default every service connects as this owner. For a new database, also set the
two audit role passwords and URLs, so that only the audit worker can write the
audit history. An existing database needs one extra step. See
[restrict audit history writes](AUDIT_LOGGING.md#restrict-audit-history-writes).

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
| `NEXT_PUBLIC_SITE_URL` | The public Vercel custom origin, e.g. `https://volunteer.example.org`. Set this in Production only. |
| `NEXT_PUBLIC_TURNSTILE_SITE_KEY` | The matching public site key if Turnstile is enabled on the API. |

Configure DNS using the records provided by each platform. Check the deployed
client with a synthetic account, including sign-in, cookie refresh on reload,
and email verification. Rebuild when a `NEXT_PUBLIC_*` value changes.

Use the primary public domain for `NEXT_PUBLIC_SITE_URL` and redirect alternate
domains to it. Keep Vercelâ€™s system environment variables enabled so the app
can identify preview and staging deployments. Previews and builds without a
valid production site origin send `X-Robots-Tag: noindex, nofollow`.

After deploying, check the homepage canonical, `/robots.txt`, and
`/sitemap.xml` on the public domain. Submit `/sitemap.xml` in
[Google Search Console](https://developers.google.com/search/docs/crawling-indexing/sitemaps/build-sitemap).
Check a public event or resource URL and confirm that an account route sends
`X-Robots-Tag: noindex, nofollow`.

For event sharing, use **Share event** on an open event available to all
volunteers. Verify that the public `/events/<id>` page includes the eventâ€™s
Open Graph title and points to its `/events/<id>/share-image` preview. The
preview uses the uploaded banner or the eventâ€™s built-in design.

## 3. Initialize Vimo guidance

The Compose stack runs Ollama and Qdrant as private services with persistent
model and index volumes. `guide-index` downloads the embedding model
`nomic-embed-text:v1.5` on first use. The workers then compute the meaning of
the platform guides and of published documents by themselves. Without the
model, the API keeps running and searches by words.

Keep Ollama on CPU unless your Coolify host has a configured GPU runtime.
Allow model downloads from the Ollama registry and budget disk for the
image and model. To skip the download, set `VMIS_INDEX_GUIDES=false`. To retry
the job after fixing its service or registry access, recreate `guide-index`
or execute this command in the API container:

```sh
python -m app.modules.assistant.guidance.install_model
```

Select the online chat provider and model in **Assistant Settings** after
provider approval. The embedding service is used only for search, and the
existing chat provider choice is independent.

## 4. Verify and operate

- Check `/health/ready` and `/health/worker` on the Coolify API URL. Test
  inbox delivery, private upload/preview, and a worker restart with synthetic
  accounts before opening registration.
- Configure an alert for an unhealthy `worker`, `notification-maintenance`,
  `email-critical`, `email-regular` or `knowledge-worker` container or a failing
  `/health/worker`. Compose reports the worker unhealthy when no
  reconciliation has succeeded within the heartbeat period. Docker does
  not restart an unhealthy container by itself.
- Also alert on `knowledge_backlog` in the logs: documents are waiting and
  staff cannot publish them. See [Knowledge Base operation](KNOWLEDGE_BASE.md#operate-it)
  for causes, and for rebuilding the search index after Qdrant lost its data.
- Compose rotates each container's logs at 10 MB and keeps five files.
  Ship logs elsewhere if you need a longer history.
- Set the stable certificate signing PEM if certificates are enabled and
  verify issuance, download and public verification. The backend image
  includes Chromium for certificate PDFs.
- Schedule `python -m app.scripts.cleanup_files` against the API service in
  Coolify. Back up PostgreSQL and protected key material, and periodically
  verify a restore. Retain the named volumes when redeploying.
- For local validation of the configuration, run this without loading any
  production secrets:

  ```sh
  docker compose --env-file deploy/coolify.env.example -f compose.production.yml config --quiet
  ```

### Memory caps

Every production container has a memory cap, so a runaway process is stopped
before it exhausts the host. The Compose defaults suit a 16 GB server. On a
4 GB server, set the values in the last column in Coolify and redeploy.

| Variable | Service | Default (16 GB) | 4 GB server |
| --- | --- | --- | --- |
| `API_CONTAINER_MEMORY` | `api` | `1g` | `896m` |
| `DATABASE_RELEASE_CONTAINER_MEMORY` | `database-release` | `1g` | `512m` |
| `WORKER_CONTAINER_MEMORY` | `worker` | `768m` | `384m` |
| `MAINTENANCE_CONTAINER_MEMORY` | `notification-maintenance` | `1g` | `768m` |
| `AUDIT_WORKER_CONTAINER_MEMORY` | `audit-worker` | `512m` | `320m` |
| `EMAIL_CRITICAL_CONTAINER_MEMORY` | `email-critical` | `512m` | `320m` |
| `EMAIL_REGULAR_CONTAINER_MEMORY` | `email-regular` | `512m` | `320m` |
| `KNOWLEDGE_WORKER_CONTAINER_MEMORY` | `knowledge-worker` | `1g` | `512m` |
| `BEAT_CONTAINER_MEMORY` | `beat` | `256m` | `192m` |
| `POSTGRES_CONTAINER_MEMORY` | `postgres` | `2g` | `768m` |
| `SCANNER_CONTAINER_MEMORY` | `scanner` | `2560m` | `1800m` |
| `OLLAMA_CONTAINER_MEMORY` | `ollama` | `1536m` | `640m` |
| `QDRANT_CONTAINER_MEMORY` | `qdrant` | `1g` | `256m` |
| `GUIDE_INDEX_CONTAINER_MEMORY` | `guide-index` | `512m` | `384m` |
| `REDIS_CONTAINER_MEMORY` | `redis` | `768m` | `768m` |
| `CELERY_WORKER_CONCURRENCY` | `worker`, `notification-maintenance` | `2` | `1` |

The containers that always run add up to 13.25 GB of the 16 GB by default.

These values are estimates. Check them against peak usage in `docker stats`,
including a ClamAV signature update, a long scanned PDF in `knowledge-worker` and certificate PDF
generation, which starts Chromium in `api` or `notification-maintenance`.
Raise a cap if `docker inspect` reports `OOMKilled` for its container.

Caps are upper limits and do not reserve memory. On 4 GB they add up to more
than the host has, so simultaneous peaks can still exhaust it. Add 4 GB of
host swap and treat that server as a test or demonstration environment. Avoid
building images there while people are using the system.

## What exists

The repository provides Vercel build configuration and a Coolify Compose stack.
Live hosting, DNS, provider accounts, secrets and monitoring are configured
in the deployment environment.

[Local Redis compose](../server/compose.notifications.yml) uses Redis 8-alpine, localhost-only 6379, persistent volume/AOF, health check and no-eviction configuration. It is development infrastructure; it is not a complete secure production Redis deployment.

### Redis admission and rollout

Apply migration `20261214_0153` before deploying the API. The password attempt columns are additive. Existing account locks retain their original deadlines. The [security policy table](SECURITY.md#api-admission-and-credential-attempts) lists the route coverage, initial rates, bursts and outage decisions.

**Ingress.** Next.js uses the absolute `NEXT_PUBLIC_API_BASE_URL` to call the API directly from browsers. The checked-in client has no API rewrite. In the documented topology, Coolify routes HTTPS for the API through its selected ingress to Uvicorn on port 8000. Inspect the running project to identify Caddy or Traefik and the exact peer IP each replica actually observes. Keep port 8000 unpublished and restrict origin-network membership. Configure the edge to discard untrusted incoming forwarding headers and set or safely append its observed client IP and scheme. If a CDN or load balancer is present, accept its headers only from its configured network and verify the full chain. Set `FORWARDED_ALLOW_IPS` to comma-separated literal IPs of the required trusted proxy hops. Production validates the format. A proxy address change requires updating trust before promotion. Run the checks against the real origin path. [Coolify proxy guide](https://coolify.io/docs/core/networking/proxy/overview) Â· [Uvicorn forwarding behavior](https://uvicorn.dev/deployment/#proxies-and-forwarded-headers)

The limiter reads only Uvicorn's resolved ASGI client address. IPv4-mapped IPv6 maps to IPv4, and IPv6 uses a /64 so IPv6 privacy-address rotation stays within the same budget. A missing, malformed or scoped address uses a shared unknown-source budget. Confirm that unrelated clients map to distinct sources, clients on one NAT share a source and a supplied `X-Forwarded-For` or `X-Real-IP` cannot change an untrusted caller's source. Verify CORS and `Retry-After` using the actual browser origin. Apply ingress request-size, slow-client and connection bounds separately from application request admission.

**Topology and permissions.** [Production Compose](../compose.production.yml) runs Redis 8 in DB 0 on the private data network with AOF and the existing `redis-data` volume. Use one Redis primary for the multi-key admission and notification lease scripts. [The startup script](../deploy/redis-production.sh) builds a Redis ACL file from separately managed, URL-safe hex passwords. The default application's credential keeps the `REDIS_URL` format. It can access only the application key families and notification/Celery channels listed in the ACL. The API uses `RATE_LIMIT_REDIS_URL` with a dedicated `limiter` user that can access only the current limiter namespace and required commands. Neither user can administer Redis. Use separate monitoring credentials when additional diagnostic commands are needed. Keep passwords and the ACL file out of app logs, rendered Compose output and image layers. Compose keeps plaintext Redis traffic inside the private same-host bridge. If traffic crosses an untrusted network, provision Redis TLS and point every applicable consumer at `rediss://` with CA and hostname checks. Validate the ACL, TLS and broker behavior again for a managed or externally hosted Redis instance.

| Consumer | Effective Redis namespace and behavior |
| --- | --- |
| Celery worker, Beat and API publishers | Same `REDIS_URL` and `NOTIFICATION_NAMESPACE`. Existing Kombu `<ns>:celery:` prefix and `<ns>.notifications`, `<ns>.email_critical`, `<ns>.email` queue names are retained; `<ns>.files` carries background image-variant jobs and is consumed by the default worker (not `--email-only`). Queue tasks carry durable identifiers. Preserve the worker reconciliation heartbeat and one Beat per namespace. |
| Notification hints and worker health | Same `REDIS_URL` and `NOTIFICATION_NAMESPACE` for publishers and subscribers. Channels are `<ns>:notifications:<user UUID>`. Reconnects reconcile inbox state through PostgreSQL-backed REST. Lease keys live in the limiter namespace. |
| Public cache | `REDIS_URL`, `APP_ENV` and `NOTIFICATION_NAMESPACE`. Bounded cache footprint and revision checks are described below. |
| Vimo | Same `REDIS_URL`, `VIMO_STREAM_NAMESPACE` and shared stream cap on every API replica. PostgreSQL retains request and provider-usage counters. |
| Limiter and notification leases | `RATE_LIMIT_REDIS_URL` falls back to `REDIS_URL` for local deployments. All replicas use `<ns>:rate-limit:v1:`, the same budgets and a dedicated shared `RATE_LIMIT_HMAC_KEY`. |

Normal admission has a 90 ms end-to-end command deadline that includes waiting for a pooled connection and script-cache recovery. A `NOSCRIPT` response is retried with the script because Redis has confirmed it did not run. A timeout can leave a committed charge, so the request is handled according to the outage policy without replay. After three consecutive errors each API process bypasses Redis commands for two seconds, then permits one recovery probe. A single slow command affects only its own request. The API can start during Redis degradation so health and logout remain available. Workers and Beat wait for Redis health on startup. A Redis restart clears script cache. AOF can restore unexpired keys, and failover or volume loss can clear some live counters and leases. Password, MFA, verification, provider usage, durable jobs and outbox state remain in PostgreSQL. Retry reconciliation can requeue missing broker messages when leases expire. Notification streams reconnect after losing their Redis lease. Cache reads fall back to PostgreSQL.

`RATE_LIMIT_HMAC_KEY` should be independently generated and identical on all replicas. Rotating it starts new buckets and lease identities. Coordinate a single deployment transition and drain live notification streams. Old keys expire on schedule. On first rollout or image rollback, drain the old API replicas so password recovery uses one counter version at a time. The Redis ACL retains scoped access to the legacy recovery counters for rolling back the API image. Source and account values are HMACed with distinct policy/key context and never logged by the limiter. Untrusted identities are bounded in length and gated by earlier source/deployment admission. Configured budgets require a full refill time of at most one hour.

**Sizing.** Compose starts with `REDIS_MAXMEMORY=256mb`, `REDIS_CONTAINER_MEMORY=768m`, `REDIS_MAXCLIENTS=512` and `noeviction`. These are provisional. Leave room for allocator fragmentation, connection buffers, memory outside Redis eviction accounting and AOF rewrite/fork copy-on-write peaks. Measure maximum resident usage and rewrite peaks before tightening the container limit. At defaults each API worker can use up to 16 limiter, eight read-cache, 50 Vimo and one notification Pub/Sub connections, plus short-lived worker-health connections and any broker/publisher use. Multiply 75 by the total `WEB_CONCURRENCY` across replicas, then budget broker pools, Celery worker processes, Beat, reconciliation, monitoring and reconnect overlap. Check actual connected-client peaks before adding workers. Keep cache entries bounded. Split workloads when Redis tail latency, memory pressure or failover requirements interfere with delivery or admission, or when a cache needs independent eviction. [Redis memory and eviction accounting](https://redis.io/docs/latest/reference/eviction/)

**Staging and rollback.** Every policy enforces by default. Leave `RATE_LIMIT_ENFORCE` and `RATE_LIMIT_BUDGETS` empty to use the defaults. Recovery, administrator account links and the deployment ceiling always enforce, as do distributed notification leases in production. Set `RATE_LIMIT_ENFORCE` to a JSON array of policy IDs to choose enforcement and `RATE_LIMIT_BUDGETS` to policy overrides such as `{"upload":{"rate":90,"window":60,"burst":30}}`. The array replaces the default set, so list every policy that should keep enforcing. A policy left out only logs `would_deny`. Keep policy configuration identical across replicas, including `NOTIFICATION_MAX_STREAMS` and `NOTIFICATION_MAX_STREAMS_PER_USER`.

The provisional values leave space for page-load requests sharing a source, tab refreshes, multipart retries and multiple notification consumers while reserving smaller budgets for hashing, report generation, presigning and message delivery. The signed-in shell resolves identity and notification state and opens a separate notification stream. Multi-tab cold starts can refresh in parallel. A 20 MiB upload at the default 8 MiB part size needs initiation, three part URLs and completion before any retries. The Vimo connection allowance leaves room around the separate 20-request-per-minute chat budget. Exercise representative public and authenticated page-load fan-out, multiple users on one address, cross-tab refresh and retries, real multipart uploads, report export, Vimo requests and polling/reconnecting SSE through the staging ingress. Verify quota denials before protected side effects and test Redis restart, revoked ACL and simulated memory pressure. Compare p95/p99 API and Redis latency, legitimate 429/503 rates, delivery delay and stream reconnect time before tightening individual capacity policies. The web client waits and resends a signed-in request up to three times when `Retry-After` is five seconds or less.

Use `rate_limit_decisions` for counts, total and max operation latency by fixed policy/outcome, including shadow denials and degraded decisions. The production API disables Uvicorn's raw URL access log. Configure ingress logging to omit raw URLs, query strings, client identifiers and credentials. Alert on sustained `rate_limit_redis_unavailable` or closed-policy degradation, login/refresh/report false positives, Redis latency, rejected commands, memory pressure, any evictions, AOF failures, queue lag and stale reconciliation heartbeat. Correlate with ingress and database metrics using synthetic journeys. Set alert thresholds from staging observations. To roll back a capacity policy, set `RATE_LIMIT_ENFORCE` to every policy ID except that one and restart API workers. Leave the PostgreSQL protections and Turnstile active. If rolling back the application image, preserve the additive migration, credentials, namespaces and Redis volume. Avoid flushing DB 0 or switching the shared instance to eviction.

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

For an initial release, leave Vimo disabled in Assistant Settings and leave external tracing off until the organization has approved the provider's data handling, conversation retention and deletion, and trace access. Set a separate `VIMO_CREDENTIAL_ENCRYPTION_KEY` before storing provider credentials. Size the shared Vimo admission budget for combined chat and Y-VIA drafting traffic. Apply migration `20261218_0171` before serving Vimo's confirmed changes. Validate that mix through the staging proxy with synthetic data before enabling the production provider.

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

Add every hostname in `FRONTEND_URL` and `CORS_ORIGINS` to the widget's hostname
list; the API accepts tokens only from those hostnames. To find out why checks
fail, search the API log:

| Log entry | Meaning |
| --- | --- |
| `turnstile_unavailable` | Cloudflare could not be reached or had an internal error, after one retry. |
| `turnstile_misconfigured` | The secret key is missing, wrong or expired, or the request was malformed. |
| `turnstile_rejected` | Cloudflare refused the token. `timeout-or-duplicate` means it expired or was already used. |
| `turnstile_mismatch` | The token came from another hostname or form. Check `FRONTEND_URL` and `CORS_ORIGINS`. |

Visitors see a six-digit code when the widget itself fails repeatedly. `110200`
means the hostname is not on the widget's list. `300xxx` and `600xxx` mean
Cloudflare's own browser check failed.

Self-service password reset requires both Turnstile keys, `EMAIL_ENABLED=true`,
a running email worker, and Redis. The existing email queue sends reset links
that expire after 30 minutes. Configure trusted proxy forwarding so the API
receives the client's IP for request limits.

Production Compose runs separate notification, maintenance, audit, critical-email, regular-email and knowledge workers, plus one Beat scheduler. Apply migration `20261220_0174`, replace the maintenance worker, then start the dedicated audit worker and refresh Beat before deploying the API. Confirm the audit worker is healthy and check the ingestion status after rollout. Keep the audit worker and Beat on during an API rollback until queued evidence drains. See [audit history and retention](AUDIT_LOGGING.md). To let only the audit worker write the audit history, set up the [separate database logins](AUDIT_LOGGING.md#restrict-audit-history-writes). For a supervised deployment without Compose, run these from `server/`:

```sh
uv run python -m app.scripts.notification_worker --queue-group dispatch
uv run python -m app.scripts.notification_worker --queue-group maintenance
uv run python -m app.scripts.notification_worker --queue-group audit
uv run python -m app.scripts.notification_worker --queue-group critical
uv run python -m app.scripts.notification_worker --queue-group regular
uv run python -m app.scripts.notification_worker --queue-group knowledge
uv run python -m app.scripts.notification_worker --beat
```

The compatibility email entry point forwards to the same worker CLI. `--once` submits reconciliation and maintenance tasks asynchronously. Scheduled announcements, event finalization, certificates, and file jobs require the maintenance worker and Beat even when email delivery is paused. See [notifications](../server/docs/notifications.md) and [announcements](../server/docs/announcements.md).

### Email settings and Google Workspace

Deploy migration `20261220_0172` before starting the new workers. Admins receive `email_delivery.manage` and can delegate it through role management. Open **Settings â†’ Email Settings** to configure delivery, the sending address, SMTP, rolling limits and reservations, retry rules, and verification code lifetime. Saved settings take effect on the next dispatch or send attempt. Messages already being sent may finish using the prior configuration. Existing queued jobs keep their scheduled retry times.

Set `EMAIL_SETTINGS_ENCRYPTION_KEYS` to a dedicated Fernet key using the deployment secret manager across API and workers. For key rotation, provide comma-separated keys with the new key first, restart the services, and save a replacement SMTP password before retiring the previous key. Keep the key backed up separately from PostgreSQL. Saved passwords are write-only in the API. Resetting from the page restores the running deployment's environment defaults. Production requires `EMAIL_ENABLED=true` with complete sender settings in the environment and refuses to start without them. Deploy with a working sender first, then change it in **Email Settings** if needed.

Google Workspace supports `smtp.gmail.com` with STARTTLS on port 587 or implicit TLS on port 465. For IP-authenticated Workspace relay, use `smtp-relay.gmail.com`, **Google Workspace IP relay**, and STARTTLS on port 587. Configure the relay in Google Admin to require TLS and restrict it to the server's outbound IP and allowed sender addresses. A deployment-defined SMTP host can also be used with its deployment port and TLS mode. [Google Workspace SMTP configuration](https://knowledge.workspace.google.com/admin/gmail/send-email-from-a-printer-scanner-or-app) Â· [Google Workspace relay settings](https://knowledge.workspace.google.com/admin/gmail/advanced/route-outgoing-smtp-relay-messages-through-google)

Compose starts with 60 send attempts per minute and 1,800 per rolling 24 hours, with 10/minute and 200/24 hours reserved for account messages. This fits a paid Google Workspace account, which allows 2,000 emails per rolling 24 hours through `smtp.gmail.com`. Trial and newly paid accounts can be limited to 500, so set `EMAIL_DAILY_LIMIT=400` and `EMAIL_CRITICAL_DAILY_RESERVE=80` until Google raises the limit. Going over Google's limit can block all email, including verification codes, for up to 24 hours. Keep your VMIS limits under the actual Workspace quota and monitor provider usage separately. `REVIEW_EMAIL_DELAY_SECONDS` (default 600) groups review requests into one email per reviewer; raise it, for example to 3600, for fewer emails. `NOTICE_EMAIL_DELAY_SECONDS` (default 600) does the same for decisions sent to applicants and repeated event edits. The settings page shows VMIS reservations, queue counts, sender pause details, and the oldest ready account message. Alert on `email_delivery_problem`, `email_sender_paused`, `critical_email_backlog`, `maintenance_step_failed` and `workflow_dispatch_failed` in the worker logs. People with `email_delivery.manage` also receive an in-app notification, at most once every six hours per problem, when sending stops, the limit delays messages for hours, emails fail, or workflow notifications are delayed or fail.

While the mail server is unreachable or rejects the sender, jobs wait without using attempts and resume when it recovers. Attempts that never connect also use no quota. Failures of a single message use `EMAIL_MAX_ATTEMPTS` (default 10, about three hours). A value saved in **Email Settings** or set in the deployment overrides that default.

Set `EMAIL_REPLY_TO_ADDRESS` (default `info@bhutanyouth.org`) or change **Reply-to address** in **Email Settings**. After deploying, use **Send test email** there to check the sender; it goes only to your own address. Failed emails are listed on the same page with a Retry button. Before going back to an older release, follow [rolling back the email release](#roll-back-the-email-release).

Apply migrations through `20261230_0177` before starting the new API and workers. Signing in fails if the API starts before `20261230_0177`. The email worker health checks add Redis ACL keys. Deploy Redis, Beat, the API and every worker together when upgrading to this release. Stop the old email workers before starting the new API, because they cancel email types they do not know, such as grouped decisions and event updates.

#### Roll back the email release

To return to the release before migration `20261229_0176`:

1. While the new API is still running, open **Email Settings** and select **Restore environment defaults**. The older release rejects settings saved with a reply address and then sends no email. This also removes a password saved on that page, so the deployment must have working email settings of its own.
2. Stop the API. Leave Beat and all workers running until no emails or workflow events are waiting. The older email workers cancel kinds of email they do not know, such as password change notices. If the daily limit makes this take too long, those emails are lost, but notices already in the app stay.
3. Stop Beat and the workers, then start the older API, Beat and workers together.
4. Leave the database and Redis as they are. The older release works with the added columns and with the extra Redis permissions, so do not undo the migration.
5. Send yourself a password reset and check that it arrives.

To go forward again, stop the older email workers first, then deploy as usual and enter the Email Settings again.

Confirm delivery to a controlled inbox through Google Workspace before release. [Google Workspace sending limits](https://knowledge.workspace.google.com/admin/gmail/gmail-sending-limits-in-google-workspace)

## Release checks to establish, not claimed results

Before a real release, validate the approved environment, schema/grants, auth/cookie/origin paths, private upload/complete/domain-download flows, workers and retry recovery, backup/restore, retention/cleanup and real browser workflows. Existing scripts can mutate data/storage; inspect isolation first. Do not run application DB downgrades or bucket changes merely as documentation checks.

`/health/live` verifies process liveness and `/health/ready` checks the database, enabled private storage and the configured malware scanner. Monitor `/health/worker` separately. It returns 503 when Redis is unavailable, when the dispatcher, the maintenance worker or either email worker has no recent heartbeat or the email delivery state is unknown (`stale`), or when email sending has stopped (`failing`). The maintenance heartbeat is only recorded when every maintenance step succeeds, so a step that keeps failing also shows as `stale`; the log line `maintenance_step_failed` names it. Watch it from an external uptime monitor, because in-app alerts depend on the dispatcher. Use the restricted `/api/v1/admin/emails/stats` endpoint to alert on the oldest pending email and undispatched event. Verify SMTP inbox delivery using a synthetic account.

Open notification streams never finish by themselves, so the API stops waiting for connections 20 seconds after a stop request (`--timeout-graceful-shutdown`) and Compose allows 45 seconds before a forced stop. Keep both limits if you override the start command. Browsers reconnect without help. `NOTIFICATION_MAX_STREAMS` (1,000 by default) limits open tabs with live updates; others check once a minute. In a local test one API process served 1,000 tabs with about 170 MB more memory, and a notice to all of them took about 20 seconds at half of one processor core. Measure this on the real server before relying on it.

Schedule `uv run python -m app.scripts.cleanup_files` from `server/` on one supervised host and enable bucket lifecycle rules for abandoned staging uploads. Existing presigned downloads remain usable until expiry.

## CI state

[Client workflow](../.github/workflows/client-ci.yml) defines frozen pnpm installs, tests, lint, typecheck and build. [Server workflow](../.github/workflows/server-ci.yml) defines unit tests and selected PostgreSQL integration tests. Both include `development`; workflow files do not establish successful hosted runs or deployment. See [testing](TESTING.md) for scope.

## Unknown production facts

Actual infrastructure access, domains/proxy, provider/IAM configuration, backups/recovery tests, production permissions/retention, capacity, monitoring and YDF/GovTech acceptance were not verified. Hosting direction in the proposal is an intention, not a deployed architecture. [Status snapshot](PROJECT_STATUS.md) and [security](SECURITY.md) identify implementation limits requiring release-specific work.

## Event document exports

After `uv sync --locked`, install the matching browser runtime for certificate PDFs with `uv run playwright install chromium`. On Linux deployment images, use `uv run playwright install --with-deps chromium` during image provisioning. The API and notification reconciliation worker both need the rendering runtime. Keep the worker and its scheduler running so approved event requests and badge entitlements are processed. Supply the signing key and passphrase to the worker through the deployment secret manager. The production Compose backend image installs Chromium and the Liberation fonts for both processes.

Event and period reports are exported only as DOCX, filled into the checked-in Y-VIA template; open the file in Word or Google Docs to save a PDF. No office suite is needed on the API host. Certificates issued from the old Word certificate templates are drawn with the Classic design from their signed details.

From `server/`, verify the target, take a restorable backup, and run `uv run alembic upgrade head`. Rehearse the upgrade against a restored copy and compare record counts and existing role grants, especially across the role consolidation and catalog removals. Before revision `20261230_0178`, run the [role report](DATABASE.md#simpler-permissions). Bootstrap an empty installation using the [database seeding instructions](DATABASE.md). Verify event management and certificate-template access for intended roles before enabling issuance.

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

Users enroll under **Account settings â†’ Security** and save the recovery codes
outside VMIS. A recovery code plus the password can restore sign-in or disable
the old factor so a replacement can be enrolled. Support operators must verify
identity using an approved account recovery process when both factors and all
recovery codes are lost. There is no application-level support reset.

## Presentation event seed

For a test deployment, set `VMIS_SEED_PRESENTATION_EVENTS=true` in Coolify and deploy. The database release creates the remaining same-day [Demo] events using Asia/Thimphu time. An existing active administrator, an active event type, and SDGs 3, 4, 11, and 13 are required. Set `VMIS_SEED_REFERENCE_DATA=true` for the same release if the reference catalogs are missing. Set the presentation flag back to false after the release succeeds. Repeating the seed on the same day leaves existing demo events and registrations intact.

To test attendance, completion and finalizing without waiting for events to run, run `uv run python -m app.scripts.seed_test_events --apply` from `server/` against a development or UAT database. It creates published "[Test]" events that start in one hour, are in progress, have ended with attendance to mark, and have ended with attendance to review. It registers up to five enrolled volunteers (`--volunteers` sets the number, 0â€“50). `--owner-email` picks the owning account; the default is an administrator. Each run adds a new set. It refuses to run when `APP_ENV=production`.

The seed creates genuine published events and does not create volunteer registrations or attendance. Volunteers must satisfy the configured participation requirements, register, and have their attendance recorded or reviewed before submitting feedback. The regular notification worker and scheduler finalize attendance after an event ends.
