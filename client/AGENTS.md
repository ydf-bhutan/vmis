<!-- BEGIN:nextjs-agent-rules -->

## This is NOT the Next.js you know

This version has breaking changes — APIs, conventions, and file structure may all differ from your training data. Read the relevant guide in `node_modules/next/dist/docs/` (resolved from this file's directory; in monorepos the `next` package may not be visible from the repo root) before writing any code. Heed deprecation notices.

This block is written and re-added by `next dev` — verify at `node_modules/next/dist/server/lib/generate-agent-files.js`. Removing it from a diff only re-creates the uncommitted change; committing it with your work keeps the tree clean.

<!-- END:nextjs-agent-rules -->

# VMIS frontend conventions

Follow [root instructions](../AGENTS.md). Preserve the generated Next.js block above; consult its installed docs for framework APIs.

## Structure and UI

- Thin App Router pages compose `features/<feature>/` pages. Keep domain APIs/hooks/query keys/schemas/components there; shared composition in `components/`, primitives in `components/ui/`, transport in `lib/api/`.
- Use standard shadcn/Base UI components, including tables, tabs, dialogs, accordions and form controls. Reuse `components/ui/`; install missing primitives with `pnpm exec shadcn add <component>`. Keep `base-nova` conventions: links use `render={<Link ... />}` and `nativeButton={false}`, not Radix `asChild`. Selects need labels/items rather than raw UUIDs.
- Make shared styling changes in shared components. Use default height/radius/size variants and intrinsic tab-list width unless requested otherwise. Accordion triggers must not underline on hover.
- Status indicators use the neutral outlined `StatusBadge`; no status colors, dots, icons or geometry overrides. Ordinary badges remain available for categories/roles.
- Use `PageTitle` without typography/icon overrides: 20px semibold title and 20px icon aligned to the first line. Dashboard headings include a relevant decorative icon and short useful description; public heroes retain display typography.
- **Categories & Frameworks** is the default table/list/editor reference. Lists use `max-w-[1500px]` and `p-5 sm:p-7 lg:p-8`; add/edit/detail pages use centered `max-w-[900px]` and flat `CatalogEditorSection`, without an outer form card. Contain table overflow on narrow screens.
- Use one section surface; group fields with spacing/headings/separators, without nested bordered cards. Prefer normal page scrolling; avoid fixed-height/independently scrolling detail panels. Show each fact once.
- Toolbars use `ListToolbar` or `FilterBar`. Put search or the main selector in `primaryControl`, filters in the toolbar body and supporting commands in `secondaryActions`. Keep the primary action visible in `actions` (`action` on `FilterBar`). Narrow containers group filters and secondary actions under one disclosure. Keep record totals in pagination, not separate labels.
- Number cards use `StatCards` (`components/stat-cards.tsx`): at most four, what needs action first, and only numbers that help someone decide what to do. Cards are plain numbers: do not make them buttons, link them to a filter or highlight one. On a list page the filter menu offers the same choice with the same label, and the number equals that list (same scope, ignoring search and other filters). Keep the cards when every number is 0. Patterns follow the kind of card: `part` on numbers (built in), `corner` on a card that asks for an action, `spaced` on one that names a person or record, none elsewhere.
- Use the shared bulk selection and confirmation components for page-scoped operations. Match each action to its permission and eligible records, hide selection controls on pages without eligible rows, call the existing domain API for each target, and retain failed records for retry.
- Empty states use shared `EmptyState`/`ListEmptyState`: icon, short title, useful copy and permission-gated action. Hide empty table chrome. When the primary action appears inside an initial empty state, hide its toolbar duplicate; restore it for populated/loading/error states. Filtered empty states offer Clear filters and retain the toolbar primary action.
- A single non-destructive action executes directly. Use a dropdown for multiple/destructive choices, keeping labels readable. Review surfaces emphasize the usual next step; other choices use a shadcn dropdown labeled "Other actions". Preserve permissions, confirmations and required reasons.
- Forms use controlled state/native FormData and Zod/domain validation. Preserve keyboard/IME, labels, focus, loading/error/retry and resumable drafts. Use familiar task labels and concise copy; follow root Organization / Institution wording.
- Pages in the Settings group use `components/settings.tsx`: `SettingsPage`, one `SettingsSection` card per topic, and a described row per setting (`SettingSwitch`, `SettingSelect`, `SettingOptions`, or `SettingRow` around another control). Say in plain words what each setting does, and pass `disabled` to every control; a disabled fieldset does not stop a switch. Split long pages with `SettingsTabs` and `SettingsTab` around one form, and size rows with container breakpoints (`@lg:`), not `sm:`.
- Edit and settings forms end with `FormActions` and `useFormChanges`: a save dock appears at the bottom of the screen once something changed. Pass `contentBelow` when more content follows the form, and give the page `pb-24`. Editors without a form element pass `onSave`. Use one dock per page; other forms there use `UnsavedChangesGuard`. Add forms pass their ordinary buttons as its children. Multi-step and autosaving forms keep their own buttons. Buttons that navigate away or close an editor call `confirmLeave`.
- Preserve `app/globals.css` tokens, responsive behavior and reduced motion. Dashboard pages support light/dark and user text sizes (`features/appearance`): use color tokens and rem sizes, or put `light` on a surface that must stay light. Public and sign-in pages are always light.
- Vimo opens beside dashboard pages and takes part of their width. `sm:` to `2xl:` and `max-*:` then follow the width of the page instead of the window (`@custom-variant` in `app/globals.css`), so use them as usual. Plain `@media` rules and `vw` do not follow: use `var(--page-width, 100vw)` for elements fixed over the page. A `responsive` table shows cards beside Vimo when its columns do not fit. Look at new pages at 1280px with Vimo open.

## Data and boundaries

- Ordinary private requests use `lib/api/authenticated-request.ts`; public requests use shared HTTP transport. Registration has an owner-aware reconciliation wrapper: inspect before replacing it.
- Use TanStack Query, abort signals, bounded server pagination, account-scoped private keys and relevant invalidation. Preserve auth cache clearing; do not download entire populations for selectors.
- `AuthGate`, `Can` and `PermissionGate` are presentation/session controls; backend authorization remains authoritative. Workflow changes are server-confirmed; failed mutations retain input/reasons.
- Presigned PUTs bypass API cookies/auth; never attach VMIS tokens to storage hosts. Reuse completion/abort logic. Client MIME/size checks are convenience only; never insert uploaded SVG/model output as raw HTML.
- Bearer SSE uses streaming fetch with credentials omitted; REST inbox state is authoritative.
- Geography is Bhutan only, with no country field, and uses configured parent rules, bounded paging and lazy expansion. Registration has its own location fields; terminal rows need no redundant expansion controls.
- Public network statistics and resources use existing APIs. Resource visibility must be public and Active. The public coordinator directory uses reviewed profiles backed by live assignments. Never substitute fictional records for empty API results. Vimo tools read only through permission-checked domain services, and Vimo changes run only from the owner's confirmation of a server-stored offer; add tools and changes in `server/app/modules/assistant/` rather than in the client.

## Commands and checks (client/)

Use `pnpm install --frozen-lockfile`, `pnpm dev`, `pnpm typecheck`, targeted `pnpm exec eslint <files>` / `pnpm exec prettier --check <files>`, and `pnpm build` as appropriate. `pnpm format` rewrites TS/TSX.

Unit tests are colocated `*.unit.test.ts(x)`; integration tests live in `tests/integration/` and use MSW with real consumers. Commands: `pnpm test:unit`, `pnpm test:integration`, `pnpm test:coverage`. Browser tests/scripts have separate fixture/live requirements: read [test conventions](tests/README.md) or [E2E prerequisites](tests/e2e/README.md) before running them.
