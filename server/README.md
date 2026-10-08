# VMIS Server

FastAPI backend for the Volunteer Management Information System. Implemented modules include `users`, `auth`, `roles`, `permissions`, `locations`, `files`, `organizations`, `volunteers`, `coordinators`, and `onboarding`. APIs support account registration/authentication, geography, private verified uploads, organization proposals, affiliations, guardian consent, coordinator approvals and computed eligibility.

[Repository overview](../README.md) · [Client documentation](../client/README.md)

[Location module setup, APIs, seed provenance and Postman flow](docs/locations.md)

[GNH, SDG, and Focus Areas API and dashboard integration](docs/gnh-sdg-api.md)

[Notifications, Celery/Redis setup and reusable email/in-app delivery](docs/notifications.md)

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
Copy-Item .env.example .env
uv sync --locked
docker compose -f compose.notifications.yml up -d redis
```

Edit `server/.env` and set these values:

| Variable | Purpose |
| --- | --- |
| `DATABASE_URL` | Async PostgreSQL URL: `postgresql+asyncpg://vmis:<encoded-password>@127.0.0.1:5432/vmis` |
| `APP_ENV` | `development`, `test`, or `production`; development accepts missing `Origin` headers from API clients |
| `JWT_SECRET_KEY` | Random secret with at least 32 characters; never commit it |
| `JWT_ISSUER` | Access-token issuer; default `vmis-api` |
| `ACCESS_TOKEN_MINUTES` | Access-token lifetime; default 15, allowed 1–60 |
| `REFRESH_TOKEN_DAYS` | Refresh-cookie and session lifetime; default 7, allowed 1–30 |
| `REFRESH_COOKIE_SECURE` | `false` for plain HTTP localhost only; `true` for HTTPS deployments |
| `CORS_ORIGINS` | JSON array of exact allowed frontend origins, for example `["http://localhost:3000","http://127.0.0.1:3000"]` |
| `EMAIL_ENABLED` | Enable SMTP delivery; false keeps email jobs pending while in-app delivery continues |
| `EMAIL_FROM_ADDRESS` | Sender address used for invitations and recovery links |
| `EMAIL_SMTP_HOST` | SMTP server hostname |
| `EMAIL_SMTP_PORT` | SMTP port; use 587 for STARTTLS or 465 for implicit TLS |
| `EMAIL_SMTP_SECURITY` | STARTTLS or TLS, matching the selected port |
| `EMAIL_SMTP_USERNAME` | SMTP account username |
| `EMAIL_SMTP_PASSWORD` | SMTP account/application password; never commit it |
| `REDIS_URL` | Celery broker and notification update hints; local default redis://127.0.0.1:6379/0 |
| `NOTIFICATIONS_WORKER_IN_APP` | true starts managed Celery children with the development API; false uses standalone workers and Beat |
| `FRONTEND_URL` | Frontend origin; account links use its `/set-password` route |
| `ACCOUNT_ACTION_TOKEN_HOURS` | Invitation/recovery link lifetime; default 24, allowed 1–168 |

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

| Variable | Purpose |
| --- | --- |
| `ADMIN_EMAIL` | Initial administrator email |
| `ADMIN_USERNAME` | Initial administrator username (3-100 ASCII letters, digits, `_`, `.`, or `-`) |
| `ADMIN_PASSWORD` | Initial administrator password (12-128 characters) |
| `ADMIN_FIRST_NAME` | Administrator profile first name |
| `ADMIN_LAST_NAME` | Administrator profile last name |

Then run the idempotent seeder and start the API:

```powershell
uv run python -m app.seeders.seed_rbac
uv run uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Use this stable command while testing requests in Bruno. The API verifies its
PostgreSQL connection during startup, so wait for both
`PostgreSQL readiness check succeeded` and `Application startup complete` before
sending requests. Startup fails immediately if PostgreSQL is unavailable instead
of letting the first API request discover the problem.

For active code editing, `--reload` is optional. Be aware that every detected file
change intentionally stops and replaces the worker; a request sent during that
brief restart can fail at the network layer and will not appear in the API access
log:

```powershell
uv run uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

The seeder creates `ADMIN`, `COORDINATOR`, and `VOLUNTEER` system roles and an initial permission catalog. It grants all seeded permissions to `ADMIN`, a focused activity and attendance set to `COORDINATOR`, and self-service permissions to `VOLUNTEER`. If an account already matches both configured admin email and username, the seeder assigns the admin role without changing its password. Conflicting identities stop the seeder for manual resolution. Volunteer registration also requires the seeder because it assigns the `VOLUNTEER` role.

Open `http://localhost:8000/docs` for the interactive API reference. To check the schema version later, run `uv run alembic current`. Apply future migrations with `uv run alembic upgrade head`. Do not use `Base.metadata.create_all()` for application setup.

