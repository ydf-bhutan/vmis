# Verified skills and achievements

## User journey

Volunteers and coordinators manage submissions at **My Skills & Achievements**
(`/dashboard/my-skills-achievements`). Skills come from the active administrator
Skills catalog under Categories & Frameworks. Each submission requires a private
PDF certificate or supporting document, up to 10 MiB. Achievements also require a
category and title. Issuer, date and description are optional for both skills and
achievements. A skill's displayed
title comes from the catalog, never from an owner-supplied claim name.

My profile and authorized staff portfolio views show **approved entries and entries published when verification is not required**. The latter are explicitly marked as not reviewed; pending, returned, rejected and withdrawn entries stay off the profile.
The profile links to the workspace for adding evidence and following feedback.
Experience editing cannot add skills. The old free-text skills input
is rejected by the API, and the former JSON skills column is removed by migration
`20261102_0064`. This development migration does not endorse or migrate old claims.

## Review and routing

The Reviews & Requests sidebar contains **Skills & Achievements** at
`/dashboard/skills-achievements-review`. Review pages show the evidence on the
left and identity, submission details, feedback and history on the right. They
reuse the shared private PDF preview and shadcn confirmation/accordion components.
Approve is the prominent action; Request changes and Reject are under Other actions.
Both require meaningful, sanitized review feedback. Reviewers cannot edit evidence.

```mermaid
stateDiagram-v2
    [*] --> PENDING: Submit evidence when verification is required
    [*] --> PUBLISHED: Submit when verification is not required
    PUBLISHED --> WITHDRAWN: Owner removes from profile
    REVISION_REQUIRED --> PUBLISHED: Resubmit when verification is disabled
    REJECTED --> PUBLISHED: Resubmit when verification is disabled
    PENDING --> APPROVED: Approve
    PENDING --> REVISION_REQUIRED: Request changes + reason
    PENDING --> REJECTED: Reject + reason
    REVISION_REQUIRED --> PENDING: Update and resubmit
    REJECTED --> PENDING: Update and resubmit
    PENDING --> WITHDRAWN: Owner withdraws
    REVISION_REQUIRED --> WITHDRAWN: Owner withdraws
    REJECTED --> WITHDRAWN: Owner withdraws
    APPROVED --> WITHDRAWN: Owner removes from profile
```

Volunteer review uses current primary ACTIVE affiliation and live cluster
assignments, or the existing administrative-area hierarchy through current
affiliation/current address. Both the applicable coordinator role and live
assignment are required. Administrators with national read/review grants can act
without a coordinator. When verification is required, coordinator applicants and current coordinator role holders' own submissions require
national review, including users who also hold Volunteer access. No reviewer can
approve or reject their own submission, including administrators.

Submission notifications prefer eligible primary-organization cluster coordinators,
then eligible area coordinators, then national administrators. Coordinator owners
route directly to national reviewers. Queue access remains available to national
reviewers regardless of notification destination. Notifications use the existing
transactional workflow outbox, inbox and email dispatcher. Delivery rechecks current
state and scope. Ending an assignment removes queue/detail/document access.

## Categories and limits

**Achievement Categories** under Categories & Frameworks manages names, descriptions,
availability and per-user entry limits from 1 to 20. Initial categories are
Leadership, Community service, Academic & learning, Sports, Arts & culture, and
Innovation & technology, each with a limit of three. These are configurable defaults,
not externally mandated programme policy.

PENDING, REVISION_REQUIRED, APPROVED and PUBLISHED entries consume a category slot. REJECTED
and WITHDRAWN entries do not. Resubmission reacquires capacity if needed. Owners
cannot change a submission's skill or category during resubmission. Deactivated
categories/skills cannot receive submissions or resubmissions; approved entries
remain visible. Referenced catalog records cannot be deleted through their RESTRICT
foreign keys. Category removal uses deactivation. A limit cannot be reduced below
any member's current counted entries.

## Persistence and security

`portfolio_records` references its owner, exactly one skill/category and the private
evidence file. A partial unique index prevents multiple open/approved/published claims for
one skill per owner. `portfolio_record_actions` retains each evidence file reference,
content snapshot, actor, decision and feedback. Visible skill names in the legacy
read projection are computed through a view-only relationship to approved/published records;
there is no independently editable skills cache.

Owner-row locking serializes quota checks and competing decisions. Category locks
coordinate limit changes. Version checks reject stale mutations. A per-owner request
UUID makes identical creation retries idempotent and rejects a different payload
reusing the same key. All state, history, audit and outbox writes commit together.

