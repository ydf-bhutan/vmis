# VMIS Server

FastAPI backend for VMIS / YDF / Y-VIA. Current source implements accounts/auth/RBAC, geography, private files, organizations and proposals, affiliations, volunteer consent/eligibility, coordinator applications/assignments, reference/framework catalogs, events, attendance, verified service hours, versioned certificate templates, signed certificate issuance/verification, audit access, and durable notifications/email. Vimo is a frontend demo.

[Repository overview](../README.md) · [Client documentation](../client/README.md)

[Location module setup, APIs, seed provenance and Postman flow](docs/locations.md)

[GNH, SDG, and Focus Areas API and dashboard integration](docs/gnh-sdg-api.md)

[Notifications, Celery/Redis setup and reusable email/in-app delivery](docs/notifications.md)

[Event certificate signing key setup](docs/certificate-signing/README.md)

## Requirements

- Python 3.12 or newer and [uv](https://docs.astral.sh/uv/).
- PostgreSQL 17 or another supported modern PostgreSQL release, including its `psql` client.
- Docker Desktop for local Redis, or an existing Redis service configured in `REDIS_URL`.
- Two terminals: one for PostgreSQL administration and one for the API.

The Windows examples below use PowerShell. Run API commands from `server/` so `.env` is loaded and `app.main` is importable.

## Local database setup

Start your PostgreSQL service. On Windows, check it with `Get-Service -Name 'postgresql*'`. If `psql` is not on `PATH`, use its full path, for example `& 'C:\Program Files\PostgreSQL\17\bin\psql.exe'`.

Connect as a PostgreSQL administrator:

```powershell
psql -h 127.0.0.1 -U postgres -d postgres
```

At the `postgres=#` prompt, create a dedicated local user and database. `\password` prompts for a password without putting it into the shell command history:

```sql
CREATE ROLE vmis LOGIN;
\password vmis
CREATE DATABASE vmis OWNER vmis;
\q
```

Use the password you chose in `DATABASE_URL`. If it contains URL reserved characters such as `@`, `:`, `/`, or `#`, percent-encode them in the URL. The database role only needs to own the `vmis` database; do not use the `postgres` superuser for the application.

## Environment and dependencies

From the repository root:

```powershell
cd server
if (-not (Test-Path -LiteralPath .env)) { Copy-Item .env.example .env }
uv sync --locked
docker compose -f compose.notifications.yml up -d redis
```

Edit `server/.env` and set these values:

| Variable                      | Purpose                                                                                                       |
| ----------------------------- | ------------------------------------------------------------------------------------------------------------- |
| `DATABASE_URL`                | Async PostgreSQL URL: `postgresql+asyncpg://vmis:<encoded-password>@127.0.0.1:5432/vmis`                      |
| `APP_ENV`                     | `development`, `test`, or `production`; development accepts missing `Origin` headers from API clients         |
| `JWT_SECRET_KEY`              | Random secret with at least 32 characters; never commit it                                                    |
| `JWT_ISSUER`                  | Access-token issuer; default `vmis-api`                                                                       |
| `ACCESS_TOKEN_MINUTES`        | Access-token lifetime; default 15, allowed 1–60                                                               |
| `REFRESH_TOKEN_DAYS`          | Refresh-cookie and session lifetime; default 7, allowed 1–30                                                  |
| `REFRESH_COOKIE_SECURE`       | `false` for plain HTTP localhost only; `true` for HTTPS deployments                                           |
| `CORS_ORIGINS`                | JSON array of exact allowed frontend origins, for example `["http://localhost:3000","http://127.0.0.1:3000"]` |
| `EMAIL_ENABLED`               | Enable SMTP delivery; false keeps email jobs pending while in-app delivery continues                          |
| `EMAIL_FROM_ADDRESS`          | Sender address used for invitations and recovery links                                                        |
| `EMAIL_SMTP_HOST`             | SMTP server hostname                                                                                          |
| `EMAIL_SMTP_PORT`             | SMTP port; use 587 for STARTTLS or 465 for implicit TLS                                                       |
| `EMAIL_SMTP_SECURITY`         | STARTTLS or TLS, matching the selected port                                                                   |
| `EMAIL_SMTP_USERNAME`         | SMTP account username                                                                                         |
| `EMAIL_SMTP_PASSWORD`         | SMTP account/application password; never commit it                                                            |
| `REDIS_URL`                   | Celery broker and notification update hints; local default redis://127.0.0.1:6379/0                           |
| `NOTIFICATIONS_WORKER_IN_APP` | true starts managed Celery children with the development API; false uses standalone workers and Beat          |
| `FRONTEND_URL`                | Frontend origin; account links use its `/set-password` route                                                  |
| `ACCOUNT_ACTION_TOKEN_HOURS`  | Invitation/recovery link lifetime; default 24, allowed 1–168                                                  |

Generate a secret in PowerShell without committing it:

```powershell
uv run python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Copy the output into `JWT_SECRET_KEY` in `.env`. Keep `.env` private; only `.env.example` belongs in version control.

For browser requests, use the same host name on both apps, such as `http://localhost:3000` for the client and `http://localhost:8000` for the API. A browser treats `localhost` and `127.0.0.1` as different sites, which affects the refresh cookie. If your frontend uses another origin, add that exact origin to `CORS_ORIGINS`. Set `REFRESH_COOKIE_SECURE=true` behind HTTPS in deployment.

## Create tables, seed roles, and run the API

From `server/` after configuring `.env`:

```powershell
uv run alembic upgrade head
```

Set these bootstrap values in `server/.env` before running the seeder. Use a unique password of at least 12 characters. The password is hashed before storage. Keep these credentials out of source control and rotate the password after initial setup if the account will be used beyond local development.

| Variable           | Purpose                                                                        |
| ------------------ | ------------------------------------------------------------------------------ |
| `ADMIN_EMAIL`      | Initial administrator email                                                    |
| `ADMIN_USERNAME`   | Initial administrator username (3-100 ASCII letters, digits, `_`, `.`, or `-`) |
| `ADMIN_PASSWORD`   | Initial administrator password (12-128 characters)                             |
| `ADMIN_FIRST_NAME` | Administrator profile first name                                               |
| `ADMIN_LAST_NAME`  | Administrator profile last name                                                |

Then run the idempotent seeder and start the API:

```powershell
uv run python -m app.seeders.seed_rbac
uv run uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Use this stable command while testing requests in Bruno. The API verifies its
PostgreSQL connection during startup, so wait for Uvicorn's
`Application startup complete` before sending requests. The source does not emit
a separate `PostgreSQL readiness check succeeded` message. Startup fails if PostgreSQL is unavailable instead
of letting the first API request discover the problem.

For active code editing, `--reload` is optional. Be aware that every detected file
change intentionally stops and replaces the worker; a request sent during that
brief restart can fail at the network layer and will not appear in the API access
log:

```powershell
uv run uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

The idempotent RBAC seeder synchronizes permissions and ADMIN, APPLICANT, VOLUNTEER, CLUSTER_COORDINATOR, DZONGKHAG_COORDINATOR and legacy COORDINATOR roles. It grants missing defaults without removing extra grants; live permissions remain database-derived. Bootstrap identity conflicts require resolution rather than password overwrite. Volunteer registration requires the seeded VOLUNTEER role. See [business rules](../docs/BUSINESS_RULES.md) for assignment scope and policy restrictions.

Open `http://localhost:8000/docs` for the interactive API reference. To check the schema version later, run `uv run alembic current`. Apply future migrations with `uv run alembic upgrade head`. Do not use `Base.metadata.create_all()` for application setup.

## Selected API entry points

The table below is a partial reference. Mounted routers and generated `/docs` / `/openapi.json` define current contracts; see the [API guide](../docs/API.md) and [runnable collection](vmis-api-docs/README.md).

| Method     | Path                                               | Purpose                                                                                                          |
| ---------- | -------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------- |
| `POST`     | `/api/v1/volunteers/register`                      | Create a volunteer user and profile and assign the seeded `VOLUNTEER` role; returns a standard response envelope |
| `POST`     | `/api/v1/auth/login`                               | Authenticate; return the access token in the response envelope and refresh token in an HttpOnly cookie           |
| `POST`     | `/api/v1/auth/refresh`                             | Rotate the refresh cookie and return the new access token in the response envelope                               |
| `POST`     | `/api/v1/auth/logout`                              | Revoke the refresh session, clear the cookie, and return a standard response envelope                            |
| `GET`      | `/api/v1/auth/me`                                  | Return the active user and effective permission codes in a standard response envelope                            |
| `GET`      | `/api/v1/roles?page=1&page_size=20`                | Paginated role list and assigned permissions (`roles.read`)                                                      |
| `GET`      | `/api/v1/roles/{role_id}`                          | Retrieve a role and its assigned permissions (`roles.read`)                                                      |
| `GET`      | `/api/v1/permissions?page=1&page_size=20`          | Paginated permission catalog (`permissions.read`)                                                                |
| `POST`     | `/api/v1/roles`                                    | Create a custom role and assign permission IDs (`roles.create`)                                                  |
| `PUT`      | `/api/v1/roles/{role_id}`                          | Update role details and replace assigned permissions (`roles.update` and `permissions.update`)                   |
| `PATCH`    | `/api/v1/roles/{role_id}/status`                   | Activate or deactivate a role (`roles.update`)                                                                   |
| `DELETE`   | `/api/v1/roles/{role_id}`                          | Delete an unassigned custom role (`roles.delete`)                                                                |
| `PUT`      | `/api/v1/roles/{role_id}/permissions`              | Replace a role's permission assignments (`permissions.update`)                                                   |
| `GET`      | `/api/v1/users`                                    | Paginated user search/filter/sort (`users.read`)                                                                 |
| `GET`      | `/api/v1/users/{user_id}`                          | Retrieve user profile, roles, and account details (`users.read`)                                                 |
| `POST`     | `/api/v1/users`                                    | Create a pending account and queue an invitation (`users.create` and `roles.assign`)                             |
| `PUT`      | `/api/v1/users/{user_id}`                          | Update identity/profile fields and replace selected roles (`users.update` and `roles.assign`)                    |
| `POST`     | `/api/v1/users/{user_id}/activate`                 | Activate an account (`users.activate`)                                                                           |
| `POST`     | `/api/v1/users/{user_id}/deactivate`               | Deactivate an account (`users.deactivate`)                                                                       |
| `POST`     | `/api/v1/users/{user_id}/resend-invitation`        | Replace a pending user's invitation (`users.resend_invitation`)                                                  |
| `POST`     | `/api/v1/users/{user_id}/recovery-link`            | Queue an active user's recovery link (`users.send_recovery_link`)                                                |
| `GET/POST` | `/api/v1/volunteer-terms`                          | Search/list or create volunteer terms (`volunteer_terms.read`/`volunteer_terms.create`)                          |
| `GET/PUT`  | `/api/v1/volunteer-terms/{term_id}`                | Retrieve or update a volunteer term (`volunteer_terms.read`/`volunteer_terms.update`)                            |
| `PATCH`    | `/api/v1/volunteer-terms/{term_id}/status`         | Activate or deactivate a volunteer term (`volunteer_terms.deactivate`)                                           |
| `DELETE`   | `/api/v1/volunteer-terms/{term_id}`                | Delete an unused volunteer term (`volunteer_terms.delete`)                                                       |
| `GET/POST` | `/api/v1/resource-categories`                      | Search/list or create resource categories (`resource_categories.read`/`resource_categories.create`)              |
| `GET/PUT`  | `/api/v1/resource-categories/{category_id}`        | Retrieve or update a resource category (`resource_categories.read`/`resource_categories.update`)                 |
| `PATCH`    | `/api/v1/resource-categories/{category_id}/status` | Activate or deactivate a resource category (`resource_categories.deactivate`)                                    |
| `DELETE`   | `/api/v1/resource-categories/{category_id}`        | Delete an unused resource category (`resource_categories.delete`)                                                |
| `POST`     | `/api/v1/auth/set-password`                        | Consume a one-time invitation/recovery token and set the password                                                |
| `GET`      | `/`                                                | Basic API greeting in a standard response envelope                                                               |

Admin-created users have a one-time invitation queued for the configured SMTP transport.
The token is HMAC-derived from its token UUID, and only its SHA-256 hash is stored
in `account_action_tokens`; the usable token is rendered for email, not returned
by the user-management API. Account creation and email enqueue commit atomically;
later SMTP failure does not roll back the account. Queued does not mean delivered.
Resending invalidates outstanding account-action tokens. Invitation tokens
activate pending users when their password is set, while recovery tokens preserve
the current account status. Deactivation preserves user data and revokes active
refresh sessions.

Registration requires `email`, `username`, `password`, and `first_name`; `middle_name`, `last_name`, `date_of_birth`, `gender`, and `phone` are optional. Passwords must have at least 12 characters. Usernames allow letters, digits, `_`, `.`, and `-`. Email and username are normalized to lowercase. Duplicate email or username returns HTTP 409. Registration does not log the user in; call login next.

Volunteer-term and resource-category names are unique without regard to letter
case. New records are active by default and are retained when deactivated.
Volunteer durations are whole years from 1 through 100. Both list endpoints
support `search`, `is_active`, `sort_by`, `sort_order`, `page`, and `page_size`.

The login and refresh token response is shaped like:

```json
{
  "success": true,
  "message": "Login successful",
  "data": { "access_token": "<JWT>", "token_type": "bearer", "expires_in": 900 }
}
```

The authenticated `/api/v1/auth/me` response includes a sorted `permissions` array containing the user's effective permission codes. The frontend uses these codes to decide which routes and controls to display; API routes must still enforce permissions on the server.

The refresh token is never returned in JSON. It is an opaque random token whose SHA-256 hash is stored in `auth_sessions`; the cookie is `HttpOnly`, `SameSite=Lax`, scoped to `/api/v1/auth`, and `Secure` when configured. Refresh rotates it, and logout revokes it. Access tokens are short-lived JWTs and remain valid until expiry after logout. Keep access tokens in memory in browser clients and send them as `Authorization: Bearer <token>`; do not put them in local storage.

## Response formats

Standard successful endpoints use a generic envelope:

```json
{
  "success": true,
  "message": "Volunteer registered successfully",
  "data": {
    "id": "<uuid>",
    "email": "volunteer@example.com",
    "username": "volunteer1",
    "status": "ACTIVE",
    "first_name": "Demo",
    "middle_name": null,
    "last_name": "Volunteer"
  }
}
```

Paginated endpoints use the same success, message, and data fields, with page metadata in `meta`:

```json
{
  "success": true,
  "message": "Roles retrieved successfully",
  "data": [],
  "meta": {
    "page": 1,
    "page_size": 20,
    "total_items": 0,
    "total_pages": 0,
    "has_next": false,
    "has_previous": false
  }
}
```

Pagination defaults to page 1 with 20 records per page. `page_size` must be between 1 and 100. Login and refresh place their token payload inside `data`; the opaque refresh token remains only in the HttpOnly cookie. Logout returns HTTP 200 with the standard envelope and `data: null`.

When `APP_ENV=development`, login, refresh, and logout accept requests without an `Origin` header so Postman and Bruno can call the API directly. If an `Origin` header is present, it must match the API origin or one of `CORS_ORIGINS`. In `test` and `production`, an allowed `Origin` is required. Browser requests send it automatically. For refresh and logout, browser clients must also use `credentials: "include"`.

## Try the flow in PowerShell

Run this from another PowerShell terminal after starting the API. Change the example password before use:

```powershell
$base = 'http://localhost:8000'
$origin = @{ Origin = 'http://localhost:3000' }
$volunteer = @{
  email = 'volunteer@example.com'
  username = 'volunteer1'
  password = 'replace-with-a-long-unique-password'
  first_name = 'Demo'
  last_name = 'Volunteer'
} | ConvertTo-Json
Invoke-RestMethod "$base/api/v1/volunteers/register" -Method Post -ContentType 'application/json' -Body $volunteer

$webSession = New-Object Microsoft.PowerShell.Commands.WebRequestSession
$login = @{ email = 'volunteer@example.com'; password = 'replace-with-a-long-unique-password' } | ConvertTo-Json
$tokens = Invoke-RestMethod "$base/api/v1/auth/login" -Method Post -ContentType 'application/json' -Headers $origin -Body $login -WebSession $webSession
# Keep the bearer token private; use it only in request headers.
Invoke-RestMethod "$base/api/v1/auth/me" -Headers @{ Authorization = "Bearer $($tokens.data.access_token)" }
$newTokens = Invoke-RestMethod "$base/api/v1/auth/refresh" -Method Post -Headers $origin -WebSession $webSession
Invoke-RestMethod "$base/api/v1/auth/logout" -Method Post -Headers $origin -WebSession $webSession
```

The registration password in this example is only for local testing. PowerShell variables and command history can expose it; use a test account. If using Swagger UI, complete registration first, then call login. The browser handles the cookie automatically.

## Structure

- `app/main.py`: routers, middleware and lifespan.
- `app/core/`: working-directory-dependent Settings and health.
- `app/db/`: async session, model registry and historical migration compatibility.
- `app/modules/`: domain models/schemas/repositories/services/routers. Catalogs are separate packages (`event_types`, `skills`, `occupations`, `qualifications`, `volunteer_terms`, `resource_categories`, `gnh_pillars`, `sdgs`, `focus_areas`, `badge_rules`); `resources` is the managed Resource Library domain rather than a catalog aggregation package.
- `app/shared/`: response/pagination/workflow/date/catalog helpers.
- `app/integrations/`: private object storage, SMTP and Celery.
- `app/seeders/`, `app/scripts/`: bootstrap/reference writes, workers and cleanup.
- `alembic/`, `tests/`, `scripts/`, `docs/`, `vmis-api-docs/`: migrations, verification and focused contracts.

Own avatar has a Files FK/workflow and email verification is implemented. Profiles and approvals do not imply implemented event/attendance/portfolio services. Read the [codebase map](../docs/CODEBASE_MAP.md), [database guide](../docs/DATABASE.md), and dated [status snapshot](../docs/PROJECT_STATUS.md) for current boundaries.

## Development checks

Run these from `server/`:

```powershell
uv run ruff check app alembic tests
uv run ruff format --check app alembic tests
uv run mypy app
uv run pytest tests/unit -q
```

## Running tests

After `uv sync --locked`, run from `server/`:

```powershell
uv run pytest tests/unit -q
uv run pytest tests/unit/auth -q
uv run pytest tests/unit/auth/test_auth_services.py -q
uv run pytest tests/unit --cov --cov-report=term-missing --cov-report=html
```

The unit suite covers isolated services, schemas, validation and adapters across domains, including auth and test-environment guards. It blocks outgoing connections and needs no database, Redis, storage or SMTP service. Root conftest disables dotenv loading and replaces inherited application settings with synthetic values. Coverage currently measures auth and permission services; open `htmlcov/index.html` for the report. This is scoped unit coverage, not whole-server/API integration coverage.

Tests belong in `tests/unit/<domain>/` or `tests/integration/<domain>/`; separate concurrency, migration, contract and provider directories hold those suites too. See [tests/README.md](tests/README.md) for directory conventions, fixtures, the guarded migration command, disposable database setup, and exact prerequisites. Database-backed integration tests require a migrated local `TEST_DATABASE_URL` named `vmis_test` or `vmis_test_<suffix>`; they must never fall back to an application database. HTTP tests using mocked persistence can run without a database via `uv run pytest tests/integration -m "not database"`.

After migrating the disposable database, run `uv run pytest tests/integration/auth -q` for real auth HTTP/database workflows. See the [auth integration guide](tests/integration/auth/README.md) for login, refresh/logout, account links, password changes and rollback coverage. Server CI provisions PostgreSQL 17 and runs this suite separately from unit tests.

All tests now live in the appropriate suite/domain folders; run `uv run pytest tests --collect-only -q` to inspect collection or `uv run pytest tests` to run all eligible cases. SDG imports/contracts and the migration-head assertion have been updated. The provider suite includes a local SMTP listener; live storage requires explicit provider configuration. Tests cannot implicitly reuse developer `.env` credentials. Read [TESTING.md](../docs/TESTING.md) before running broader suites and report skipped/live layers separately.

## Private Files infrastructure

Read [docs/storage.md](docs/storage.md) for architecture, configuration, dedicated
RustFS credentials, bucket/IAM/CORS setup, single and multipart flows, lifecycle,
cleanup and deployment verification. Storage defaults to disabled until configured;
enabled storage requires a private bucket and separate internal/public endpoints.
Files were introduced in migration `20261005_0004`, after `20261004_0003`.
These are historical introduction revisions; current setup uses `alembic upgrade head`
and the unified source graph currently ends at `20261014_0043`.

Bruno requests are in [vmis-api-docs/files](vmis-api-docs/files/); the collection
[setup guide](vmis-api-docs/README.md) explains the **files local** environment and
binary sample preparation. Older guides mention Files/Locations Postman exports;
no `server/postman/` directory is present in this checkout. Use the checked-in Bruno requests.

Domains use `FileService` for attachment validation, promotion and authorized
downloads. Onboarding uses it for private consent and application documents.
Malware scanning is an extension point and currently reports `NOT_CONFIGURED`.

## Onboarding backend

Organizations, Volunteer consent, affiliations and coordinator applications are
documented in [docs/onboarding.md](docs/onboarding.md). Migration
`20261006_0005` introduced these tables historically; apply the current full
migration graph with `alembic upgrade head`, rerun RBAC seeds and seed organization types before using these APIs.
Native requests live in the existing Bruno collection under **Onboarding**;
Older Postman export references do not identify files present in this checkout. Verification email and
workflow notifications use the current Celery/Redis dispatcher and configured SMTP
transport documented in [docs/notifications.md](docs/notifications.md). Development
can supervise workers through NOTIFICATIONS_WORKER_IN_APP. Production requires
that flag false and separately supervised workers/Beat. EMAIL_WORKER_IN_APP is
legacy compatibility configuration, not the current application startup switch.
Transactional outbox events and email jobs retain delivery/retry history. Queued
is not sent, and SMTP acceptance is not guaranteed inbox delivery.
