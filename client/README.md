# VMIS client

The VMIS web application, covering the public site, registration and the role-based dashboard. It is built with Next.js and uses the [VMIS API](../server/README.md).

[Repository overview](../README.md) · [Documentation index](../docs/README.md) · [Client conventions](AGENTS.md)

## Tech stack

| Area | Technologies |
| --- | --- |
| Framework | Next.js 16 (App Router), React 19, TypeScript 5 |
| Interface | Tailwind CSS 4, shadcn/ui on Base UI (`base-nova`), Lucide icons |
| Data and forms | TanStack Query, Zod |
| Charts, calendar and canvas | Recharts, Schedule-X, Konva |
| Testing | Vitest, React Testing Library, MSW, Playwright |
| Quality | ESLint, Prettier |

Versions are set in [package.json](package.json) and locked in [pnpm-lock.yaml](pnpm-lock.yaml).

## Getting started

You need Node.js 22 and pnpm. From `client/`:

```sh
pnpm install --frozen-lockfile
pnpm dev
```

Open http://localhost:3000. Sign-in, registration and the dashboard need the [API running locally](../server/README.md#getting-started).

## Configuration

Copy [.env.example](.env.example) to `.env.local` to change the defaults. These values are compiled into the browser bundle at build time, so they must never contain secrets.

| Variable | Purpose |
| --- | --- |
| `NEXT_PUBLIC_API_BASE_URL` | API origin. Development uses `http://localhost:8000` by default. |
| `NEXT_PUBLIC_SITE_URL` | Canonical HTTPS origin. Set it only for the public production site. |
| `NEXT_PUBLIC_TURNSTILE_SITE_KEY` | Public site key for Cloudflare Turnstile |

The API's `CORS_ORIGINS` must include the client's exact origin.

## Commands

| Command | Purpose |
| --- | --- |
| `pnpm dev` | Start the development server |
| `pnpm build` | Create a production build |
| `pnpm start` | Serve an existing production build |
| `pnpm lint` | Run ESLint |
| `pnpm typecheck` | Check types |
| `pnpm format` | Rewrite TypeScript files with Prettier |
| `pnpm test` | Run unit and integration tests |
| `pnpm test:unit` | Run unit tests |
| `pnpm test:integration` | Run integration tests |
| `pnpm test:watch` | Rerun tests as files change |
| `pnpm test:coverage` | Measure coverage for authentication and the API transport |
| `pnpm test:e2e` | Run Playwright browser tests |

## Project structure

```text
client/
├── app/            Routes, layouts, metadata and global styles
├── components/     Shared components
│   └── ui/         shadcn/Base UI primitives
├── features/       Feature modules: API, hooks, schemas, components and pages
├── hooks/          Shared React hooks
├── lib/            Shared helpers
│   └── api/        HTTP transport, session refresh and response types
├── public/         Static assets
├── scripts/        Standalone verification scripts
└── tests/          Integration tests, browser tests and shared test setup
```

Routes stay thin and compose pages from `features/<feature>/`. Unit tests sit beside the code they cover.

### Feature guides

| Area | Guides |
| --- | --- |
| Dashboard | [Dashboard](features/dashboard/README.md) · [Management pages](features/management/README.md) · [Categories and frameworks](features/catalog-management/README.md) |
| People | [Account](features/account/README.md) · [Registration](features/registration/README.md) · [Portfolios](features/portfolios/README.md) · [Skills and achievements](features/portfolio-records/README.md) · [Memberships](features/organization-memberships/README.md) |
| Content | [Announcements](features/announcements/README.md) · [Notifications](features/notifications/README.md) · [Resource Library](features/resources/README.md) · [Badges](features/badges/README.md) |
| Geography | [Locations](features/locations/README.md) · [Dzongkhag map data](features/dzongkhags/data/README.md) |
| Assistant | [Vimo](features/assistant/README.md) |

## Working with the API

- Use `authenticatedApiRequest` for private requests. It adds the access token and refreshes the session when needed.
- The access token stays in memory and the refresh token is an HttpOnly cookie. Do not store either one in local storage.
- Uploads go directly to object storage through presigned URLs. Never send VMIS credentials to a storage host.
- `Can` and `PermissionGate` control what the interface shows. The API makes the actual access decision.

See the [architecture guide](../docs/ARCHITECTURE.md) and [API conventions](../docs/API.md).

## Interface components

Add missing primitives with the shadcn CLI:

```sh
pnpm exec shadcn add <component>
```

Use the design tokens in [app/globals.css](app/globals.css). Layout, form and accessibility conventions are in [AGENTS.md](AGENTS.md).

## Testing

Unit and integration tests use synthetic data and need no running API. Browser tests start the client and API themselves, but need a disposable PostgreSQL database.

- [Test conventions](tests/README.md)
- [Integration tests](tests/integration/README.md)
- [Browser test setup](tests/e2e/README.md)

## Deployment

The client deploys to Vercel with [vercel.json](vercel.json). Follow the [frontend deployment steps](../docs/DEPLOYMENT.md#2-deploy-the-frontend-in-vercel).

## Troubleshooting

| Problem | What to check |
| --- | --- |
| The session is lost on refresh | Use `localhost` for both the client and the API, and check `CORS_ORIGINS`. |
| Requests fail in development | Confirm the API is ready at http://localhost:8000/health/ready. |
| A frozen install fails | `package.json` and `pnpm-lock.yaml` disagree. Run `pnpm install` and commit the lockfile if the change is intended. |
