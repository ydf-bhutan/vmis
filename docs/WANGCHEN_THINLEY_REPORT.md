# Wangchen Thinley — System integration testing, deployment and conclusion

Assessment date: **29 November 2026 (Asia/Thimphu)**. Source baseline:
`165c9e38463c3c909f8204335ecb2d54df69b5fb` on `development`, plus the
verification scripts delivered with this report.

VMIS supports YDF / Young Volunteers in Action through account management,
volunteer onboarding, Organization / Institution affiliations, coordinator
appointments, events, attendance, recognition, reporting and communication.
Local verification demonstrates substantial implemented functionality. Production
acceptance remains pending the failed-check review and deployment verification
described below.

## 1. System integration testing

### 1.1 Frontend and backend integration

The frontend uses Next.js, React, shadcn/Base UI and TanStack Query. Shared HTTP
transport sends requests to FastAPI; backend services enforce permissions,
ownership, workflow state and transactions before PostgreSQL changes are committed.

Frontend Vitest integration tests execute actual feature consumers, query hooks
and transport against MSW responses. These establish frontend contract behavior;
they do not establish communication with a running backend. PostgreSQL integration
tests exercise HTTP handlers and database persistence. File workflows inject a
storage fake, and external mail/model delivery is outside their evidence.

The test database runs from [compose.test.yml](../compose.test.yml) on loopback
port 55432 with temporary storage. The guarded test bootstrap disables application
dotenv loading and substitutes synthetic settings. Migrations reached
`20261125_0122`; reference geography was loaded before workflow verification.
No application database migrations, production seeds or real provider calls were
performed.

### 1.2 End-to-end testing

The existing [Playwright suite](../client/tests/e2e/auth.spec.ts) exercises:

1. Login → password recovery → login navigation.
2. Guest access to `/dashboard` → login redirect.
3. Synthetic account login → dashboard → page reload → successful refresh request.

For local reproduction, the isolated API binds to `127.0.0.1:58000` and the
development frontend to `127.0.0.1:53000`. The test server creates only a synthetic
basic account in the guarded test database. Local HTTP with test-only insecure
cookies verifies the functional journey; production requires a separate HTTPS,
same-site, secure-cookie verification. Other browser engines and complete
multi-role browser journeys remain outside this run.

### 1.3 Cross-module workflow testing

The selected backend suites cover authentication, events, files and onboarding.
Relevant scenarios include:

| Workflow | Modules and assertions |
| --- | --- |
| Account lifecycle | Login, identity, session refresh/replay, logout, recovery and password changes |
| Registration and affiliation | Account, profile, Organization / Institution membership, guardian evidence and reviewer routing |
| Event participation | Audience/onboarding eligibility, registration, attendance, service-hour contributions and review |
| Coordinator access | Live appointment scope, explicit event management grants and publication eligibility |
| Reports and feedback | Scoped handoff, feedback analytics and export paths |
| Private attachments | Upload/complete/domain authorization with injected storage |

See [event workflows](../server/tests/integration/events/test_event_workflows.py)
and [testing instructions](TESTING.md). API/database workflows establish a different
boundary from a human completing the same journey in a deployed browser.

### 1.4 Performance and load testing

[load_verification.py](../server/scripts/load_verification.py) makes bounded,
read-only HTTP requests to the isolated API's readiness and public-event listing
endpoints. It reports request counts, status counts, errors, throughput and
nearest-rank p50/p95/p99 latency. Five warm-up requests per endpoint are excluded.
Run serially at concurrency 1, 10 and 25 with 200 measured requests per endpoint.

This is a closed-loop local baseline with one API process and a small disposable
dataset. It does not establish production capacity, large-population query
performance, authenticated write throughput, SMTP/storage throughput, SSE capacity
or sustained soak behavior. Production acceptance targets need agreement with
YDF; no performance service-level target is assumed.

### 1.5 Consolidated testing results

Detailed evidence and the reproducible commands are in
[the verification record](verification/README.md). Results include skips and
failed checks; a successful suite is not a whole-system coverage percentage.

| Layer | Observed outcome |
| --- | --- |
| Frontend unit / integration | 269 / 261 passed |
| Backend unit | 1,122 passed |
| Contract / migration assertions | 833 passed, 6 failed, 1 skipped |
| Selected API/database workflows | 283 passed, 3 failed, 2 skipped initially; all 6 affected-file cases pass after assertion correction |
| Browser E2E | 3 passed in installed Chrome |
| Build / typecheck / Compose validation | Passed locally |
| Local load baseline | 1,200 measured requests across three concurrency profiles; no errors |

The local load results below include HTTP connection setup. Each row represents
200 requests; latency is in milliseconds. Five warm-ups per row are excluded.

