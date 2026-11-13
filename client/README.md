# VMIS Client

The public frontend for the Volunteer Management Information System (VMIS), supporting YDF and Y-VIA's volunteer platform in Bhutan.

[Repository overview](../README.md) · [Backend documentation](../server/README.md)

## Current functionality

- Responsive public landing/about/coordinator/gallery/resources pages using supplied local content; district map statistics are explicitly mock.
- Integrated login/refresh/logout, guest onboarding, backend-derived permissions and dashboard session gate.
- Multi-step volunteer/applicant/coordinator registration, email verification, profile/affiliation/consent/application APIs and private uploads.
- Administrative users/RBAC, organizations/proposals/appointments, memberships/consents, scoped volunteer directory and audit access.
- Geography, reference/framework catalogs and recognition-rule configuration with actual API consumers.
- Own profile/security/avatar and in-app notifications/preferences/SSE.
- Vimo assistant preview with scripted samples, metadata-only attachments and memory-only drafts.

The dashboard overview and several menu destinations remain placeholders. Event management, attendance, verified hours, versioned certificate templates, organizer-triggered signed certificate records, and public certificate verification are implemented in the current checkout. The PDF itself does not yet carry a PAdES/X.509 signature. Recognition rule configuration alone is not an award engine; public static data is not a live programme API. See the [status snapshot](../docs/PROJECT_STATUS.md) and [feature inventory](../docs/FEATURES.md).

## Technology

| Tool              | Version / role                                      |
| ----------------- | --------------------------------------------------- |
| Next.js           | 16.2.6, App Router                                  |
| React / React DOM | 19.2.4                                              |
| TypeScript        | 5                                                   |
| Tailwind CSS      | 4                                                   |
| shadcn/ui         | Base UI components, `base-nova` style               |
| TanStack Query    | Query caching, API request lifecycle, and mutations |
| Lucide React      | Icons                                               |
| next-themes       | Theme provider                                      |
| ESLint / Prettier | Linting and formatting                              |

Dependency declarations are in [package.json](package.json); resolved versions are recorded in [pnpm-lock.yaml](pnpm-lock.yaml).

## Getting started

Use Node.js 22 and pnpm. From the repository root:

```sh
cd client
pnpm install --frozen-lockfile
pnpm dev
```

Open http://localhost:3000. Static public content can render without a backend, but authenticated workflows and registration catalogs require the configured FastAPI/PostgreSQL service. Document uploads additionally require private storage; mail delivery needs the appropriate worker/broker/SMTP configuration.

Configure NEXT_PUBLIC_API_BASE_URL using `.env.example` and your local environment file without overwriting existing configuration. It is the API origin, embedded at build time, and must contain no secrets. Development defaults to localhost:8000; authenticated workflows require the backend.

## Commands

Run these from `client/`:

| Command                 | Purpose                                                |
| ----------------------- | ------------------------------------------------------ |
| `pnpm dev`              | Start the development server                           |
| `pnpm build`            | Create a production build                              |
| `pnpm start`            | Serve an existing production build                     |
| `pnpm lint`             | Run ESLint                                             |
| `pnpm typecheck`        | Run TypeScript without emitting files                  |
| `pnpm format`           | Rewrite TypeScript and TSX files with Prettier         |
| `pnpm test:unit`        | Run colocated unit tests, currently covering auth      |
| `pnpm test:watch`       | Watch the Vitest unit and integration projects         |
| `pnpm test:coverage`    | Run Vitest with scoped auth/transport coverage         |
| `pnpm test:integration` | Run auth feature integration tests with MSW            |
| `pnpm test:e2e`         | Select Playwright journeys; currently scaffolding only |

For local production verification, run `pnpm build` followed by `pnpm start`.

## Running tests

After `pnpm install --frozen-lockfile`, run from `client/`:

```sh
pnpm test:unit
pnpm test:unit features/auth/components/login-form.unit.test.tsx
pnpm test:integration
pnpm test:watch
pnpm test:coverage
```

Unit tests use Vitest, React Testing Library and synthetic dependencies; no running backend is required. Colocate `*.unit.test.ts(x)` with the relevant feature. Place `*.integration.test.ts(x)` under `tests/integration/`, grouped by feature. Coverage reports are written to `coverage/` (open `coverage/index.html`); the scope currently covers auth and the authenticated request wrapper, not the entire application.

