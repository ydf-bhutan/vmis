# Local development/home-page integration

## Git result and safety

The integration merges local `feature/home-page` into local `development` with a
normal two-parent merge, preserving both histories. It was resolved and validated
in `D:/College/SEM07/Capstone/vmis-integration-20261007` before fast-forwarding the
main worktree's `development` branch. No fetch, push, reset, rebase or history rewrite
was used.

- Original development: `bd67c08c9a46a7d889e9e1c56215c79010dca4da`.
- Original feature: `ebe82bd58358c18006ce7fffccff15d25c029097`.
- Feature tree: `f4cf9cd8fff6946a5500aca3e656cf70dd4b9031`.
- Common ancestor: `8c45fd7e1b3012109bc7bb24c0739211a1df4e30`.
- Local backup: `backup/development-before-home-page-20261007`.
- Integration branch: `integration/home-page-development-20261007`.
- Final main-worktree branch: `development`; tracked worktree clean after finalization.

The feature branch's commit and tree were checked unchanged. Existing `.env` files,
`.locations-test.env`, `.tmp-design-review/` and `.tmp-design-tools/` were preserved.
The location test environment's SHA256 remains
`3E358C13B3EFF25C7004C2A6F92F42EB1F72A8BC273CDB9F6F84DFDA8980FCB4`.
Previously untracked test/design artifacts become ignored under the merged ignore
rules; they are not deleted or committed.

## Major conflict resolutions

There were 21 textual conflicts, plus semantic conflicts that Git did not identify.

| Area | Integrated result |
| --- | --- |
| Public pages and dashboard | Preserve feature public/registration pages and development dashboard shell/modules. |
| Providers and shared shadcn controls | Keep React Query, theme, dashboard toast notifications, public smooth scrolling and searchable Select. Smooth scrolling excludes the dashboard. |
| User/profile models | One user/profile definition, CID uniqueness, invitation full names, registration split names, address, qualification and normalized geography. |
| Permission schemas and seeding | Preserve dashboard categories/CRUD permissions and feature module/activation metadata and scoped onboarding roles. Legacy COORDINATOR remains a distinct role. |
| Startup and DB sessions | Register all models, reuse the bounded/pre-ping engine pool, retain database readiness, storage cleanup and the optional in-app email worker. |
| Configuration/dependencies | Retain both branches' dependencies and use one email configuration/transport, with legacy SMTP environment aliases. Preserve PUT in CORS for dashboard APIs. |
| API collections | Preserve Postman and native Bruno collections, remove credential literals from Login, fix current-user URL and document queue semantics and lookup adapters. |

The landing testimonials also had a pre-existing hydration mismatch: Framer
Motion's browser motion preference inserted a pause control absent during SSR.
A shared `useSyncExternalStore` preference hook now gives SSR and hydration the
same initial tree, then observes the browser preference.

## Backend and shared contracts

- Keep dashboard users, account invitations/recovery, roles/permissions, resource
  categories and volunteer-term APIs alongside all registration/onboarding APIs.
- Use the feature locations/organizations models as the authoritative catalogs.
  The dashboard lookup module is an adapter, with no competing geography models.
- Keep public `GET /api/v1/organizations` paginated. The authenticated dashboard
  name-only adapter is `GET /api/v1/lookups/organizations`; existing country,
  Dzongkhag, Gewog and village adapters use canonical location records.
- Dashboard profile responses derive current geography, organization membership
  and volunteer-term labels in one query per page. Name filters use those same
  relationships. Legacy text is only a fallback for unresolved historical data.
- Dashboard writes resolve country/location names to FK records, volunteer terms
  to their catalog, and organizations to the existing membership model. Ambiguous
  organization names return 422. A declared affiliation remains pending review.
- Keep every marital-status choice from both branches. Storage uses feature-style
  text; dashboard DTOs retain uppercase enum codes. Qualification and label limits
  accommodate canonical registration/catalog sizes.
- Full-name-only invited profiles can be read and completed through registration.
  Dashboard edits synchronize split names when they fit; long names remain intact.
- Dzongkhag dashboard access requires an active role and live area assignment.
  Reads/writes stay within that area; coordinators cannot manage administrators or
  assign privileged/coordinator roles. VOLUNTEER/APPLICANT invitations are allowed.
  Existing role grants are retained, but a role alone does not confer approval scope.
- Private account/user/RBAC responses use no-store cache headers.

The dashboard organization-type screens now operate on the registration catalog.
They retain their layout, use server-side CRUD/activation, and deactivate records
instead of deleting registration references. The optional **Import browser records**
action copies previously saved demo types into that catalog without clearing the
original localStorage data. The old competing browser CRUD implementation is retired.
Other existing demo modules (GNH pillars, SDGs, focus areas and audit-log presentation)
remain as implemented by development; this merge does not invent missing backend
event, attendance, volunteer-hour or reporting modules.

## Database and migration review

The final Alembic head is **`20261007_0012`**, merging the original development
`20261005_0011` and feature `20261006_0007` heads. All original revision identities
and branch ancestry remain. Shared historical operations are guarded because
either branch may already have created country/organization tables or profile
columns; a head-only merge would fail before reconciliation could run.

- Preserve legacy country/organization UUIDs when importing minimal dashboard
  catalogs; map countries against the reviewed ISO dataset. Unknown country names
  stop the migration transaction with an actionable error rather than discard data.