| Endpoint | Concurrency | Requests/s | p50 | p95 | p99 | Errors |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Readiness | 1 | 39.58 | 27.09 | 38.09 | 41.66 | 0 |
| Public events | 1 | 35.32 | 29.96 | 42.46 | 47.56 | 0 |
| Readiness | 10 | 189.48 | 40.92 | 127.21 | 168.72 | 0 |
| Public events | 10 | 173.60 | 35.17 | 170.66 | 254.41 | 0 |
| Readiness | 25 | 278.60 | 72.85 | 217.04 | 248.58 | 0 |
| Public events | 25 | 243.98 | 89.42 | 198.44 | 257.38 | 0 |

These short local profiles measure the observed configuration, not the maximum
supported user population or a production performance commitment.

Known findings:

- Frontend integration tests pass with unhandled MSW requests in several
  registration, profile, feedback and event fixtures. Add the missing handlers
  and assertions so background requests are verified explicitly.
- The first typecheck referenced deleted routes through stale `.next/types`.
  A successful production build regenerated those files; typecheck then passed.
- An initial broad backend run was interrupted after setup errors. A diagnostic
  rerun identified missing Thimphu reference geography. The documented reference
  seed was applied to the disposable target before the selected workflow run.
- Six contract/migration assertions fail: onboarding request documentation
  inventory, catalog deletion default grants, Organization / Institution deletion
  default grants, a pinned historical migration head, testimonial owner deletion
  grants and testimonial withdrawal grants. Several reference historical roles or
  permission identifiers. Reconcile them with approved current authorization and
  source contracts; do not restore obsolete permissions merely to satisfy tests.
- Native Bruno converter verification is skipped without its opt-in packages.
- The selected API/database run completed with 283 passes, three failures and
  two skips. All three failures assumed an empty users table after rejecting
  invalid registration input. The assertions now verify unchanged before/after
  counts, and all six affected-file cases pass on rerun. The full selection was
  not repeated after that test correction.
- All three Chrome E2E cases pass against the loopback API and PostgreSQL,
  including login and refresh after reload.

## 2. System deployment

### 2.1 Deployment architecture

The repository already targets Vercel for the frontend and a Coolify-managed
Docker Compose stack for backend services. [Deployment instructions](DEPLOYMENT.md)
are the operational source; this section explains the architecture and evidence.

```mermaid
flowchart LR
    Browser[Browser] -->|HTTPS| Frontend[Next.js on Vercel]
    Browser -->|HTTPS JSON and SSE| Proxy[Coolify HTTPS proxy]
    Proxy --> API[FastAPI container]
    API --> Database[(Private PostgreSQL)]
    API --> Storage[Private S3 compatible storage]
    API --> Scanner[ClamAV]
    API --> Redis[(Private Redis)]
    Worker[Celery worker and one Beat scheduler] --> Database
    Worker --> Redis
    Worker --> SMTP[SMTP provider]
    API --> Guidance[Private Qdrant and Ollama]
```

Use frontend/API HTTPS subdomains under one registrable domain, such as
`volunteer.example.org` and `api.example.org`. These are examples, not live links.
The application's Lax refresh cookie requires compatible same-site origins.
Private database, Redis, scanner and guidance services have no public domains.

### 2.2 Hosting platforms and justification

| Platform/service | Fit for this repository | Operational consequence |
| --- | --- | --- |
| Vercel frontend | Native Next.js deployment integration and existing `client/vercel.json` | Select `client` as project root; build with the correct public API origin |
| Coolify Compose backend | Existing multi-service Compose file, private networks and persistent volumes | Provision and maintain the host, capacity, updates, monitoring and recovery |
| PostgreSQL in the backend stack | Existing SQLAlchemy models, relational constraints and Alembic migrations | Keep private; protect persistent storage and rehearse restores |
| Private S3-compatible storage | Existing presigned-upload and authorized-download integration | Provision scoped credentials, CORS, encryption and lifecycle rules |

