# Development guide

## Prerequisites and configuration

Use Node.js 22 and the declared pnpm 12.6.0 convention for `client/`. Backend targets Python 3.12 (`>=3.12` supported by manifest), uv and a compatible PostgreSQL release; setup examples use PostgreSQL 17. Redis, private S3-compatible storage and SMTP are additional configurable dependencies, not all provisioned by the repository.

Start with [client README](../client/README.md), [server setup](../server/README.md), and the [docs index](README.md). Inspect `.env.example` and [Settings](../server/app/core/config.py); keep actual environment files private. Never overwrite an existing `.env` simply to initialize an example.

- Frontend: `NEXT_PUBLIC_API_BASE_URL` is the backend origin, compiled into the browser bundle. Development defaults localhost:8000; private workflows need the backend.
- Backend: `DATABASE_URL` uses `postgresql+asyncpg://`; `APP_ENV`, JWT/cookie/CORS settings and approved local bootstrap values are required. Run from `server/` for working-directory-dependent Settings.
- Browser hosts/origins should match consistently (localhost versus 127.0.0.1 affects cookie site/origin rules).
- Storage and mail secrets/configuration belong in private operator configuration. Use disabled integrations when they are not configured; do not substitute fictional success responses.

## Everyday commands

From `client/`:

```sh
pnpm install --frozen-lockfile
pnpm dev
pnpm typecheck
pnpm lint
pnpm exec eslint <changed-files>
pnpm exec prettier --check <changed-files>
pnpm build
pnpm start
```

`pnpm start` serves a previous build. `pnpm format` rewrites TS/TSX; prefer targeted formatting. There is no package `test` script.

From `server/`:

```sh
uv sync --locked
uv run uvicorn app.main:app --host 127.0.0.1 --port 8000
uv run ruff check app alembic tests
uv run ruff format --check app alembic tests
uv run mypy app
```

`--reload` is useful while editing but deliberately restarts workers, so native API requests can fail during that interval. Stable Uvicorn is better for collection validation. Start only the services needed by the authorized task.

Install/run command names come from manifests/entry points and existing guides. Dependency installation, app checks and live service commands were not executed in this documentation-only review; do not interpret these examples as test results.

## Database and initial reference data

On an explicitly approved development/test target, follow [DATABASE.md](DATABASE.md): inspect Alembic graph, upgrade to head, then idempotent RBAC/country/Bhutan/organization-type seeds where required. Seeders mutate records; they are not read-only repository checks. Protect bootstrap credentials and never use the database superuser as the application account merely for convenience.

```sh
uv run alembic heads
uv run alembic upgrade head
uv run python -m app.seeders.seed_rbac
uv run python -m app.seeders.seed_countries
uv run python -m app.seeders.seed_bhutan_locations
uv run python -m app.seeders.seed_organization_types
```

Do not downgrade an application database to validate a change. Existing migration harnesses have different target guards and historical assumptions; inspect before invoking.

## Extending a feature

1. Read root/scoped instructions and the current implementation, contract, tests and business rule.
2. Check status/scope; distinguish planned domains from delivered code and protect unrelated work.
3. For UI, add a thin route wrapper and feature API/types/schema/hooks/page, reuse installed shadcn/Base UI, permission presentation, bounded query keys and failure recovery.
4. For backend, use the matching domain's router/schema/service/repository/model, current actor/scope and transaction rules. Register new router/models and seed permission metadata where needed.
5. Add/review constraints and an Alembic revision for real persisted changes. Keep historical migrations independent of evolving ORM/service imports.
6. Update consumer/contract and targeted tests, then relevant docs. Do not refactor all older patterns as a side effect.
7. Validate the actual viewport/API/DB layer touched. Summarize passed, failed and omitted checks separately.

See [API](API.md), [TESTING](TESTING.md), [CODEBASE_MAP](CODEBASE_MAP.md). Documentation maintenance is proportional to behaviour changes, not a mandatory rewrite for every formatting edit.

## Debugging without broad changes

| Symptom                                               | First checks                                                                                                                                    |
| ----------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------- |
| Valid route returns global 404 after branch change    | Check page file/current branch and actual running server directory; restart the intended frontend dev process and refresh before editing routes |
| Dashboard stays at session check or redirects         | Inspect auth/refresh response and cookie site/origin; distinguish 401 from transport/config error                                               |
| Feature shows access denied / API 403                 | Current effective permissions, active role/assignment/policy, applied schema and seeding; do not hide backend failure with a mock               |
| Settings or DB startup fails                          | Working directory, approved environment example/config, PostgreSQL availability; do not print secrets                                           |
| Email remains queued                                  | Durable job status, broker/worker configuration, EMAIL_ENABLED and sender quotas; queued is not delivered                                       |
| Browser upload fails                                  | Exact signed headers, no API credentials, URL origin, storage CORS/ETag exposure, purpose/size/state; preserve/retry the form safely            |
| Build cannot fetch fonts                              | `next/font/google` network dependency; report blocked network separately from a TypeScript/code failure                                         |
| Tailwind/Turbopack names a locked generated directory | Inspect the exact path/source scanning exclusions; avoid indiscriminate cache/profile deletion                                                  |
| Documentation differs from code                       | Prefer source for implemented behaviour, record requirement discrepancy and update the correct guide                                            |

These are investigation paths, not guarantees that each symptom has the same cause. Do not terminate unrelated processes or erase data while troubleshooting.
