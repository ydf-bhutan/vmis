# VMIS coding-agent instructions

VMIS is the Volunteer Management Information System for YDF / Young Volunteers in Action (Y-VIA). It manages accounts, affiliations, consent, coordinator appointments, geography, reference catalogs, private files, notifications and audit records. Operational events, attendance, service-hour ledgers, portfolios and issued awards/certificates are planned. Vimo is a scripted frontend preview, not an implemented AI backend. No Golden Youth Award (GYA) application module was found.

## Start with the relevant context

- New to the repository: [project context](docs/PROJECT_CONTEXT.md), [codebase map](docs/CODEBASE_MAP.md).
- Frontend changes: read [client/AGENTS.md](client/AGENTS.md), then the relevant feature README and API consumer.
- Backend changes: read [server/AGENTS.md](server/AGENTS.md), then the domain's router, schema, service, repository and model.
- Permissions, approvals or deletion: [business rules](docs/BUSINESS_RULES.md), [security](docs/SECURITY.md).
- Schema changes: [database](docs/DATABASE.md), current migration graph and model registration.
- API contracts: [API guide](docs/API.md); mounted routers and generated `/openapi.json` are authoritative.
- Verification/deployment: [testing](docs/TESTING.md), [deployment](docs/DEPLOYMENT.md).
- Feature availability: [status snapshot](docs/PROJECT_STATUS.md), [feature inventory](docs/FEATURES.md).
- Do not preload the whole knowledge base. Follow [docs/README.md](docs/README.md) for task-specific reading.

## Repository and tools

`client/`: Next.js 16.2.6 / React 19.2.4 / strict TypeScript / Tailwind 4 / shadcn Base UI / TanStack Query / Zod. Use **pnpm**, respecting `pnpm-lock.yaml`.

`server/`: Python 3.12+, FastAPI, Pydantic, async SQLAlchemy/asyncpg, PostgreSQL, Alembic, private S3-compatible storage, Celery/Redis and SMTP. Use **uv**, respecting `uv.lock`. Catalogs remain separate domain packages; `app/modules/resources` is the managed Resource Library domain, not a catalog aggregation package.

`server/tests/` contains backend tests; `client/scripts/` contains contract/browser verification scripts. `server/vmis-api-docs/` contains runnable API requests. Existing dated implementation reports are historical evidence, not fresh validation.

## Working procedure

1. Check `git status`, branch and the relevant diff. Preserve user changes and unrelated files.
2. Inspect executable code before relying on old documentation. Separate implemented, demo and planned behaviour.
3. Use the applicable scoped instructions, reading them if not already loaded, even when the agent starts at repository root.
4. Trace the feature end to end and reuse the nearest established pattern. Plan proportionately.
5. Make focused changes; keep client types, API schemas, authorization and persistence rules aligned.
6. Run relevant checks in a safe environment. Report exactly what ran, what failed and what was not verified.
7. Review the final diff. Commit or push only when authorized by the task.

## Essential commands

Run client commands from `client/`:

```sh
pnpm install --frozen-lockfile
pnpm dev
pnpm typecheck
pnpm exec eslint <changed-files>
pnpm exec prettier --check <changed-files>
pnpm build
```

Run server commands from `server/`:

```sh
uv sync --locked
uv run uvicorn app.main:app --host 127.0.0.1 --port 8000
uv run ruff check app alembic tests
uv run ruff format --check app alembic tests
uv run mypy app
```

Tests and migrations require the target/configuration precautions in [TESTING.md](docs/TESTING.md) and [DATABASE.md](docs/DATABASE.md). `uv run alembic heads` inspects revision files; `upgrade head`, seeding, migration harnesses, storage cleanup and bucket configuration can mutate data. Never run them merely to analyze documentation. Do not use `Base.metadata.create_all()` for application setup.

## Rules that matter

- Frontend UI **must use standard shadcn components whenever available**, including accordions, dialogs, tabs, tables and form controls. Reuse the shared components in `client/components/ui/`; if a component is missing, install it from `client/` with `pnpm exec shadcn add <component>` and use it instead of building a custom equivalent. Preserve Base UI conventions; do not substitute Radix `asChild` APIs.
- In user-facing frontend copy, always use **Organization / Institution** (singular) and **Organizations / Institutions** (plural) whenever referring to this concept. Apply it consistently in headings, labels, buttons, descriptions, errors, empty states, filters, navigation and public copy, even when the task uses only “organization.” Keep normal sentence capitalization, and preserve the pair in compound phrases such as “organization / institution request.” Do not rename API paths, permissions, database fields, models, or internal identifiers.
- Use **Categories & Frameworks** pages as the default design reference for frontend tables/lists and add/edit/detail pages, including their shared table controls and narrow, flat editor layouts. Follow the widths and composition in [client/AGENTS.md](client/AGENTS.md).
- Avoid nested card/container designs in frontend pages. Use one section surface and group its content with spacing, headings or separators instead of additional bordered containers.
- Keep routes thin and code in existing feature/domain layers. Do not introduce a second API transport, permission engine, upload service or task queue.
- UI permission gates are presentation only. Backend permission, current ownership, assignment scope and state checks remain mandatory.
- Use the authenticated client for ordinary private API requests. Presigned storage uploads and bearer SSE intentionally have separate transports.
- Keep access tokens in memory, refresh cookies HttpOnly, sensitive content out of logs, and secrets out of documentation. Use environment examples/placeholders; do not inspect real `.env` values unnecessarily.
- Validate authoritative data server-side. Preserve transaction/locking, foreign-key, idempotency and domain audit/outbox rules.
- Keep database and storage tests isolated. Do not access production systems or erase local data during exploration.
- Preserve supplied visual assets, existing design tokens, responsive behaviour and failure recovery. Do not invent metrics or verified achievements.
- Do not treat seeded permission codes, badge thresholds, mock pages or proposals as implemented event/AI functionality.
- Do not copy an older feature branch wholesale over newer development code. Transfer only the task's paths and audit the diff.

## Documentation maintenance

Update relevant docs when architecture, business rules, contracts, schema, setup or material feature status changes. Keep detailed explanations in `docs/` or existing feature/module READMEs. Keep these instructions concise. Do not require documentation churn for trivial edits. Record genuinely new architectural decisions using [decisions/README.md](docs/decisions/README.md); do not invent historical rationale.
