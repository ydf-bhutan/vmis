# Codebase map

The [private portfolio feature](PORTFOLIOS.md) adds `client/features/portfolios`, `/dashboard/profile` routes (legacy portfolio routes redirect) and `server/app/modules/portfolios`. Account administration contains identity/access fields; shared programme information is accessed through portfolio APIs.

Use this map to find authoritative code; avoid reading generated output, dependency trees, large asset lists or temporary validation profiles indiscriminately.

## Entry points and configuration

| Path                                                          | Responsibility                                                                           |
| ------------------------------------------------------------- | ---------------------------------------------------------------------------------------- |
| [client/app](../client/app)                                   | App Router pages, layouts, metadata and route composition                                |
| [client/app/providers.tsx](../client/app/providers.tsx)       | QueryClient/provider configuration                                                       |
| [client/app/globals.css](../client/app/globals.css)           | Tokens, Tailwind sources and animations                                                  |
| [client/components/ui](../client/components/ui)               | Installed shadcn/Base UI primitives                                                      |
| [client/components.json](../client/components.json)           | shadcn registry/style/aliases                                                            |
| [client/lib/api](../client/lib/api)                           | HTTP errors, envelopes and authenticated transport                                       |
| [client/hooks](../client/hooks)                               | Shared media/reduced-motion utilities                                                    |
| [client/public](../client/public) | Directly served images, map and resource files                          |
| [server/app/main.py](../server/app/main.py)                   | Router registry, middleware and application lifespan                                     |
| [server/app/core](../server/app/core)                         | Settings and health routes                                                               |
| [server/app/db](../server/app/db)                             | Base, model registration, async engine/session and historical migration compatibility    |
| [server/app/shared](../server/app/shared)                     | Envelopes, pagination, date/workflow models and catalog helpers                          |
| [server/app/integrations](../server/app/integrations)         | Object storage, email transport and Celery configuration                                 |
| [server/alembic](../server/alembic)                           | Versioned schema changes and metadata registration                                       |
| [server/app/seeders](../server/app/seeders)                   | Bootstrap roles/permissions and reference data; commands mutate configured data          |
| [server/app/scripts](../server/app/scripts)                   | Worker, notification/email compatibility and file-cleanup entry points                   |
| [server/scripts](../server/scripts)                           | Validation harnesses, local DB preparation, collection exports and configuration helpers |

## Frontend feature families

Each name below is a real directory under [client/features](../client/features). Thin route wrappers normally import its page/component.

| Features                                                                       | Main responsibility / relevant backend                                                                                |
| ------------------------------------------------------------------------------ | --------------------------------------------------------------------------------------------------------------------- |
| `auth`, `permissions`, `dashboard`                                             | Session/guest gates, permission presentation, shell/navigation; auth/users/RBAC                                       |
| `users`, `account`, `audit-logs`                                               | Account administration, own profile/security/avatar and audit access                                                  |
| `registration`                                                                 | Multi-step volunteer/coordinator flows, catalogs, owner-aware recovery and private upload                             |
| `management`                                                                   | Shared list/detail/editor/workflow presentation, query/mutation helpers and file actions                              |
| `organizations`, `organization-types`, `organization-requests`                 | Canonical organizations, type management and review proposals                                                         |
| `coordinators`, `organization-memberships`, `volunteer-consents`, `volunteers` | Appointments, scoped review and directory                                                                             |
| `locations`                                                                    | Generic geography administration, lazy tree and reusable selectors                                                    |
| `catalog-management`                                                           | Configurable event-type/skill/occupation pages                                                                        |
| `opportunity-catalogs`, `gnh-pillars`, `sdgs`, `focus-areas`                   | Shared API adapter plus framework catalog pages                                                                       |
| `qualifications`, `resource-categories`                     | Other reference catalogs with existing distinct contracts                                                             |
| `badges`                                                                       | Recognition rule configuration and private artwork; no awarding engine                                                |
| `portfolios`, `portfolio-records`                                              | Private programme profiles and evidence-backed skills/achievements                                                    |
| `notifications`                                                                | Own inbox/preferences, mutations and SSE reconciliation                                                               |
| `assistant`                                                                    | Vimo chat UI, streamed transport, model settings and companion animation                                             |
| `knowledge` | Knowledge Base: documents, articles, platform guides and trying a question |
| `landing`, `about`, `gallery`, `resources`, `dzongkhags`                       | Public content plus authenticated resource management, local downloads, district map and aggregate network statistics |
| `coordinators` public data/components                                          | Static supplied public profiles, separate from its administrative API consumers                                       |
| `not-found`                                                                    | Shared global 404 presentation                                                                                        |

