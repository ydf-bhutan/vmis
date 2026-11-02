<!-- BEGIN:nextjs-agent-rules -->

# This is NOT the Next.js you know

This version has breaking changes — APIs, conventions, and file structure may all differ from your training data. Read the relevant guide in `node_modules/next/dist/docs/` before writing any code. Heed deprecation notices.
<!-- END:nextjs-agent-rules -->

# VMIS frontend conventions

Read the [root instructions](../AGENTS.md) and this scoped guide before client edits. Preserve the generated Next.js block above. Framework-specific APIs must be checked against the installed documentation it identifies.

## Structure and UI

- Next.js App Router routes/layouts live in `app/`; compose feature pages instead of embedding transport/business logic in route files.
- Keep domain APIs, query keys/hooks, schemas/types, components and pages under `features/<feature>/`. Shared primitives are in `components/ui/`; composition in `components/`; transport in `lib/api/`.
- Always use standard shadcn/Base UI components whenever available, including accordions, dialogs, tabs, tables and form controls. Reuse `components/ui/`; if a component is missing, install it with `pnpm exec shadcn add <component>` from `client/` and use it instead of building a custom equivalent. Configuration is `components.json` (`base-nova`); do not prescribe Radix `asChild` APIs.
- Apply shared interaction and styling changes in the relevant `components/ui/` component so consumers stay consistent. Accordion triggers must not underline on hover; preserve their keyboard, focus and expanded-state behavior.
- All status indicators use `components/ui/status-badge.tsx`, built on the standard shadcn outline Badge with neutral theme tokens. Keep domain labels, but do not add dots, status-specific colors, icons or geometry overrides. Use ordinary Badge for categories, roles and other non-status tags.
- Use Base Nova's default control heights and radius tokens. Select an existing `size` variant instead of adding page-specific height or corner-radius classes; preserve the structural seams and inner sizing of compound controls.
- Use the shared shadcn tabs with their default intrinsic tab-list width. Add full-width or other tab sizing overrides only when explicitly requested.
- Base UI links use `render={<Link ... />}` with `nativeButton={false}` and appropriate navigation semantics. Selects need `items`/labels so UUIDs are not displayed as raw values.
- Preserve design tokens in `app/globals.css`, responsive layouts and reduced-motion handling. The app currently forces light theme even though dark tokens exist.
- Application page titles use `components/page-title.tsx`: `text-xl` (20px), `font-semibold` (600) and `tracking-tight`. Its 20px icon is centered against the first 28px text line. Keep layout classes on the component; do not override its typography or icon sizing. Public marketing heroes retain their display typography.
- Standard dashboard page headings include a relevant decorative icon and a short description beneath the title. Use `PageTitle`'s `icon` prop for new headings; reuse existing descriptive text or useful record metadata.
- Always use the pages under **Categories & Frameworks** as the design reference for dashboard tables, lists, add, edit and detail pages. Reuse their shared shadcn components, bordered tables, compact row action menus, toolbar placement and pagination; preserve domain permissions, behavior and recovery states.
- Match catalog widths and spacing: list/table pages use the existing `max-w-[1500px]` shell with `p-5 sm:p-7 lg:p-8`; add/edit/detail pages use the narrower `max-w-[900px]` layout and flat `CatalogEditorSection` composition, without an outer form card. Keep table overflow inside its container on narrow screens. Use a different layout only when explicitly requested.
- Do not nest bordered cards or decorative containers inside another card/container. Use one surface per section, with spacing, headings or separators for internal grouping; render detail fields without their own border/background when already inside a section surface.
- Prefer content-driven page height and normal page scrolling. Avoid fixed-height detail columns or independent scroll panels unless explicitly requested. Show each fact once: profile disclosures should add details rather than repeat identity, contact or status information already visible in the summary.
- List pages place search and filters on the left and page actions on the right of the same toolbar, below the title. Use `components/list-toolbar.tsx` or the shared `FilterBar`; keep primary actions last and preserve right alignment when controls wrap.
- Do not add standalone record-count labels such as "1 memberships" or "12 records" beside list filters or beneath headings. Keep result totals in the existing table pagination instead.
- Page empty states use `components/empty-state.tsx` with the shadcn Empty primitives: a decorative icon, short title, helpful description and relevant action. Use `ListEmptyState` for initial/filtered list states; hide empty table chrome, gate create actions by permission and preserve loading/error states.
- Apply the empty-state action pattern across all relevant dashboard pages, including personal workspaces and operational lists. When an empty state includes the page's primary action (Add, Create, Join or Apply), show it only inside the empty state and hide its duplicate in the toolbar. Keep search, filters and unrelated toolbar actions available. Restore the toolbar action for populated lists and loading/error states; filtered empty states that offer Clear filters keep the primary action in the toolbar.
- Forms use controlled local state/native FormData and Zod or domain validation. React Hook Form is not the current architecture; SWR is installed but not the active request pattern.
- Preserve accessible labels, keyboard/IME input, focus, loading/error/retry/empty states and draft recovery. Full-page management editors and domain document controls already exist.
- Design frontend flows from the user's perspective: use familiar task-focused labels, make the next action easy to find, and keep instructions brief and useful. Prefer labels such as "Consent form" over technical or ambiguous wording such as "Signed document". Keep implementation details out of UI copy unless they help the user make a decision.
- Always use inclusive **Organization / Institution** (singular) and **Organizations / Institutions** (plural) wording in user-facing copy whenever the concept is mentioned, even if the request says only “organization.” Apply this to headings, labels, buttons, helper text, errors, empty states, filters, navigation and public copy; retain the pair in compound terms such as “organization / institution request.” Do not change API paths, permissions, stored contracts or internal identifiers for this wording rule.
- For review and approval surfaces, make the usual next step the single prominent action. Put less common or destructive alternatives in a shadcn `DropdownMenu` labeled "Other actions" so the choices remain easy to find without competing visually. Keep each option permission-gated, preserve confirmation and required-reason flows, and show a concise read-only message when no decision is available.