- Import Dzongkhag/Gewog/village records into canonical location types and parent
  relationships, reusing existing equivalent nodes and retaining UUIDs where possible.
- Keep legacy tables as recovery archives; routes and ORM models do not read them.
  Alembic excludes only these archive tables from autogeneration.
- Backfill profile country/location FKs, existing organization declarations into
  pending memberships, and volunteer-term references into volunteer profiles.
- Add restrictive country/term foreign keys and indexes on country, profile
  location and volunteer-term references. Keep CID uniqueness and existing role-name
  uniqueness, distinguishing the legacy coordinator label from the approved role.
- Retain existing file ownership, consent/application documents, restrictive
  references, scoped coordinator associations and transactional audit/outbox writes.

Validation recreated each **original branch schema from its pinned Git commit**,
inserted representative user/profile data, then upgraded with the integrated code.
This validates branch schema compatibility; it is not a claim that the configured
application database or all of its records were migrated. New local databases use
the `vmis_merge_validation_` prefix. No configured application DB was upgraded.

The reconciliation downgrade/re-upgrade was tested for all three starting schemas.
It reverses integration-owned DDL while retaining imported records and archives.
An arbitrary downgrade through the older branch histories is not certified;
reconciliation is data-aware and should run online against PostgreSQL.

## Email and account setup

All email delivery uses the feature's durable PostgreSQL queue, async worker and
Gmail SMTP transport. The synchronous dashboard SMTP sender is removed. API
responses now say **queued**, and SMTP failures are retried outside the account
transaction. The API can run the worker in-process with EMAIL_WORKER_IN_APP=true.

The ACCOUNT_ACTION template queues only a token UUID, derives the delivery token,
checks owner/status/expiry/use before sending and suppresses stale jobs. Existing
random-token links remain consumable through the existing hashed-token validator.
Neither raw invitation tokens nor SMTP credentials are persisted in email context.

Neither branch included the `/set-password` page used by dashboard email links.
The added shadcn form handles password confirmation, backend token errors and
successful setup, clears the token from browser history, and sets no-referrer.
See [email setup](email.md) for canonical EMAIL_* settings and fallback aliases.

## Verification

| Check | Result |
| --- | --- |
| Backend suite with disposable PostgreSQL | 289 passed, 1 skipped (live object storage); Bruno checks enabled. |
| Migration matrix | Fresh DB, original development schema and original feature schema: upgrade, data preservation and reconciliation downgrade/re-upgrade all pass. |
| Alembic heads/check | One head; no new upgrade operations detected against canonical ORM metadata. |
| SQLAlchemy/OpenAPI | Models configure; 151 OpenAPI paths include dashboard, auth and registration endpoints. |
| Backend lint/typecheck | Ruff passes; mypy passes across 240 app source files. |
| Client dependencies | pnpm frozen lockfile installation succeeds with both branches' packages. |
| Frontend | Typecheck, full ESLint and production build pass; 32 pages generated. |
| Registration browser flows | Five pass: volunteer, existing volunteer to coordinator, cluster with upload recovery, Dzongkhag and missing-organization proposal. |
| Public/dashboard browser check | 29 visits pass, refresh-cookie login survives reload, dashboard-created organization type appears in public registration, no uncaught page errors. |
| Responsive check | Landing page has no document overflow at 320, 768 and 1440 pixels; registration browser checks cover 360 pixels. |
| Bruno/Postman | 104 onboarding requests convert with matching Postman count; all 247 native HTTP requests parse with scalar documentation; actual Bruno request scripts pass against the test API. |
| Git | Conflict markers resolved; diff whitespace check passes; feature commit/tree and original test environment preserved. |

Commands used include `uv sync`, `uv run pytest -q --tb=short`,
`uv run ruff check app alembic tests`, `uv run mypy app`,
`uv run alembic heads`, `uv run alembic check`, `pnpm install --frozen-lockfile`,
`pnpm typecheck`, `pnpm lint`, `pnpm build`,
`node scripts/verify-registration.cjs`, `node scripts/verify-merge.cjs` and
`node scripts/validate_onboarding_bruno.cjs`.

Reproduce the migration matrix with:

```powershell
cd server
uv run python scripts/validate_merge_migrations.py --source-env .env
```

This provisions new local validation databases and leaves existing databases alone.
It writes an ignored `.merge-test.env` for test connections. Set TEST_DATABASE_URL
from that file and seed the reviewed Bhutan locations before running integration
tests. Browser tests require the explicitly isolated validation API and local
Playwright/Bruno dependencies; their helper endpoints are not part of the main API.

## Remaining operational steps and limitations

- The configured application DB is untouched. Before running the merged API against
  it, run `uv run alembic upgrade head`, then the RBAC, Bhutan location and organization
  type seeders described in the existing setup docs. Configure EMAIL_* and storage
  as needed; existing secrets were not rewritten.
- Real Gmail delivery and live object-storage integration were not exercised.
  Validation used fake/injected transports and private-storage simulations.
- Test framework emits two existing Starlette/httpx/AnyIO deprecation warnings.
- Older browser demo types are preserved in localStorage; import is an explicit
  dashboard action. Unresolved legacy profile labels remain available as fallback
  until corrected to canonical catalog records.
- Validation artifacts and the isolated worktree/backup branch are retained locally
  for inspection. Nothing was pushed remotely and `feature/home-page` remains intact.
