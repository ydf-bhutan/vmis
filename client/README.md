# VMIS Client

The public frontend for the Volunteer Management Information System (VMIS), supporting YDF and Y-VIA's volunteer platform in Bhutan.

[Repository overview](../README.md) · [Backend documentation](../server/README.md)

## Current functionality

- Public landing page at `/` with a four-image, viewport-height hero carousel.
- Automatic slide progression, previous/next controls, pause/play, and reduced-motion handling.
- Responsive navigation and footer with YDF branding.
- Login page integrated with the FastAPI login endpoint.
- In-memory access-token handling with backend-managed HttpOnly refresh cookies.
- Backend-derived permissions on the authenticated current-user response.
- Reusable permission checks for individual controls and protected route layouts.
- TanStack Query setup for shared request state, login mutations, and current-user queries.
- Dashboard session gate that refreshes the session and redirects unauthenticated users to login.
- Reusable shadcn/ui button and theme-provider setup.

The copy describes the intended platform. The dashboard content is still UI scaffolding. Opportunity browsing, attendance, and portfolios are not implemented. Some navigation anchors point to planned landing-page sections.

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

Open http://localhost:3000. No environment file or running backend is required for the current page.

To use the login flow, copy `.env.example` to `.env.local`, set `NEXT_PUBLIC_API_BASE_URL` to the API origin, and run the FastAPI server. For local development, the default is `http://localhost:8000`.

## Commands

Run these from `client/`:

| Command          | Purpose                                        |
| ---------------- | ---------------------------------------------- |
| `pnpm dev`       | Start the development server                   |
| `pnpm build`     | Create a production build                      |
| `pnpm start`     | Serve an existing production build             |
| `pnpm lint`      | Run ESLint                                     |
| `pnpm typecheck` | Run TypeScript without emitting files          |
| `pnpm format`    | Rewrite TypeScript and TSX files with Prettier |

For local production verification, run `pnpm build` followed by `pnpm start`. No automated frontend test suite is configured yet.

## Project structure

```text
client/
|-- app/
|   |-- layout.tsx          # Metadata, fonts, and app-wide providers
|   |-- providers.tsx       # Request-scoped SSR and stable browser QueryClient
|   |-- dashboard/layout.tsx # Session gate for dashboard routes
|   |-- page.tsx            # Landing-page composition
|   `-- globals.css         # Global styles, tokens, and animations
|-- components/
|   |-- ui/                 # Shared shadcn/ui primitives
|   |-- header.tsx          # Shared public navigation
|   |-- footer.tsx          # Shared public footer
|   `-- theme-provider.tsx  # Shared theme provider
|-- features/
|   |-- auth/               # Login, logout, session gate, auth API and hooks
|   |-- users/              # Current-user API, query hook, and user types
|   |-- permissions/        # Permission types, checks, Can, and PermissionGate
|   |-- dashboard/          # Dashboard-only sidebar and navigation
|   `-- landing/            # Landing-page sections
|-- lib/api/http.ts         # Shared fetch transport and API error type
|-- hooks/                  # Shared hooks
|-- assets/                 # Imported images, including hero-banner/
|-- public/                 # Public assets, including the YDF logo
|-- lib/utils.ts            # Shared class-name utility
|-- components.json         # shadcn/ui configuration and aliases
|-- next.config.ts
`-- package.json
```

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

Feature API and query code should use the shared `apiRequest` transport. It sends credentials for the refresh cookie, disables HTTP caching for API responses, and converts unsuccessful responses to `ApiError`. TanStack Query retries transient/server failures a limited number of times and does not retry ordinary 4xx responses or mutations.

Successful backend payload types live in `lib/api/types.ts`: `ApiResponse<T>` matches `{ success, message, data }`, and `PaginatedApiResponse<T>` matches `{ success, message, data: T[], meta }` including the backend's page counts and navigation flags. The current-user endpoint includes effective permission codes. Use `Can` for conditional UI and `PermissionGate` in a route layout or around protected content; set `mode="any"` when any listed permission is sufficient. Frontend checks control presentation only: protected API operations must continue to enforce permissions on the server.

## Troubleshooting and CI

- **Font download failures:** `app/layout.tsx` uses `next/font/google` for Inter and Geist Mono. Development or builds may need network access to download these fonts.
- **Links do not open a feature:** many anchors represent planned sections or workflows; those destinations are not implemented yet.
- **Frozen install fails:** check that `package.json` and `pnpm-lock.yaml` agree. After intentional dependency changes, update and commit the lockfile.
- **CI install fails:** [client-ci.yml](../.github/workflows/client-ci.yml) expects an npm lockfile and runs `npm ci`. The project uses pnpm; the workflow still needs to be updated accordingly.
