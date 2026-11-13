# Testimonials

Testimonials are authenticated records submitted by Volunteers, Cluster Coordinators
and Dzongkhag Coordinators about their Y-VIA experiences and lessons learned.

## Data and status

`testimonials` stores the submitter from the bearer identity, title, optional related
activity, experience description, lessons learned, current status and moderation
metadata. New submissions are always `PENDING`.

`testimonial_status_events` retains status changes for review history. Supported
statuses are `PENDING`, `PUBLISHED`, `REJECTED`, `UNPUBLISHED` and `WITHDRAWN`.

Title (1–200 characters), experience and lessons learned (each 1–10,000
characters) remain required after trimming. Related activity is optional, up to
200 characters; blank values become null. No schema migration is needed for
the landing-page connection.

Publishing makes the experience description, current author display name and
current role label public. Email, user identity, lessons learned, related activity
and moderation history are not returned by the public API. The submission form
explains this before submission. Administrators should check the experience for
private information before publishing it.

## Dashboard

Volunteers, Cluster Coordinators and Dzongkhag Coordinators can open **My
Testimonials** from the sidebar at `/dashboard/testimonials/mine`.
The page lists their own submissions with search, filters, pagination and detail
links. **Submit testimonial** opens the existing catalog editor composition;
it uses a 900px editor and the list uses the catalog's 1500px shell. Its shared
character counters, required markers, field descriptions and Cancel/Back actions
follow the catalog forms. The primary action is in the initial empty state or
the populated/filtered toolbar, without duplicate buttons. A failed submission
retains the editor draft; a successful one returns to the unfiltered list.
The participant detail view
does not show moderation actions. The existing Admin review page remains at
`/dashboard/testimonials`.

Both personal and admin lists support search, status and a dedicated Related
activity filter. Activity matching is case-insensitive and only checks the
related-activity field; `%`, `_` and backslashes match literal characters rather
than SQL wildcards. Blank activity filters are ignored. Search and activity
inputs are limited to 200 characters and debounced before querying.

The admin list also supports active participant role, inclusive submission dates
and date ordering. Search includes full author names and literal `%`/`_`.
Date controls represent Bhutan calendar days (`+06:00`). Invalid/reversed date
ranges return 422. Filter changes reset pagination. **Clear filters** resets
search, activity, status, role, dates, sorting and page, and remains available
through the existing filtered-empty-state action when there are no matches.

Admins can publish pending, rejected or unpublished records; reject pending or
unpublished records; and unpublish published records. A published record must be
unpublished before rejection. Repeating a decision returns 409 without adding a
history event. The first publication time is retained on republishing.
Publish is the primary review action; reject/unpublish are under **Other actions**.

### Author withdrawal

On their own detail page, authors with `testimonials.withdraw_own` can choose
**Withdraw testimonial** from any non-withdrawn status. The shared shadcn
confirmation explains that the submission and review history remain retained.
Confirmed withdrawal sets `WITHDRAWN`, records the author and timestamp, and
removes a published story from the public feed. It remains visible in the
personal/admin lists and their Withdrawn status filter.

Ownership and permission checks run server-side. Withdrawal and moderation lock
the same testimonial row, so an administrator cannot publish, reject or unpublish
a withdrawn record. Repeated withdrawal returns 409 without another history event.
Authors can submit a new testimonial; there is no restoration or permanent
deletion operation. Existing public browsers refresh on focus or within the
normal 30-second polling interval.

Apply migration `20261106_0085` before using withdrawal. It expands the three
status constraints and grants the new owner permission to existing ADMIN,
VOLUNTEER, CLUSTER_COORDINATOR and DZONGKHAG_COORDINATOR roles. The RBAC seeder
includes the same defaults for fresh installations; custom roles need an explicit
grant. Reload the session after migration to refresh permissions. Downgrade is
refused if withdrawal records or history exist, preserving the author's decision.

### Individual deletion

Authors with `testimonials.delete_own` can use **Other actions → Delete
testimonial** on their own detail page, including withdrawn submissions. The
shared confirmation explains retained administrator access. Confirmed deletion
returns to My Testimonials and removes the record from all personal list/filter
results, personal detail access and public feeds. Withdraw continues to retain a
visible personal record; Delete removes it from the individual's workspace.

Deletion sets `deleted_at` and `deleted_by_user_id`, retains the original status,
content and status history, and atomically writes a `testimonial_deleted` audit
entry without story/contact content. The private API includes `deleted_at`;
administrators can still inspect the record, shown as Deleted with its deletion
time and previous status. Deleted records cannot be moderated or withdrawn.
Deletion uses the same row lock as publication and withdrawal. Retries return
204 without changing metadata or duplicating audit entries; another user's record
returns 404 even when the caller holds `testimonials.delete_own`.

Apply migration `20261106_0086` before using deletion. It adds retained deletion
metadata and grants the new owner permission to existing ADMIN, VOLUNTEER,
CLUSTER_COORDINATOR and DZONGKHAG_COORDINATOR roles. The RBAC seeder includes
these defaults; custom roles need an explicit grant. Refresh the signed-in session
after migration. Downgrade refuses to discard retained deletion metadata. This is
retained deletion; permanent erasure and restoration are not implemented.

