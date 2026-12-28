# VMIS server

The VMIS API and background workers. It is a FastAPI application backed by PostgreSQL, with Celery and Redis for background work and private S3-compatible storage for files.

[Repository overview](../README.md) · [Documentation index](../docs/README.md) · [Domain guides](docs/README.md) · [API collection](vmis-api-docs/README.md) · [Server conventions](AGENTS.md)

## Tech stack

| Area | Technologies |
| --- | --- |
| API | Python 3.12+, FastAPI, Pydantic, Uvicorn |
| Persistence | PostgreSQL 17, SQLAlchemy 2 (async) with asyncpg, Alembic |
| Background work | Celery, Celery Beat, Redis |
| Files | S3-compatible storage through boto3, ClamAV scanning |
| Security | Argon2 password hashing, JWT access tokens, rotating refresh sessions |
| Documents | Playwright Chromium for PDF, openpyxl for Excel |
| AI assistant | LangChain, LangGraph, Qdrant, optional Langfuse tracing |
| Quality | pytest, Ruff, mypy |

Versions are set in [pyproject.toml](pyproject.toml) and locked in [uv.lock](uv.lock).

## Getting started

You need Python 3.12 or newer, [uv](https://docs.astral.sh/uv/), PostgreSQL 17 and Docker. Run every command from `server/`, because settings are loaded from `.env` in the working directory.

### Local database setup

Connect as a PostgreSQL administrator:

```sh
psql -h 127.0.0.1 -U postgres -d postgres
```

Create a dedicated role and database. `\password` keeps the password out of your shell history.

```sql
CREATE ROLE vmis LOGIN;
\password vmis
CREATE DATABASE vmis OWNER vmis;
\q
```

Do not run the application as the `postgres` superuser.

### Configuration

Copy [.env.example](.env.example) to `.env` if you do not already have one, then set these values:

| Variable | Value |
| --- | --- |
| `DATABASE_URL` | `postgresql+asyncpg://vmis:<password>@127.0.0.1:5432/vmis`. Percent-encode reserved characters in the password. |
| `APP_ENV` | `development` |
| `JWT_SECRET_KEY` | A random secret of at least 32 characters |
| `REFRESH_COOKIE_SECURE` | `false` for local HTTP, `true` everywhere else |
| `CORS_ORIGINS` | `["http://localhost:3000"]` |
| `FRONTEND_URL` | `http://localhost:3000` |
| `REDIS_URL` | `redis://127.0.0.1:6379/0` |
| `ADMIN_EMAIL`, `ADMIN_USERNAME`, `ADMIN_PASSWORD`, `ADMIN_FIRST_NAME`, `ADMIN_LAST_NAME` | The first administrator account. The password needs 12 to 128 characters. |

Generate a secret with:

```sh
uv run python -c "import secrets; print(secrets.token_urlsafe(48))"
```

[Settings](app/core/config.py) defines every option and its validation. Never commit `.env`.

### Install and run

```sh
uv sync --locked
docker compose -f compose.notifications.yml up -d redis
uv run alembic upgrade head
uv run python -m app.seeders.seed_rbac
uv run uvicorn app.main:app --host 127.0.0.1 --port 8000
```

`seed_rbac` creates the permissions, built-in roles and first administrator. It is safe to rerun. Add `--reload` to Uvicorn to restart on code changes.

| Address | Purpose |
| --- | --- |
| http://localhost:8000/docs | Interactive API reference |
| http://localhost:8000/health/live | Process liveness |
| http://localhost:8000/health/ready | Database, storage and scanner readiness |
| http://localhost:8000/health/worker | Worker status |

### Reference data

Registration and event forms need reference data. These commands write to the configured database:

```sh
uv run python -m app.seeders.seed_bhutan_locations
uv run python -m app.seeders.seed_organization_types
uv run python -m app.seeders.seed_reference_catalogs
uv run python -m app.seeders.seed_reference_institutions
```

Read the [database guide](../docs/DATABASE.md) before seeding anything other than a local database. The [seed data notes](app/seeders/data/README.md) record where the data comes from.

## Optional services

| Service | Enable with | Guide |
| --- | --- | --- |
| File uploads | `STORAGE_ENABLED` and the S3 settings | [Object storage](docs/storage.md) |
| Email delivery | `EMAIL_ENABLED` and the SMTP settings | [Email](docs/email.md) |
| Background workers | `NOTIFICATIONS_ENABLED` | [Notifications and workers](docs/notifications.md) |
| Certificate signing | `CERTIFICATE_SIGNING_*` | [Certificate signing](docs/certificate-signing.md) |
| Vimo assistant | `VIMO_*` | [Vimo setup](../client/features/assistant/README.md) |

In development, `NOTIFICATIONS_WORKER_IN_APP=true` lets the API start and supervise its own workers. Production sets it to `false` and runs each worker group separately.

## Project structure

```text
server/
├── app/
│   ├── main.py          Router registration, middleware and lifespan
│   ├── core/            Settings, health checks and rate limits
│   ├── db/              Sessions and the model registry
│   ├── integrations/    Object storage, SMTP and Celery adapters
│   ├── modules/         Business domains
│   ├── scripts/         Worker, release and maintenance commands
│   ├── seeders/         Roles, permissions and reference data
│   └── shared/          Response, pagination and catalog helpers
├── alembic/             Database migrations
├── deploy/              PostgreSQL and ClamAV images and SQL
├── docs/                Domain guides
├── scripts/             Development and verification tools
├── tests/               Test suites
├── vmis-api-docs/       Bruno API collection
└── Dockerfile           Production image for the API and workers
```

A domain in `app/modules/` separates its layers:

| Layer | Responsibility |
| --- | --- |
| Router | HTTP validation and dependencies |
| Service | Business rules, authorization scope and transactions |
| Repository | Database queries |
| Schema | Request and response contracts |
| Model | Persistence and constraints |

## API conventions

- Application routes are under `/api/v1`. The running application's `/docs` page is the current contract.
- Successful responses use `{ "success", "message", "data" }`. Paginated lists add `meta`.
- Send the access token as `Authorization: Bearer <token>`. The refresh token is only ever set as an HttpOnly cookie.
- Outside development, login, refresh and logout require an allowed `Origin` header.

See the [API guide](../docs/API.md) for errors and pagination. The [Bruno collection](vmis-api-docs/README.md) has runnable requests.

## Database migrations

```sh
uv run alembic heads
uv run alembic current
uv run alembic upgrade head
```

Use migrations for every schema change. Never edit a migration that has been applied, and never create tables with `Base.metadata.create_all()`.

## Testing and checks

```sh
uv run pytest tests/unit -q
uv run ruff check app alembic tests
uv run ruff format --check app alembic tests
uv run mypy app
```

Unit tests block outgoing connections and need no services. Database suites need a migrated, disposable PostgreSQL database named `vmis_test` or `vmis_test_<suffix>` in `TEST_DATABASE_URL`. See the [server test guide](tests/README.md).

## Deployment

[compose.production.yml](../compose.production.yml) runs the API, migrations, workers, scheduler and supporting services from the [Dockerfile](Dockerfile). Follow the [deployment guide](../docs/DEPLOYMENT.md).

## Troubleshooting

| Problem | What to check |
| --- | --- |
| Startup fails | PostgreSQL is running, `DATABASE_URL` is correct and the command ran from `server/`. |
| Sign-in works but the session does not persist | The client and API use the same host name, and `REFRESH_COOKIE_SECURE` is `false` on local HTTP. |
| Email stays queued | Redis and the workers are running, and `EMAIL_ENABLED` is `true`. |
| Registration lists are empty | The [reference data](#reference-data) has been seeded. |
