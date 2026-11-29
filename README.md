# VMIS — Volunteer Management Information System

VMIS is being developed for the Bhutan Youth Development Fund (YDF) and Young Volunteers in Action (Y-VIA). It supports account, affiliation, consent, coordinator, profile/portfolio, event and programme-administration workflows.

See [current implementation status](docs/PROJECT_STATUS.md) for delivered features and remaining boundaries. Vimo includes streamed chat and scoped record tools. Event workflows include attendance-backed service-hour credits, hour-threshold recognition and signed certificates; production configuration and acceptance require independent verification.

[Wangchen Thinley's testing, deployment and conclusion report](docs/WANGCHEN_THINLEY_REPORT.md) contains the assignment sections. The [verification record](docs/verification/README.md) records the 29 November 2026 local checks, failures, evidence and reproduction commands.

**Live website:** pending deployment verification. The repository includes a [Vercel frontend configuration](client/vercel.json), [Coolify production stack](compose.production.yml) and [deployment guide](docs/DEPLOYMENT.md). A verified public URL has not yet been recorded.

## Documentation and agent entry points

- [Knowledge base and task reading paths](docs/README.md)
- [Product context](docs/PROJECT_CONTEXT.md) · [Architecture](docs/ARCHITECTURE.md) · [Codebase map](docs/CODEBASE_MAP.md)
- [Business rules](docs/BUSINESS_RULES.md) · [Features](docs/FEATURES.md) · [Security](docs/SECURITY.md)
- [Development](docs/DEVELOPMENT_GUIDE.md) · [Database](docs/DATABASE.md) · [API](docs/API.md) · [Testing](docs/TESTING.md) · [Deployment](docs/DEPLOYMENT.md)
- [Client guide](client/README.md) · [Server setup](server/README.md) · [Runnable API collection](server/vmis-api-docs/README.md)
- [Root AGENTS.md](AGENTS.md), [client instructions](client/AGENTS.md), [server instructions](server/AGENTS.md); adjacent CLAUDE files import the same scoped guidance.

## Repository

| Directory            | Responsibility                                                                                    |
| -------------------- | ------------------------------------------------------------------------------------------------- |
| `client/`            | Next.js / React / TypeScript, Tailwind, shadcn/Base UI, TanStack Query, Zod                     |
| `server/`            | Python 3.12+, FastAPI/Pydantic, async SQLAlchemy/PostgreSQL, Alembic, private storage and workers |
| `docs/`              | Cross-cutting product/architecture/rules/status and coding-agent navigation                       |
| `.github/workflows/` | Client and backend test/check workflows                                                           |

Dependency declarations and locks, not this overview, govern exact versions. Use **pnpm** for the client and **uv** for the server. Current server catalogs have separate domain packages; old resources-package references in historical documents are not current imports.

## Local setup

Install Node.js 22/pnpm, Python 3.12+/uv and a compatible PostgreSQL server. Configure an approved local database and private environment values using examples and the [server database guide](server/README.md#local-database-setup). Do not overwrite existing environment files or copy credentials into documentation.

In `client/`:

```sh
pnpm install --frozen-lockfile
pnpm dev
```

In `server/`, after configuration and confirmation of the intended target:

```sh
uv sync --locked
uv run alembic upgrade head
uv run python -m app.seeders.seed_rbac
uv run uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Migrations/seeds mutate that target. Country/Bhutan/organization reference seeds and optional Redis/storage/email setup are described in [development](docs/DEVELOPMENT_GUIDE.md), [onboarding](server/docs/onboarding.md), [storage](server/docs/storage.md) and [notifications](server/docs/notifications.md).

Frontend: localhost:3000. Backend generated API documentation: localhost:8000/docs. Static public content can render independently; authenticated registration/management need the backend, and uploads/delivery need their configured integrations.

## Development checks

From `client/`: `pnpm typecheck`, targeted ESLint/Prettier, `pnpm build`, and the Vitest auth unit suite. From `server/`: Ruff and mypy, then the isolated pytest unit suite.

```sh
# From client/
pnpm test:unit
pnpm test:integration
pnpm test:coverage

# From server/
uv run pytest tests/unit -q
uv run pytest tests/unit --cov --cov-report=term-missing --cov-report=html
```

See the [frontend test guide](client/tests/README.md), [backend test guide](server/tests/README.md), and [testing overview](docs/TESTING.md) for placement, focused runs, coverage, fixtures and execution limits. Server unit, HTTP/database integration, concurrency, migration, contract and provider tests are organized by suite/domain. [Frontend auth integration](client/tests/integration/auth/README.md) uses real components/hooks/transport with MSW; [backend auth integration](server/tests/integration/auth/README.md) exercises HTTP and migrated PostgreSQL. [Playwright E2E](client/tests/e2e/README.md) covers recovery navigation, guest redirects and opt-in synthetic login/refresh persistence. Database/provider tests require explicit disposable infrastructure and must never use application data.

## Known configuration limits

Client CI uses pnpm and defines test coverage, lint, typecheck and build checks. Server CI defines unit tests, contract/static checks and a PostgreSQL job for auth, events, files and onboarding. Hosted CI success and live providers require separate verification. Both workflows include the development branch. Local Redis and [disposable test services](compose.test.yml) are supplied; a complete production deployment has not been verified. See the [verification record](docs/verification/README.md) for fresh local results and [testing limitations](docs/TESTING.md) for suite prerequisites.

Existing implementation reports and the [AI research proposal](VMIS_AI_FEATURE_RESEARCH_AND_RECOMMENDATIONS.md) retain historical scope/validation and should not be confused with current source or fresh test results.

## Contributing

Read applicable agent instructions and existing feature/domain patterns. Use installed shadcn controls for frontend work; enforce backend permissions, scope and transaction rules. Preserve unrelated changes, update meaningful documentation/contracts, and report exact validation limits. Keep secrets/private environment files out of Git. Commit/push only when authorized by the task.

No repository license file was found during the assessment.