`PORTFOLIO_EVIDENCE` uses FileService's existing upload completion, byte validation,
READY/ownership checks and same-transaction promotion. Every document URL authorizes
the exact current attachment through owner/current reviewer scope. Preview is allowed
only for the existing allowlisted MIME types; this purpose accepts PDF only. Presigned
URLs stay short-lived. History preserves prior evidence references. Upload integrity
validation does not establish the certificate issuer's authenticity; human review
provides the programme decision. The existing scanner configuration is unchanged.

Permissions are `portfolio_records.read_all`, `review_all`, `read_scoped`,
`review_scoped`, plus `achievement_categories.manage`. The migration and idempotent
RBAC seeder grant national/category permissions to ADMIN and scoped review permissions
to CLUSTER_COORDINATOR and DZONGKHAG_COORDINATOR. Custom roles require explicit grants.
Owner reads/writes require `portfolio_records.manage_own`, assigned as *Add their own skills and
achievements* (every built-in role except ADMIN has it by default), and verified email
for submission changes. UI gates never replace service authorization.

## API and verification

Owner list/create/detail live under `/api/v1/me/portfolio-records`; resubmit uses
`PUT /{id}/resubmit`, withdrawal uses `POST /{id}/withdraw`, and scoped preview uses
`GET /{id}/document-url?preview=true`. Staff list/detail/document routes live under
`/api/v1/portfolio-records`; `POST /{id}/decision` accepts version, action and optional
approval/required return/rejection feedback. Catalog options are owner-authenticated
and paginated for skills; category options include the owner's usage.
Staff can retrieve an applicant avatar through `GET /{id}/avatar-url`; the
submission's current read scope is checked before the private avatar URL is issued.
`/api/v1/achievement-categories` supports bounded list/create, detail and update.
The category table's bulk activation uses `PATCH /api/v1/achievement-categories/{id}/status`
with `is_active`. Each request checks `achievement_categories.manage` and locks the
category before updating its availability.

Relevant checks are the backend integration suite
`tests/integration/onboarding/test_portfolio_records.py`, independent-session race
test `tests/concurrency/onboarding/test_portfolio_records_concurrency.py`, and client
`tests/integration/users/portfolio-records.integration.test.tsx`. Run DB checks only
against the guarded migrated disposable database described in [TESTING.md](TESTING.md).
Apply the migration to the intended application environment before using the new API.


## Administrator verification settings

**Settings -> Skills & Achievement Verification** opens
`/dashboard/portfolio-review-settings`. Skills and achievements have independent
**Require verification** switches and reviewer destinations:

| Destination | Volunteer reviewers and notification order |
| --- | --- |
| Relevant coordinator | Current scoped Organization / Institution and area coordinators can review; notify the primary Organization / Institution coordinator first, then area coordinators, then administrators. |
| Organization / Institution coordinator | Only the primary active affiliation's live coordinators receive scoped access; administrators handle unavailable coordinators and can override. |
| Dzongkhag coordinator | Current assigned area coordinators receive scoped access; notify the primary Organization / Institution's area, or current-address area when no affiliation area exists, then administrators. |
| Administrator | Scoped coordinators cannot access the submission or evidence; national reviewers handle it. |

Coordinator and coordinator-applicant owners always route to national reviewers
when verification is required. No actor may review their own submission. With
verification disabled, submissions become **PUBLISHED**, not APPROVED. Their
reviewer/review date remain empty, no reviewer notification is generated, and
profile entries have `is_verified=false`. Private evidence validation, catalog
references, duplicate prevention and category quotas still apply.

Migration `20261102_0065` seeds two policy rows with the previous behavior (required
verification, relevant-coordinator destination). Each submission stores the effective
requirement, destination and policy version, and every action snapshots these facts.
Changes apply only to new submissions and resubmissions. There is no bulk approval,
rerouting or removal of existing work. Retried creation keys retain the original
submission and its policy even when current settings differ. Role, current assignment,
state and self-review checks remain live for every staff/document action.

Policy saves atomically lock both small rows in a stable order and check optimistic
versions. Submissions take a shared lock on their policy while recording the snapshot.
A settings change never scans or updates the submission table. No process-local cache
or worker restart is required. Audit records preserve before/after values, actor and
version. A missing policy fails closed with 503. Failed/stale saves preserve the draft;
loading the latest settings requires explicit discard confirmation.

`GET/PUT /api/v1/admin/portfolio-review-settings` require
`portfolio_records.settings.read/update`. `GET /api/v1/me/portfolio-records/policy`
returns owner-facing effective rules. The new permissions are included in the RBAC
catalog, seeder and migration (ADMIN defaults). Custom roles require explicit grants.
`PortfolioRead.profile_records` contains all visible entries with their verification
indicator and optional achievement descriptions. The `approved_records` field
contains approved entries only.