## API endpoints

| Method | Path | Purpose |
| --- | --- | --- |
| `POST` | `/api/v1/volunteers/register` | Create a volunteer user and profile and assign the seeded `VOLUNTEER` role; returns a standard response envelope |
| `POST` | `/api/v1/auth/login` | Authenticate; return the access token in the response envelope and refresh token in an HttpOnly cookie |
| `POST` | `/api/v1/auth/refresh` | Rotate the refresh cookie and return the new access token in the response envelope |
| `POST` | `/api/v1/auth/logout` | Revoke the refresh session, clear the cookie, and return a standard response envelope |
| `GET` | `/api/v1/auth/me` | Return the active user and effective permission codes in a standard response envelope |
| `GET` | `/api/v1/roles?page=1&page_size=20` | Paginated role list and assigned permissions (`roles.read`) |
| `GET` | `/api/v1/roles/{role_id}` | Retrieve a role and its assigned permissions (`roles.read`) |
| `GET` | `/api/v1/permissions?page=1&page_size=20` | Paginated permission catalog (`permissions.read`) |
| `POST` | `/api/v1/roles` | Create a custom role and assign permission IDs (`roles.create`) |
| `PUT` | `/api/v1/roles/{role_id}` | Update role details and replace assigned permissions (`roles.update`) |
| `PATCH` | `/api/v1/roles/{role_id}/status` | Activate or deactivate a role (`roles.update`) |
| `DELETE` | `/api/v1/roles/{role_id}` | Delete an unassigned custom role (`roles.delete`) |
| `PUT` | `/api/v1/roles/{role_id}/permissions` | Replace a role's permission assignments (`permissions.update`) |
| `GET` | `/api/v1/users` | Paginated user search/filter/sort (`users.read`) |
| `GET` | `/api/v1/users/{user_id}` | Retrieve user profile, roles, and account details (`users.read`) |
| `POST` | `/api/v1/users` | Create a pending account and send an invitation (`users.create`) |
| `PUT` | `/api/v1/users/{user_id}` | Update identity/profile fields and replace the selected role (`users.update`) |
| `POST` | `/api/v1/users/{user_id}/activate` | Activate an account (`users.activate`) |
| `POST` | `/api/v1/users/{user_id}/deactivate` | Deactivate an account (`users.deactivate`) |
| `POST` | `/api/v1/users/{user_id}/resend-invitation` | Replace a pending user's invitation (`users.resend_invitation`) |
| `POST` | `/api/v1/users/{user_id}/recovery-link` | Send an active user a recovery link (`users.send_recovery_link`) |
| `GET/POST` | `/api/v1/volunteer-terms` | Search/list or create volunteer terms (`volunteer_terms.read`/`volunteer_terms.create`) |
| `GET/PUT` | `/api/v1/volunteer-terms/{term_id}` | Retrieve or update a volunteer term (`volunteer_terms.read`/`volunteer_terms.update`) |
| `PATCH` | `/api/v1/volunteer-terms/{term_id}/status` | Activate or deactivate a volunteer term (`volunteer_terms.deactivate`) |
| `DELETE` | `/api/v1/volunteer-terms/{term_id}` | Delete an unused volunteer term (`volunteer_terms.delete`) |
| `GET/POST` | `/api/v1/resource-categories` | Search/list or create resource categories (`resource_categories.read`/`resource_categories.create`) |
| `GET/PUT` | `/api/v1/resource-categories/{category_id}` | Retrieve or update a resource category (`resource_categories.read`/`resource_categories.update`) |
| `PATCH` | `/api/v1/resource-categories/{category_id}/status` | Activate or deactivate a resource category (`resource_categories.deactivate`) |
| `DELETE` | `/api/v1/resource-categories/{category_id}` | Delete an unused resource category (`resource_categories.delete`) |
| `POST` | `/api/v1/auth/set-password` | Consume a one-time invitation/recovery token and set the password |
| `GET` | `/` | Basic API greeting in a standard response envelope |

Admin-created users receive a one-time link through the configured SMTP server. Only a SHA-256 hash
of the random token is stored in `account_action_tokens`; the raw token is sent by
email and is never returned by an API. Creating a user is rolled back if delivery
fails. Resending invalidates outstanding account-action tokens. Invitation tokens
activate pending users when their password is set, while recovery tokens preserve
the current account status. Deactivation preserves user data and revokes active
refresh sessions.

Registration accepts `email`, `username`, `password`, `first_name`, and `last_name`; `middle_name`, `date_of_birth`, `gender`, and `phone` are optional. Passwords must have at least 12 characters. Usernames allow letters, digits, `_`, `.`, and `-`. Email and username are normalized to lowercase. Duplicate email or username returns HTTP 409. Registration does not log the user in; call login next.