On development, merge revision `20261113_0092` joins the testimonial migrations
with the assistant and feedback histories. Fresh databases and upgrades from
`20261113_0091` and `20261106_0086` were verified on disposable PostgreSQL;
this does not establish that an application database has been upgraded.

The publication workflow is:

1. A participant submits from `/dashboard/testimonials/mine`; the record starts
   as `PENDING` and is absent from the public feed.
2. An admin with `testimonials.read_all` opens `/dashboard/testimonials` and
   reviews the full submission, including the private lessons-learned field.
3. **Publish** selects the story for the landing page. The detail page explains
   which fields become public and offers **View landing page** after publishing.
4. **Other actions → Unpublish** removes the story from the public feed while
   retaining the submission and its review history. Rejected stories also stay
   private. The owner can see the current decision and its publication effect.

Lists, details and the public section refresh every 30 seconds while visible,
and refresh on window focus/reconnection even if their caches are still fresh.
This keeps separate participant, reviewer and public sessions current without
requiring page reloads. A 409 moderation conflict reloads testimonial queries
so the reviewer sees the server's current decision. Failed actions never set an
optimistic approval/publication state.

The homepage's **Voices of Y-VIA** section (`/#testimonials`, after the YDF
section) now uses TanStack Query and the existing scrolling cards to show the
ten most recently published eligible stories, ordered by the latest publication
decision (falling back to the original publication timestamp for legacy rows).
Republishing an older story returns it to the first page while retaining its
original publication date and history. It polls every 30 seconds,
refreshes on focus/reconnection and is invalidated by moderation in the same
browser. It shows loading, empty and retry states instead of sample quotations.
Authors without photographs use initials; unrelated profile images are not used.

With reduced motion enabled, the existing testimonial cards form a static,
responsive grid. Every fetched story appears once and the section grows with
its content, rather than clipping stories inside a stopped scrolling track.

## Field research (5 November 2026)

The following comparison uses the products' own documentation:

