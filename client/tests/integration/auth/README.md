# Auth integration tests

Run from `client/`:

```sh
pnpm test:integration
pnpm test:integration tests/integration/auth/session.integration.test.tsx
pnpm test:coverage
```

The suites render real components with shadcn/Base UI controls, TanStack Query hooks, auth APIs and the shared HTTP transport. Only Next.js navigation is stubbed; MSW handles synthetic HTTP responses. Call-through fetch spies observe options without replacing transport. Each render uses a fresh QueryClient, and shared setup resets handlers, in-memory credentials and browser state.

| Suite                                  | Scenarios                                                                                                                                                                              |
| -------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `login.integration.test.tsx`           | Successful login, credential forwarding, memory-only tokens, prior identity eviction, failed login/retry and pending submission                                                        |
| `session.integration.test.tsx`         | Session restoration, expired bearer retry, concurrent refresh deduplication, invalid refresh/retry rejection, service recovery, auth/guest gates and logout cleanup on success/failure |
| `set-password.integration.test.tsx`    | URL credential removal, request payload, successful setup and invalid-link recovery                                                                                                    |
| `change-password.integration.test.tsx` | Current/new password forwarding, successful cache/token cleanup and redirect, incorrect-password/lockout responses and confirmation validation                                         |

The HTTP fixtures model API envelopes but do not execute FastAPI. Real cookies, browser navigation and cross-origin policies require Playwright against an isolated deployment; those E2E scenarios are not implemented here.