Volunteer-term and resource-category names are unique without regard to letter
case. New records are active by default and are retained when deactivated.
Volunteer durations are whole years from 1 through 100. Both list endpoints
support `search`, `is_active`, `sort_by`, `sort_order`, `page`, and `page_size`.

The login and refresh token response is shaped like:

```json
{"success":true,"message":"Login successful","data":{"access_token":"<JWT>","token_type":"bearer","expires_in":900}}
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
$tokens.data.access_token
Invoke-RestMethod "$base/api/v1/auth/me" -Headers @{ Authorization = "Bearer $($tokens.data.access_token)" }
$newTokens = Invoke-RestMethod "$base/api/v1/auth/refresh" -Method Post -Headers $origin -WebSession $webSession
Invoke-RestMethod "$base/api/v1/auth/logout" -Method Post -Headers $origin -WebSession $webSession
```

The registration password in this example is only for local testing. PowerShell variables and command history can expose it; use a test account. If using Swagger UI, complete registration first, then call login. The browser handles the cookie automatically.

## Structure

```text
server/
|-- app/
|   |-- core/config.py         # Validated settings
|   |-- shared/responses.py    # Generic response envelopes and pagination
|   |-- db/                     # SQLAlchemy metadata and async sessions
|   |-- modules/
|   |   |-- users/
|   |   |   |-- models/         # User and profile database models
|   |   |   |-- schemas/        # Registration and response contracts
|   |   |   |-- routers/        # Volunteer HTTP endpoint
|   |   |   |-- repositories/   # User queries
|   |   |   `-- services/       # Registration rules
|   |   |-- roles/              # Role models, APIs, repositories, and services
|   |   |-- permissions/        # Permission models, APIs, repositories, and checks
|   |   |-- resources/          # Volunteer-term and resource-category catalogs
|   |   `-- auth/
|   |       |-- models/         # Refresh-session database model
|   |       |-- schemas/        # Login and token contracts
|   |       |-- routers/        # Auth HTTP endpoints and cookie handling
|   |       |-- repositories/   # Refresh-session queries
|   |       `-- services/       # Login, refresh, logout, and token security
|   `-- main.py                 # App setup and CORS
|-- app/seeders/                # Idempotent RBAC and administrator bootstrap
|-- alembic/                    # Database migrations
|-- alembic.ini
|-- .env.example
|-- pyproject.toml
`-- uv.lock
```

The ERD contains many more entities than this implementation. The user profile's `profile_image_file_id` remains a UUID placeholder; linking it to the new Files table and adding profile workflows is deferred to the relevant domain migration. Email verification is also not implemented; new volunteers are marked `ACTIVE` so they can log in after registration. The RBAC catalog protects role and permission listing and provides reusable permission checks for future endpoints; the other business modules and authorization policies still need implementation.

## Development checks

Run these from `server/`:

```powershell
uv run ruff check app alembic tests
uv run ruff format --check app alembic tests
uv run mypy app
uv run pytest tests
```

Unit tests cover authentication, schema/file validation and the S3 adapter without external storage. Geography and Files API tests use disposable PostgreSQL; never point them at an application database. Real RustFS tests are separate and explicitly opt in with `RUN_STORAGE_INTEGRATION_TESTS=true`.

## Private Files infrastructure

Read [docs/storage.md](docs/storage.md) for architecture, configuration, dedicated
RustFS credentials, bucket/IAM/CORS setup, single and multipart flows, lifecycle,
cleanup and deployment verification. Storage defaults to disabled until configured;
enabled storage requires a private bucket and separate internal/public endpoints.
The new migration is `20261005_0004`, after `20261004_0003`.

Bruno requests are in [vmis-api-docs/files](vmis-api-docs/files/); the collection
[setup guide](vmis-api-docs/README.md) explains the **files local** environment and
binary sample preparation. A separate Files Postman collection is in `postman/`;
the existing Locations collection remains unchanged.

Domains use `FileService` for attachment validation, promotion and authorized
downloads. Onboarding uses it for private consent and application documents.
Malware scanning is an extension point and currently reports `NOT_CONFIGURED`.
## Onboarding backend

Organizations, Volunteer consent, affiliations and coordinator applications are
documented in [docs/onboarding.md](docs/onboarding.md). Apply migration
`20261006_0005`, rerun RBAC seeds and seed organization types before using these APIs.
Native requests live in the existing Bruno collection under **Onboarding**;
Postman requests extend the existing Files collection. Verification email and
workflow notifications use the standalone Google SMTP delivery worker documented in
[docs/email.md](docs/email.md). With EMAIL_ENABLED=true and EMAIL_WORKER_IN_APP=true,
the API runs it in the background. Set EMAIL_WORKER_IN_APP=false to use a separate
worker process. Transactional outbox events and email jobs retain delivery/retry history.
