# VMIS — Volunteer Management Information System

VMIS is a web application being developed for the Bhutan Youth Development Fund (YDF) and Young Volunteers in Action (Y-VIA). Its intended scope includes discovering volunteer opportunities, recording participation and verified service, and building volunteer portfolios.

The project is in early development. The client has a public landing page and login UI. The server implements volunteer registration and authentication. Opportunity management, attendance, and portfolios are not yet implemented.

## Repository structure

```text
vmis/
|-- client/              # Next.js frontend, components, and local assets
|-- server/              # FastAPI backend and Python dependencies
|-- .github/workflows/   # CI configuration
`-- README.md
```

| Application | Stack | Documentation |
| --- | --- | --- |
| Client | Next.js 16, React 19, TypeScript, Tailwind CSS 4, shadcn/ui | [Client README](client/README.md) |
| Server | Python 3.12+, FastAPI, Uvicorn | [Server README](server/README.md) |

## Local setup

Install Git, Node.js 22, pnpm, Python 3.12 or newer, uv, and PostgreSQL. Use pnpm for the client and uv for the server to respect the existing lockfiles. First create a local PostgreSQL role and database using the [server database instructions](server/README.md#local-database-setup). Run the applications in separate terminals.

### Client

```sh
cd client
pnpm install --frozen-lockfile
pnpm dev
```

Open http://localhost:3000.

### Server

```powershell
cd server
Copy-Item .env.example .env
uv sync --locked
uv run alembic upgrade head
uv run uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Before running the migration, set `DATABASE_URL` and `JWT_SECRET_KEY` in `server/.env` as described in the [server environment guide](server/README.md#environment-and-dependencies). Open http://localhost:8000/docs for interactive API documentation.

The stable command above is recommended while exercising APIs in Bruno. Use
`--reload` only while actively editing; requests can fail while Uvicorn replaces
the worker after a file change.

The root endpoint returns:

```json
{ "message": "Hello from VMIS API" }
```

The client UI is not yet connected to the backend. The server needs PostgreSQL and its environment variables to start.

## Development checks

Run client checks from `client/`:

```sh
pnpm lint
pnpm typecheck
pnpm build
```

The server includes Ruff, mypy, pytest, and pytest-asyncio as development dependencies. See the [server development guide](server/README.md#development-checks) for commands and current test coverage status.

## Implementation status

| Area | Current state |
| --- | --- |
| Public website | Responsive hero carousel, navigation, and footer using local images |
| API | Volunteer registration, login, refresh, logout, current user, and generated API documentation |
| Client/server integration | CORS configured; client UI has not been connected to the API |
| Volunteer workflows | Registration implemented; opportunities, attendance, and portfolios planned |
| Persistence and integrations | PostgreSQL user, profile, role, and auth-session models and migration implemented |
| Automation | Client workflow present; server workflow is empty |

The client CI workflow currently uses `npm ci` and references `client/package-lock.json`, but the repository contains `client/pnpm-lock.yaml`. The workflow needs to be aligned with pnpm before it can reliably install dependencies.

## Contributing

1. Read the README for the application you are changing and applicable `AGENTS.md` instructions.
2. Use the existing shadcn/ui setup for frontend components.
3. Keep changes focused, update relevant documentation, and run applicable checks.
4. Commit lockfile updates with dependency changes. Keep credentials and local environment files out of version control.

The repository does not currently contain a license file.