## Data and authentication

- Ordinary private API calls use `lib/api/authenticated-request.ts`; public calls use the shared HTTP transport.
- Keep access tokens only in memory; refresh cookies are backend-managed HttpOnly. Do not add localStorage token persistence.
- AuthGate protects dashboard sessions; `Can`/`PermissionGate` use backend permission codes. UI visibility is not backend authorization.
- Follow TanStack Query patterns, abort signals, bounded server pagination and relevant invalidation. Include account identity in new private query keys.
- Older users/RBAC/audit/location keys are not uniformly account-scoped. Login/logout cancel and clear all query caches; include account identity in new private keys rather than relying on cache clearing alone.
- Older small reference lists collect pages for selectors/local display; newer operational/catalog tables use server pagination. Preserve intentional differences and avoid full-country/full-population downloads.
- Registration has an owner-aware request/reconciliation wrapper; inspect it before replacing it with the generic transport.
- Mutation failures retain values/reasons. Workflow/status changes are server-confirmed; do not invent optimistic approval or eligibility.

## Files, streams and domain boundaries

- Presigned storage PUTs deliberately bypass API auth/cookies; use signed headers, safe URLs and existing completion/abort logic. Do not attach VMIS bearer tokens to storage hosts.
- Client MIME/size validation is convenience only. Server file/domain authorization is authoritative. Never insert uploaded SVG or model output as raw HTML.
- Bearer SSE uses a direct streaming fetch with credentials omitted; REST inbox state remains authoritative.
- Location selectors/tree use configured country types, parent rules, paging, ancestry and lazy expansion. Registration's Bhutan-specific flow is a deliberate separate consumer.
- Keep terminal location rows free of redundant expand/empty-child UI.
- Public map statistics use aggregate VMIS network endpoints. Public resources use `/api/v1/public/resources` and require explicit public visibility plus Active status; public coordinator profiles remain static. Do not replace empty API data with fictional records.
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
