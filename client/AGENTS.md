<!-- BEGIN:nextjs-agent-rules -->

# This is NOT the Next.js you know

This version has breaking changes — APIs, conventions, and file structure may all differ from your training data. Read the relevant guide in `node_modules/next/dist/docs/` before writing any code. Heed deprecation notices.
<!-- END:nextjs-agent-rules -->

# VMIS frontend conventions

Read the [root instructions](../AGENTS.md) and this scoped guide before client edits. Preserve the generated Next.js block above. Framework-specific APIs must be checked against the installed documentation it identifies.

## Structure and UI

- Next.js App Router routes/layouts live in `app/`; compose feature pages instead of embedding transport/business logic in route files.
- Keep domain APIs, query keys/hooks, schemas/types, components and pages under `features/<feature>/`. Shared primitives are in `components/ui/`; composition in `components/`; transport in `lib/api/`.
- Always use shadcn/Base UI components for controls. If a required component is missing, add it with `pnpm exec shadcn add <component>` from `client/` and use it. Configuration is `components.json` (`base-nova`); do not prescribe Radix `asChild` APIs.
- Use Base Nova's default control heights and radius tokens. Select an existing `size` variant instead of adding page-specific height or corner-radius classes; preserve the structural seams and inner sizing of compound controls.
- Base UI links use `render={<Link ... />}` with `nativeButton={false}` and appropriate navigation semantics. Selects need `items`/labels so UUIDs are not displayed as raw values.
- Preserve design tokens in `app/globals.css`, responsive layouts and reduced-motion handling. The app currently forces light theme even though dark tokens exist.
- Application page titles use `components/page-title.tsx`: `text-xl` (20px), `font-semibold` (600) and `tracking-tight`. Its 20px icon is centered against the first 28px text line. Keep layout classes on the component; do not override its typography or icon sizing. Public marketing heroes retain their display typography.
- Standard dashboard page headings include a relevant decorative icon and a short description beneath the title. Use `PageTitle`'s `icon` prop for new headings; reuse existing descriptive text or useful record metadata.
- List pages place search and filters on the left and page actions on the right of the same toolbar, below the title. Use `components/list-toolbar.tsx` or the shared `FilterBar`; keep primary actions last and preserve right alignment when controls wrap.
- Page empty states use `components/empty-state.tsx` with the shadcn Empty primitives: a decorative icon, short title, helpful description and relevant action. Use `ListEmptyState` for initial/filtered list states; hide empty table chrome, gate create actions by permission and preserve loading/error states.
- Forms use controlled local state/native FormData and Zod or domain validation. React Hook Form is not the current architecture; SWR is installed but not the active request pattern.
- Preserve accessible labels, keyboard/IME input, focus, loading/error/retry/empty states and draft recovery. Full-page management editors and domain document controls already exist.

## Data and authentication

- Ordinary private API calls use `lib/api/authenticated-request.ts`; public calls use the shared HTTP transport.
- Keep access tokens only in memory; refresh cookies are backend-managed HttpOnly. Do not add localStorage token persistence.
- AuthGate protects dashboard sessions; `Can`/`PermissionGate` use backend permission codes. UI visibility is not backend authorization.
- Follow TanStack Query patterns, abort signals, bounded server pagination and relevant invalidation. Include account identity in new private query keys.
- Older users/RBAC/audit/location keys are not uniformly account-scoped, and logout does not clear every cache family. See the status snapshot; do not claim otherwise or silently broaden a task to refactor them.
- Older small reference lists collect pages for selectors/local display; newer operational/catalog tables use server pagination. Preserve intentional differences and avoid full-country/full-population downloads.
- Registration has an owner-aware request/reconciliation wrapper; inspect it before replacing it with the generic transport.
- Mutation failures retain values/reasons. Workflow/status changes are server-confirmed; do not invent optimistic approval or eligibility.

## Files, streams and domain boundaries

- Presigned storage PUTs deliberately bypass API auth/cookies; use signed headers, safe URLs and existing completion/abort logic. Do not attach VMIS bearer tokens to storage hosts.
- Client MIME/size validation is convenience only. Server file/domain authorization is authoritative. Never insert uploaded SVG or model output as raw HTML.
- Bearer SSE uses a direct streaming fetch with credentials omitted; REST inbox state remains authoritative.
- Location selectors/tree use configured country types, parent rules, paging, ancestry and lazy expansion. Registration's Bhutan-specific flow is a deliberate separate consumer.
- Keep terminal location rows free of redundant expand/empty-child UI.
- Public map statistics use aggregate VMIS network endpoints; public coordinator/resources content is static. Do not replace empty API data with fictional records.
- Vimo is a scripted preview with memory-only drafts and metadata-only attachments. An animated character is not proof of a connected agent.

## Commands from client/

```sh
pnpm install --frozen-lockfile
pnpm dev
pnpm typecheck
pnpm exec eslint <changed-files>
pnpm exec prettier --check <changed-files>
pnpm build
```

`pnpm format` rewrites TS/TSX. Colocate `*.unit.test.ts(x)` with their feature; place `*.integration.test.ts(x)` in `tests/integration/`. Use `pnpm test:unit`, `pnpm test:integration`, or `pnpm test:coverage`; shared setup is in `tests/`. Auth integration tests use real components/hooks/transport with MSW. Playwright discovers `tests/e2e/**/*.spec.ts` via `pnpm test:e2e`; E2E currently has scaffolding only. See [test conventions](tests/README.md), [E2E prerequisites](tests/e2e/README.md), and [TESTING.md](../docs/TESTING.md). Legacy verification scripts retain separate fixture/live requirements; some depend on ignored local Playwright files and Windows Chrome.

## Read next

[Architecture](../docs/ARCHITECTURE.md) | [Codebase map](../docs/CODEBASE_MAP.md) | [API](../docs/API.md) | [Feature status](../docs/PROJECT_STATUS.md). Reuse relevant feature READMEs rather than copying entire implementations into context.
