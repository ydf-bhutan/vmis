# VMIS: Volunteer Management Information System

[![Client CI](https://github.com/ydf-bhutan/vmis/actions/workflows/client-ci.yml/badge.svg)](https://github.com/ydf-bhutan/vmis/actions/workflows/client-ci.yml)
[![Server tests](https://github.com/ydf-bhutan/vmis/actions/workflows/server-ci.yml/badge.svg)](https://github.com/ydf-bhutan/vmis/actions/workflows/server-ci.yml)
[![Browser E2E](https://github.com/ydf-bhutan/vmis/actions/workflows/e2e.yml/badge.svg)](https://github.com/ydf-bhutan/vmis/actions/workflows/e2e.yml)

VMIS is the volunteer platform of the Bhutan Youth Development Fund (YDF) and Young Volunteers In Action (Y-VIA). Volunteers use it to find events and build a record of their service. Coordinators and administrators use it to manage participation, attendance, approvals and reporting.

[Features](#features) · [Tech stack](#tech-stack) · [Architecture](#architecture) · [Getting started](#getting-started) · [Testing](#testing) · [Deployment](#deployment) · [Documentation](#documentation) · [Contributing](#contributing)

## Features

- **Accounts and access:** registration, email verification, invitations, session management, and configurable roles and permissions.
- **Volunteer onboarding:** profiles, Organization / Institution memberships, guardian consent and coordinator applications.
- **Events:** drafting, approval, registration, QR check-in, attendance, feedback, service hours, certificates and reports.
- **Portfolios and recognition:** evidence-backed skills and achievements, badge rules and testimonials.
- **Programme reporting:** role-specific dashboards, programme reports and document exports.
- **Communication:** announcements, in-app notifications and queued email delivery.
- **Administration:** locations, categories and frameworks, the Resource Library, email settings and audit history.
- **Vimo:** an AI assistant that answers platform questions and works within the signed-in user's permissions.

See the [feature inventory](docs/FEATURES.md) for source locations and [current status](docs/PROJECT_STATUS.md) for known limits.

## Tech stack

| Layer | Technologies |
| --- | --- |
| Frontend | Next.js 16 (App Router), React 19, TypeScript, Tailwind CSS 4, shadcn/ui on Base UI, TanStack Query, Zod |
| Backend | Python 3.12+, FastAPI, Pydantic, SQLAlchemy 2 (async), Alembic |
| Data and storage | PostgreSQL 17, Redis, private S3-compatible object storage |
| Background work | Celery workers and Celery Beat |
| AI assistant | LangChain, LangGraph, Qdrant, Ollama embeddings |
| Testing | Vitest, React Testing Library, MSW, Playwright, pytest |
| Tooling | pnpm, uv, ESLint, Prettier, Ruff, mypy, Docker Compose, GitHub Actions |

Exact versions are set in [client/package.json](client/package.json) and [server/pyproject.toml](server/pyproject.toml).

## Architecture

```mermaid
flowchart LR
    B["Browser"] --> W["Next.js client"]
    B -->|"REST and event streams"| A["FastAPI API"]
    B -->|"Presigned transfers"| S[("Private object storage")]
    A --> P[("PostgreSQL")]
    A --> R[("Redis")]
    A --> S
    A --> M["AI model provider"]
    R --> C["Celery workers"]
    C --> P
    C --> E["SMTP provider"]
```

The API enforces permissions, ownership and assignment scope. PostgreSQL holds the durable state for business records, email jobs and audit events, while Redis carries work signals. Read the [architecture guide](docs/ARCHITECTURE.md) for the request, storage and worker flows.

## Project structure

```text
vmis/
├── client/               Next.js web application
├── server/               FastAPI API, workers, migrations and seeders
│   ├── docs/             Backend domain guides
│   └── vmis-api-docs/    Runnable Bruno API collection
├── docs/                 Product, architecture and operations guides
├── decisions/            Architecture decision records
├── deploy/               Production environment template and Redis image
├── .github/workflows/    Continuous integration
├── compose.test.yml      Disposable services for tests
└── compose.production.yml  Production backend stack
```

The [codebase map](docs/CODEBASE_MAP.md) lists each frontend feature and backend domain.

## Getting started

### Prerequisites

- Node.js 22 and [pnpm](https://pnpm.io/installation)
- Python 3.12 or newer and [uv](https://docs.astral.sh/uv/)
- PostgreSQL 17
- Docker, for local Redis

### 1. Clone the repository

```sh
git clone git@github.com:ydf-bhutan/vmis.git
cd vmis
```

### 2. Start the API

[Create a local database](server/README.md#local-database-setup), then copy `server/.env.example` to `server/.env` and fill in the [required settings](server/README.md#configuration).

```sh
cd server
uv sync --locked
docker compose -f compose.notifications.yml up -d redis
uv run alembic upgrade head
uv run python -m app.seeders.seed_rbac
uv run uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Migrations and seeders change the database in `DATABASE_URL`, so check that it points to your local database first. Registration also needs the [reference data](server/README.md#reference-data).

### 3. Start the client

In a second terminal:

```sh
cd client
pnpm install --frozen-lockfile
pnpm dev
```

| Service | Address |
| --- | --- |
| Web application | http://localhost:3000 |
| API reference | http://localhost:8000/docs |
| API readiness | http://localhost:8000/health/ready |

Use `localhost` for both applications. Mixing it with `127.0.0.1` breaks the browser session. File uploads, email delivery and Vimo each need [extra configuration](server/README.md#optional-services).

## Testing

| From | Command | Runs |
| --- | --- | --- |
| `client/` | `pnpm test` | Unit and integration tests |
| `client/` | `pnpm lint` and `pnpm typecheck` | Static checks |
| `client/` | `pnpm test:e2e --project chromium` | Browser journeys against a real API and disposable database |
| `server/` | `uv run pytest tests/unit -q` | Unit tests, with no external services |
| `server/` | `uv run ruff check app alembic tests` and `uv run mypy app` | Static checks |

Integration, migration and provider suites need disposable services. Never point them at application data. The [testing guide](docs/TESTING.md) covers the setup.

## Deployment

The supported setup runs the client on Vercel and the backend stack on Coolify from [compose.production.yml](compose.production.yml). Start with the [deployment guide](docs/DEPLOYMENT.md). A [single Linux server design](docs/PRODUCTION_DEPLOYMENT_PLAN.md) is proposed but not yet built.

## Documentation

| Topic | Guide |
| --- | --- |
| All documentation | [Documentation index](docs/README.md) |
| Applications | [Client](client/README.md) · [Server](server/README.md) |
| Product | [Context](docs/PROJECT_CONTEXT.md) · [Business rules](docs/BUSINESS_RULES.md) · [Permissions](docs/PERMISSIONS.md) |
| Engineering | [Development](docs/DEVELOPMENT_GUIDE.md) · [API](docs/API.md) · [Database](docs/DATABASE.md) · [Decisions](decisions/README.md) |
| Operations | [Deployment](docs/DEPLOYMENT.md) · [Security](docs/SECURITY.md) · [Audit logging](docs/AUDIT_LOGGING.md) |

## Contributing

1. Create a branch from `main`.
2. Follow the [development guide](docs/DEVELOPMENT_GUIDE.md) and the conventions for the [client](client/AGENTS.md) or [server](server/AGENTS.md).
3. Add or update tests, and update the relevant guide when a contract or workflow changes.
4. Run the checks for the area you changed, then open a pull request.

Never commit `.env` files, credentials or personal data. Report security problems privately to the maintainers rather than in a public issue.

## License

This repository has no license file. Contact the maintainers before reusing the code or assets.