Existing READMEs in account, management, locations, badges, notifications, catalog-management and assistant should be read for changes to those families. Public map provenance is in [dzongkhags/data](../client/features/dzongkhags/data/README.md).

## Backend domains

All names refer to directories under [server/app/modules](../server/app/modules). Catalogs intentionally remain split domains; `resources` is the managed Resource Library rather than a consolidated catalog module. Each module separates its layers into `models/`, `repositories/`, `routers/`, `schemas/` and `services/` subfolders; see [server conventions](../server/AGENTS.md#architecture).

| Domains                                                    | Main responsibility                                                                                     |
| ---------------------------------------------------------- | ------------------------------------------------------------------------------------------------------- |
| `users`, `auth`, `roles`, `permissions`                    | Identity/profile management, tokens/passwords, configurable roles and effective permission dependencies |
| `organizations`                                            | Organization types, canonical organization lifecycle, proposals and affiliations                        |
| `coordinators`                                             | Applications, assignments and scope predicates                                                          |
| `volunteers`                                               | Volunteer profile, consent and computed eligibility/directory                                           |
| `onboarding`                                               | Shared actor/transaction/audit/workflow infrastructure and verification/options/status APIs             |
| `locations`                                                | Countries, types, allowed parent rules, hierarchy, ancestry and deletion guards                         |
| `files`                                                    | Private upload/session validation, policies, signing, promotion, cleanup and scanning extension         |
| `emails`, `notifications`                                  | Durable delivery/quotas/leases, messages/receipts/preferences, SSE and workers                          |
| `catalogs`                                                 | Public catalog routing/aggregation; not a second full catalog persistence system                        |
| `event_types`, `skills`, `occupations`                     | Domain-owned named reference catalogs using shared helpers                                              |
| `qualifications`, `resource_categories` | Existing reference catalog contracts and persistence                                                    |
| `gnh_pillars`, `sdgs`, `focus_areas`                       | Framework reference catalogs linked to events through event-owned association tables                    |
| `events`                                                   | Event lifecycle, registration, attendance/review, feedback, certificates and report exports             |
| `portfolios`, `portfolio_records`                          | Private programme profiles, evidence submissions and review policies                                    |
| `badge_rules`                                              | Recognition levels/rules and artwork                                                                    |
| `assistant`                                                | Authenticated streamed model chat and provider settings                                                 |
| `knowledge` | Documents and guides Vimo answers from: upload, background reading, search and index |

`app/db/models.py` and `alembic/env.py` register the mapped schema. New tables need both registrations where applicable, migration evidence and appropriate domain permissions.

## Tests, documentation and infrastructure

- [Backend tests](../server/tests): authentication/schema, database/API integration, concurrency, object-adapter and opt-in live-storage suites.
- [Client scripts](../client/scripts): Node contract checks and fixture/live browser scenarios; inspect their environment/path dependencies.
- [Existing backend docs](../server/docs): focused domain contracts, setup and operating guides.
- [API collection](../server/vmis-api-docs): runnable Bruno requests. Older guides mention Postman exports, but no `server/postman/` directory is present in this checkout.
- [Local Redis compose](../server/compose.notifications.yml): notification support only, not a full app deployment.
- [.github/workflows](../.github/workflows): client pnpm checks/build and backend unit/selected database integration jobs; execution status requires separate verification.

## Where to extend

| Change                         | Start here                                                                                                                |
| ------------------------------ | ------------------------------------------------------------------------------------------------------------------------- |
| New protected frontend feature | `app/dashboard/<route>/page.tsx` + matching `features/<feature>/` API/query/schema/page; existing AuthGate/PermissionGate |
| New backend endpoint           | Matching domain router/schema/service/repository and `main.py` registration                                               |
| New persisted entity           | Domain model file, `db/models.py`, Alembic metadata/revision, constraints/tests                                           |
| Approval/scope rule            | Domain service + current actor/scope helpers + policy/integration/concurrency tests                                       |
| New attachment                 | Register Files purpose/policy and validate/promote through owning domain transaction                                      |
| New workflow notification      | Domain outbox/message insertion and dispatcher/template routing, not direct request-thread SMTP                           |
| New reference catalog          | Nearest appropriate catalog family, permissions/migration, API consumer and CRUD tests                                    |
| AI integration                 | Inspect `server/app/modules/assistant` and `client/features/assistant`; define authorized domain-tool contracts before accessing VMIS records |

Generated `.next`, virtual environments, caches, node_modules and ignored `server/tmp` artifacts are not source-of-truth implementation. The installed Next documentation is the explicit scoped-instruction exception.
