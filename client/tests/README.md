# Client test conventions

Keep unit tests beside the feature/component/lib being exercised. Centralize integration and browser tests under `tests/`:

```text
client/
  features/.../*.unit.test.ts(x)
  lib/.../*.unit.test.ts(x)
  components/.../*.unit.test.ts(x)
  tests/
    integration/       # Feature folders containing *.integration.test.ts(x)
    e2e/               # Playwright *.spec.ts journeys
    mocks/server.ts    # Shared MSW server
    render.tsx         # Query providers
    setup.ts           # Vitest lifecycle and DOM setup
```

Vitest projects select unit and integration suites independently. See [integration conventions](integration/README.md) and [E2E prerequisites](e2e/README.md).

- Unit: isolate an auth form, gate, API function, or helper by mocking its immediate dependencies. Keep the actual shadcn/Base UI controls when testing components.
- Integration: use `renderWithProviders` from `@/tests/render` and `server.use(...)` from `@/tests/mocks/server`, with handlers imported from `msw/http`. Exercise the actual query hooks and HTTP transport. Each render owns a fresh QueryClient. Add shared factories/handlers only as they become useful.
- `tests/setup.ts` installs DOM assertions, rejects unhandled HTTP requests, restores browser state, and clears in-memory auth credentials. Only explicit synthetic HTTP handlers should run; never depend on developer API services.
- Prefer accessible roles/labels and user-event interactions. Do not assert Tailwind classes or mock all child controls. Layout/focus/browser navigation and async Server Components belong in Playwright.

`pnpm test:unit`, `pnpm test:integration`, `pnpm test:coverage`, and `pnpm test:e2e` select the respective suites. `pnpm test:watch` watches both Vitest projects. Auth integration tests exercise forms, queries and transport with synthetic HTTP responses; see the [scenario inventory](integration/auth/README.md). E2E covers recovery navigation, guest redirects and opt-in synthetic login/refresh persistence; see the E2E prerequisites before running it. Coverage currently targets auth and the authenticated transport; it is not whole-client coverage and has no artificial global threshold.