Shared setup, query providers and strict MSW interception are documented in [tests/README.md](tests/README.md). [Auth integration scenarios](tests/integration/auth/README.md) cover real forms, query hooks and transport with synthetic HTTP responses; no backend is required. Playwright discovers only `tests/e2e/**/*.spec.ts`; follow [tests/e2e/README.md](tests/e2e/README.md) for browser installation, a production build, and an isolated HTTPS backend before running `pnpm test:e2e`. E2E currently contains scaffolding only, so selecting that empty suite fails rather than reporting passed tests. Existing verification scripts under `scripts/` retain their own fixture/live requirements. See [TESTING.md](../docs/TESTING.md) for CI and known validation limits.

## Project structure

- `app/`: thin App Router pages/layouts, providers, metadata and global tokens.
- `components/`: shared composition; `components/ui/`: installed shadcn/Base UI primitives.
- `features/`: feature APIs/types/schemas/hooks/components/pages, including administrative, registration, public and Vimo families.
- `lib/api/`: transport, authenticated refresh/retry and response types.
- `tests/`: shared Vitest setup, query providers and MSW helpers; `tests/integration/`: feature integration suites; `tests/e2e/`: Playwright journeys and prerequisites. Unit tests stay beside their source.
- `hooks/`, `assets/`, `public/`, `scripts/`: shared hooks, supplied/imported/static assets and validation entry points.

Use the [codebase map](../docs/CODEBASE_MAP.md) and relevant existing feature README before changing a subsystem.

## UI development

Use shadcn/ui components for frontend work. The project is already configured; add components from this directory with the installed CLI:

```sh
pnpm exec shadcn add input
```

Import components through the configured `@/` alias:

```tsx
import { Button } from "@/components/ui/button"
```

Keep shared UI in `components/` and feature-specific components, API functions, hooks, and types inside `features/<feature>/`. Routes and layouts stay in `app/`; they compose feature components rather than owning API logic. Keep the API transport in `lib/api/`. Follow the existing design tokens in `app/globals.css`. Read [AGENTS.md](AGENTS.md) and the installed Next.js guides it references before changing framework-dependent code.

## Configuration and integration

`NEXT_PUBLIC_API_BASE_URL` is the public FastAPI origin, for example `https://api.example.com`. It is embedded into the browser bundle at build time and must not contain credentials or secrets. Configure the backend `CORS_ORIGINS` to include the exact frontend origin and keep `REFRESH_COOKIE_SECURE=true` in HTTPS deployments. The access token stays in JavaScript memory only; the refresh token is an HttpOnly cookie managed by the API. Do not persist access tokens in local storage or TanStack Query persistence.

Ordinary private feature APIs should use `authenticatedApiRequest`, built on the shared `apiRequest` transport. It sends credentials for the refresh cookie, disables HTTP caching for API responses, and converts unsuccessful responses to `ApiError`. Global TanStack Query defaults retry network/server failures a limited number of times and disable mutation retries. Feature overrides differ: management excludes selected 4xx statuses rather than every 4xx response. Inspect the relevant query options before assuming retry behaviour. Newer private keys include account identity; older families are not uniform. Presigned storage PUT and bearer SSE intentionally use separate transports; inspect [architecture](../docs/ARCHITECTURE.md) before replacing them.

Successful backend payload types live in `lib/api/types.ts`: `ApiResponse<T>` matches `{ success, message, data }`, and `PaginatedApiResponse<T>` matches `{ success, message, data: T[], meta }` including the backend's page counts and navigation flags. The current-user endpoint includes effective permission codes. Use `Can` for conditional UI and `PermissionGate` in a route layout or around protected content; set `mode="any"` when any listed permission is sufficient. Frontend checks control presentation only: protected API operations must continue to enforce permissions on the server.

## Troubleshooting and CI

- **Font download failures:** `app/layout.tsx` uses `next/font/google` for Inter and Geist Mono. Development or builds may need network access to download these fonts.
- **Links do not open a feature:** many anchors represent planned sections or workflows; those destinations are not implemented yet.
- **Frozen install fails:** check that `package.json` and `pnpm-lock.yaml` agree. After intentional dependency changes, update and commit the lockfile.
- **CI install fails:** [client-ci.yml](../.github/workflows/client-ci.yml) expects an npm lockfile and runs `npm ci`. The project uses pnpm; the workflow still needs alignment. It also targets develop/main rather than the current development convention. No CI files were changed in this documentation review.
