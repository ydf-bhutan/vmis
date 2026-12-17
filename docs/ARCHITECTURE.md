# Architecture

## System and verified stack

The current application is a Next.js client and modular FastAPI server with PostgreSQL as the source of truth. Vimo supports model chat and permission-scoped user search and name-change proposals, with explicit confirmation and server-side reauthorization for updates.

| Layer                  | Committed configuration / resolved version                                                                 |
| ---------------------- | ---------------------------------------------------------------------------------------------------------- |
| Frontend runtime       | Next.js 16.2.6, React/React DOM 19.2.4, TypeScript 5.9.3                                                   |
| UI and server state    | Tailwind 4.3.3, shadcn base-nova/Base UI 1.8.0, TanStack Query 5.104.0, Zod 4.6.5                          |
| Client tooling         | pnpm 12.6.0; ESLint/Prettier; Lucide, Sonner, next-themes, Framer Motion, Lenis, d3-geo, libphonenumber-js |
| Backend runtime        | Python 3.12 target (`.python-version`); manifest permits >=3.12; FastAPI 0.141.1, Uvicorn 0.53.0           |
| Validation/persistence | Pydantic 2.13.5, settings 2.15.0, SQLAlchemy 2.0.54, asyncpg 0.31.0, Alembic 1.20.0                        |
| Integrations           | boto3 1.43.99; aiosmtplib 5.1.3; Celery 5.6.3; Redis Python 6.4.0; local compose Redis 8-alpine            |

Versions are from [client manifest](../client/package.json), [pnpm lock](../client/pnpm-lock.yaml), [server manifest](../server/pyproject.toml) and [uv lock](../server/uv.lock), not an assertion about installed/deployed services.

```mermaid
flowchart LR
    Browser[Next.js / shadcn feature UI] --> HTTP[Shared JSON API client]
    HTTP --> API[FastAPI routers and actor dependencies]
    API --> Domain[Domain rules / transactions / repositories]
    Domain --> PG[(PostgreSQL)]
    Domain --> Files[FileService]
    Files --> S3[Private S3-compatible storage]
    Browser -->|presigned staging PUT; no API credentials| S3
    PG --> Jobs[Outbox / messages / email jobs]
    Jobs --> Workers[Celery dispatcher / email worker]
    Workers --> Redis[(Redis broker and hints)]
    Workers --> SMTP[Configured SMTP]
    API -->|bearer SSE changed hints| Browser
    Browser -->|authenticated chat SSE| API
    API --> Model[Configured model provider]
```

Redis/SMTP/storage availability is not established by this diagram. It depicts implemented integration boundaries; deployment topology is separate.

## Frontend composition

[Root layout](../client/app/layout.tsx) supplies fonts, global CSS, providers and public header composition. [Providers](../client/app/providers.tsx) create a new server QueryClient and a stable browser instance. Dashboard layout composes [AuthGate](../client/features/auth/components/auth-gate.tsx), [DashboardShell](../client/features/dashboard/components/dashboard-shell.tsx) and feature pages. [Appearance](../client/features/appearance/lib/appearance.ts) applies each account's theme, text size and motion choice to dashboard pages only; public and sign-in pages stay light. `GET /auth/me` returns the saved choice, and a browser copy lets an inline head script apply it before first paint.

Routes are thin wrappers over `features/`; installed primitives are in `components/ui/`. Forms use controlled state/native FormData with Zod or domain validation. SWR is a dependency without source consumers in the review; TanStack Query is the active server-state pattern.

[Authenticated transport](../client/lib/api/authenticated-request.ts) obtains a memory bearer token, deduplicates refresh, and retries once on 401. [HTTP transport](../client/lib/api/http.ts) applies credentialed JSON/no-store requests, abort propagation and `ApiError`. Guest onboarding has a specialized owner-aware wrapper for recovery after uncertain submissions. Direct presigned PUT and streaming SSE are intentional exceptions, not invitations to create more ad hoc API clients.

Newer private queries include account IDs and invalidate affected families. Older users/RBAC/audit/location queries are not uniformly account-keyed. Login/logout cancel and clear all query families, and session revision checks reject stale refresh responses after account changes. Continue including identity in new private keys. See the [permission model](PERMISSIONS.md) for the route and component policy.