- [Testimonial.to: extra information](https://testimonial.to/guide/articles/collect-extra-information-from-users)
  documents a required name and configurable extra fields. A configurable
  extra field named "title" is not evidence that every testimonial needs a heading.
- [Testimonial.to: question prompts](https://testimonial.to/guide/articles/guide-your-users-through-questions)
  supports prompts that guide the text/video response, rather than prescribing
  a universal lessons-learned field.
- [Senja: questions and pages](https://support.senja.io/how-to-set-up-questions-and-pages-in-senja-form-rlui9)
  keeps a primary question for website content and allows additional questions
  to be hidden/deleted. Visible questions are required in that product; this
  is not evidence that all testimonial fields should be optional.
- [Trustpilot: write a review](https://help.trustpilot.com/s/article/Be-the-first-to-review-a-business?language=en_US)
  includes review text, a title and an experience date. This illustrates a
  review-specific format, rather than a universal testimonial schema.

VMIS recommendations inferred from those patterns and the current workflow:

| Field | Actual VMIS use | Recommendation |
| --- | --- | --- |
| Experience | Public testimonial body after admin publication | Required; the core story must not be empty |
| Title | Dashboard heading and review/search metadata | Optional short heading |
| Related activity | Optional context and a dedicated private-list filter | Keep optional; some stories span multiple activities |
| Lessons learned | Private reflection for the admin, absent from the public feed | Optional reflection unless programme policy requires it |

The submitter's name and role already come from the account, so the form does
not need duplicate author/contact inputs. Field requirements remain Title,
Experience and Lessons learned required until the user revises their earlier
explicit choice. Related activity remains optional. Research recommendations
are not an assertion of a new Y-VIA programme rule.

The sidebar requires `testimonials.read_own`, and submission additionally requires
`testimonials.create_own`. Migration `20261012_0029` grants these permissions to
the three participant roles. Sign in again after applying it to refresh access.

Browser verification uses `node scripts/verify-testimonials.cjs` from `client/`
against a running frontend. It uses isolated API fixtures, local Chrome and
Playwright from the ignored `server/tmp/testimonials-browser/node_modules/`
directory (or `PLAYWRIGHT_MODULE`; with installed client dependencies, set it to
`@playwright/test`). It verifies participant submissions, failure
recovery, filtering, details, mobile layout, permission denial and Admin actions;
it does not verify live database persistence. Screenshots are saved in the same
ignored test directory.

## API

Anonymous endpoint:

- `GET /api/v1/public/testimonials` — bounded pagination (maximum page size 100),
  descending latest-publication-decision/ID ordering, `Cache-Control: no-store`.
  Each item contains only `id`, `quote`, `name`, `role`. Only `PUBLISHED`
  records with a publication timestamp and an active, undeleted author qualify.

Participant endpoints:

- `GET /api/v1/testimonials`
- `POST /api/v1/testimonials`
- `GET /api/v1/testimonials/{testimonial_id}`
- `DELETE /api/v1/testimonials/{testimonial_id}` — requires
  `testimonials.delete_own` and current ownership; returns 204 with no body.
  Retained deleted records are omitted from owner/public reads, while admin reads
  retain access and include `deleted_at`.
- `POST /api/v1/testimonials/{testimonial_id}/withdraw` — requires
  `testimonials.withdraw_own` and current ownership; returns the retained record
  with status `WITHDRAWN`. Non-owners receive 404; missing permission receives
  403; repeated withdrawal receives 409.

Both private list endpoints accept optional `related_activity` (maximum 200
characters) alongside search/status. Filtering personal submissions always
retains ownership restrictions. Public testimonials have no activity filter.

Admin endpoints:

- `GET /api/v1/admin/testimonials`
- `GET /api/v1/admin/testimonials/{testimonial_id}`
- `POST /api/v1/admin/testimonials/{testimonial_id}/publish`
- `POST /api/v1/admin/testimonials/{testimonial_id}/reject`
- `POST /api/v1/admin/testimonials/{testimonial_id}/unpublish`

The submitter ID is never accepted from request bodies. Admin moderation requires
the matching `testimonials.*` permission seeded only to `ADMIN` by default.

## Automated verification

From `client/`:

```sh
pnpm test:unit features/testimonials
pnpm test:integration tests/integration/testimonials
pnpm typecheck
```

The unit tests cover filter serialization, Bhutan date boundaries and available
review actions. Integration tests use real pages, hooks, query caches and HTTP
transport with MSW boundaries: required fields, retained drafts on failure,
submission/list refresh, moderation failure, view-only access, filtering/page
reset, public rendering, publication/unpublication and retry. HTML-like story
content is rendered as text.

From `server/`, with a local disposable `TEST_DATABASE_URL` as described in
[the test guide](../../docs/TESTING.md):

```sh
uv run python -m tests.support.migrate
uv run pytest tests/unit/testimonials tests/integration/testimonials -q --cov=app.modules.testimonials
```

Database integration keeps real authentication/permission dependencies and checks
ownership, forged fields, validation limits, active authors, public field
allowlisting, search/role/status/date filters, pagination, status conflicts and
the submit → publish → unpublish → reject → republish history. Tests must never
target the application database or enable real email delivery.

### Verification on 5 November 2026

- All 344 client unit/integration tests passed using `pnpm test --maxWorkers=2`.
  The unrestricted worker run hit timeouts; limiting concurrency resolved them
  without changes to other features.
- All 905 backend unit tests passed. The testimonial unit/database run passed
  37 tests with 95% module coverage (100% of its service rules), against a fresh
  local database migrated to `20261103_0084` and removed afterward.
- Client TypeScript, scoped ESLint/Prettier, backend scoped Ruff/mypy and the
  production client build passed. The build needed network access for existing
  Google Fonts; it passed when that access was available.
- Headless Chrome with a separate disposable API/database and synthetic accounts
  verified real login, submission, admin date filtering, publication, anonymous
  landing display, unpublication and owner status refresh. Desktop and 390px
  mobile form/list/detail checks passed without uncaught browser errors.
- The existing fixture browser script passed for Volunteer, Cluster Coordinator,
  Dzongkhag Coordinator, permission denial and admin moderation. Its entry URL and
  unpublish locator now follow the current testimonial pages.

No application records were created, moderated or deleted for verification;
provider delivery stayed disabled in test processes. The local development API
was restarted with its existing provider settings to load the new public route.

Activity-filter follow-up on the same date: 16 focused client tests and 38 backend
testimonial tests passed, with 96% backend module coverage. Coverage includes
partial/case-insensitive activity matching, literal wildcard characters,
ownership isolation, combined filters, pagination resets and clearing both
populated and empty results. Client type/lint/format checks and backend
Ruff/mypy passed. Chrome verified activity filtering and Clear filters against
real API/database responses using disposable data, plus the existing workflow
and 390px layout checks.

The workflow follow-up adds role-specific publication guidance, the public-page
link, cross-session refresh and conflict recovery. Its focused client suite has
22 passing tests. Chrome verified an already-open admin list receiving a new
submission, real publication/unpublication and owner/public status updates on
visibility changes without reloading, with disposable synthetic data. All 39
testimonial backend unit/database tests pass with 96% module coverage. The added
republishing regression fills the ten-story landing page, republishes an older
story and checks that it returns first without losing its original publication
date. Type, lint and formatting checks passed for the changed feature paths.

The design/research follow-up reuses the catalog list/editor pattern and shared
shadcn controls, and renders an unclipped static grid for reduced-motion users.
Its 24 focused client tests and all 356 client regression tests passed. Browser
checks passed for all participant roles, admin publication, mobile editor/list/
detail layouts and every published story appearing once in reduced-motion mode.
The production client build, TypeScript and scoped lint/format checks also passed.
The source comparison and proposed field requirements are recorded above;
current requirements still follow the user's earlier explicit choice.