Vercel documents its [Next.js integration](https://vercel.com/docs/frameworks/full-stack/nextjs).
Coolify supports [Compose applications sourced from Git](https://coolify.io/docs/applications/builds/docker-compose).
These choices follow the checked-in architecture; no paid hosting resources were
created by this assessment.

### 2.3 Frontend deployment

Import the repository into Vercel using root `client`, Next.js and Node.js 22.x.
Use the pinned pnpm setup in [vercel.json](../client/vercel.json). Set
`ENABLE_EXPERIMENTAL_COREPACK=1` and `NEXT_PUBLIC_API_BASE_URL` to the API HTTPS
origin without `/api/v1`. Set the public Turnstile site key only when its backend
counterpart is configured. Assign the same-site custom domain and rebuild after
public configuration changes. Keep production credentials and data out of previews.

### 2.4 Backend deployment

Create a Coolify Docker Compose from Git application using repository base `/`
and `/compose.production.yml`. Configure the API domain to internal port 8000.
The checked-in Dockerfile includes the document conversion runtimes. The
`database-release` job must succeed before API/workers start. Supervise the
notification worker and exactly one Beat scheduler. Validate scanner readiness,
storage connectivity and optional guidance indexing after startup.

### 2.5 Database deployment

The production Compose stack provisions PostgreSQL with a persistent volume and
a dedicated VMIS database owner. The release container applies Alembic upgrades
under an advisory lock and reconciles built-in permissions. For an empty
installation, enable the documented one-time administrator/reference bootstrap;
clear bootstrap credentials and disable the flags after first successful access.

Before upgrading populated data, verify the target, back it up and rehearse the
upgrade on a restored copy. Confirm revision, record preservation and role grants.
Define backup frequency, retention, recovery point and recovery time with the
operator, then test restoration. PostgreSQL describes [SQL dumps, filesystem backups
and continuous archiving](https://www.postgresql.org/docs/17/backup.html).

### 2.6 Production environment configuration

Use [coolify.env.example](../deploy/coolify.env.example) as the variable inventory;
store actual values in the hosting environment. Do not copy `server/.env` into
the frontend, report or Git repository.

| Configuration group | Required release condition |
| --- | --- |
| Origins and cookies | `APP_ENV=production`, exact HTTPS frontend/CORS origins and secure refresh cookies |
| Authentication/encryption | Independent strong JWT and stable Vimo encryption secrets; restrict access and retain recovery copies |
| PostgreSQL/Redis | Independent credentials, private networking, persistent volumes and adequate resource limits |
| Email | Approved SMTP host/security/sender and synthetic inbox-delivery verification |
| Files | Private bucket, bucket-scoped credentials, reachable HTTPS storage origin, CORS/ETag and healthy ClamAV |
| Workers | `NOTIFICATIONS_WORKER_IN_APP=false`, supervised worker and one Beat |
| Certificates | Stable signing key and trusted verification keys when issuance is enabled |
| Vimo | Approved model/provider and retention policy before enabling; tracing remains off initially |

### 2.7 Post-deployment verification

Record deployment identifiers, commit, domain and verification date. Complete
these checks on the approved environment with synthetic accounts:

1. Confirm DNS/TLS, frontend rendering and expected security headers.
2. Confirm `/health/live`, `/health/ready` and `/health/worker`; readiness alone
   does not establish working notifications or end-to-end delivery.
3. Verify login, refresh after reload, logout and guest/private-page behavior
   through the deployed frontend/API domains.
4. Verify registration, affiliation/consent review, coordinator scope, event
   publication, registration, attendance, recognition and report handoff.
5. Verify private upload, scan, completion, authorized download and outsider denial.
6. Verify inbox and real synthetic SMTP delivery, retries and worker restart recovery.
7. Verify certificate/report exports and certificate verification/revocation.
8. Confirm backup restoration and alerts; run an approved staging load test using
   realistic synthetic volume and agreed acceptance limits.

### 2.8 Git repository README documentation

The [repository README](../README.md) links setup, test commands, deployment
instructions, this report and evidence. Dependency manifests remain authoritative
for exact versions. Release status must be updated only after verification.

### 2.9 Live website link

**Pending deployment verification.** No live URL is established by the current
evidence. Completion requires an approved Vercel project, Coolify host/application,
same-site domains/DNS and configured SMTP/private storage. Add the actual frontend
URL, deployed commit and verification date here and in the root README after the
post-deployment checks pass.

The connected Vercel project lookup returned HTTP 403 because its team access
grant is missing. Team authorization is required before existing deployment
records can be inspected through that connection. No deployment was published.

## 3. Conclusion and future enhancements

### 3.1 Overall project achievements

VMIS implements a shared system for volunteer programme administration with
server-enforced access control, onboarding and affiliation review, coordinator
scope, events, attendance, private evidence, notifications, feedback and reporting.
Event-work source includes attendance-backed service-hour credits, automatic
hour-threshold recognition and signed certificate verification/revocation. These
capabilities still require deployment-specific keys, configuration and acceptance.

### 3.2 Testing and deployment outcomes

Frontend unit/integration checks, backend unit tests, a production frontend build
and production Compose validation pass locally. Contract/migration failures and
the limits of the workflow/browser/load evidence are retained in the verification
record. The deployment configuration is present, while production provisioning,
HTTPS journeys, provider delivery and operational acceptance remain release work.

### 3.3 Current limitations

Local synthetic tests do not prove live SMTP/storage behavior, production load,
backup recovery or stakeholder acceptance. The known failed contract assertions
need reconciliation. Broader programme analytics, a GYA application/evaluation
workflow and public CV publication are not established by the reviewed domains.
Vimo has scoped record capabilities rather than general authority to edit records.

### 3.4 Future enhancements

Prioritize current release quality before adding new scope:

1. Reconcile failed contracts, remove stale test assumptions and complete missing
   frontend HTTP fixtures.
2. Extend browser journeys across volunteer, coordinator and administrator actors,
   including consent, file authorization and report handoff on isolated HTTPS staging.
3. Establish realistic data-volume load/soak tests, capacity budgets and agreed
   latency/error limits; measure database, worker and SSE behavior separately.
4. Automate staging deployment evidence, provider smoke checks, monitoring and
   scheduled backup/restore exercises.
5. With approved requirements, expand programme analytics, GYA evaluation and
   consent-aware portfolio publication, and broaden recognition beyond the
   implemented hour-threshold rules.