## Backend composition and transactions

[main.py](../server/app/main.py) mounts routers, configures CORS/error/cache handling, checks DB readiness outside test mode, optionally initializes development storage, and supervises configured development workers. [Settings](../server/app/core/config.py) is cached and working-directory dependent. [Session lifecycle](../server/app/db/session.py) provides bounded asynchronous engine pools and request sessions without auto-commit.

Domain routers inject actors and schemas; services own policy and atomic writes; repositories own queries; models constrain persistence. Some smaller packages aggregate implementation in `__init__.py`. Catalog factories coexist with domain-owned named-catalog helpers. Storage and SMTP adapters live under `integrations/`; business code should not bypass their existing services.

`onboarding/services/common.py` provides transaction/audit/outbox helpers. Locking and unique constraints protect duplicate/concurrent review decisions. Service reuse alone is not proof of authorization: some checks are composed in routers and scope helpers, so new consumers must preserve current actor and object scope.

## Representative request traces

| Request               | Verified flow                                                                                                                                                                                              |
| --------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Login                 | Zod UI → auth API → origin/schema checks → locked user/password/lockout checks → hashed refresh session commit → JWT JSON + HttpOnly cookie → current-user query                                           |
| Volunteer onboarding  | Frontend stages → public account creation/login → authenticated profile/affiliation/consent APIs and file sessions → current onboarding/eligibility response; not a single multipart registration endpoint |
| Organization approval | Actor + review permission/scope → locked pending proposal → active catalogs and duplicate resolution → canonical organization + action/audit/outbox in one commit                                          |
| Coordinator approval  | Locked applicant/application/target → current account/email/policy checks → assignment + role + action/audit/outbox commit                                                                                 |
| Catalog change        | Domain permission → typed schema → shared/domain duplicate and FK checks → commit/refresh → response envelope → family invalidation                                                                        |
| Account deletion      | Fresh actor/scope + confirmation/reason → self/ADMIN/assignment restrictions → retained DEACTIVATED/deleted state + credential/job invalidation + audit → 204                                              |

Detailed actors, states and edge cases: [business rules](BUSINESS_RULES.md). Contracts: [API](API.md).

## Private file data flow

```mermaid
sequenceDiagram
    participant UI
    participant API as FileService / owning domain
    participant DB as PostgreSQL
    participant Store as S3-compatible storage
    UI->>API: Create typed upload session
    API->>DB: Persist file/session and generated keys
    API-->>UI: Signed staging upload instructions
    UI->>Store: PUT bytes without API token/cookies
    UI->>API: Complete session
    API->>Store: Verify metadata/bytes and conditional final copy
    API->>DB: READY file + completed session
    UI->>API: Submit file ID to domain
    API->>DB: Validate/promote file with domain transaction
    UI->>API: Request domain-authorized download
    API-->>UI: Short-lived signed URL
```

READY is policy validation, not malware-free/authentic evidence. Existing signatures remain usable until expiry even after access revocation. [Storage guide](../server/docs/storage.md), [security](SECURITY.md).

## Notification reliability and runtime

Business writes commit PostgreSQL workflow/message/job state. A dispatcher and bounded publisher lease jobs and send only identifiers/reservation tokens through Redis. Email transport revalidates recipient/challenge/scope, reserves SQL quotas and sends outside DB locks. Retries can duplicate delivery after SMTP acceptance and a failed DB commit; do not claim exactly-once network mail.

SSE delivers bounded `changed` hints, with current authentication checks and REST inbox reconciliation. PostgreSQL is authoritative; Redis is not a programme-record store. The development supervisor starts hidden child workers; production uses separate worker supervision and Beat. See [notifications](../server/docs/notifications.md), [deployment](DEPLOYMENT.md).

## Limits of the architecture assessment

No running database, provider, broker, delivery, production topology or current test result was verified for this documentation task. No operational events, attendance, ledgers, portfolios, issued recognition or GYA domain was found. Proposed AI architecture in the research document is not part of this runtime.
