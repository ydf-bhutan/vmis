# Onboarding, organizations and coordinator applications

> Current-reading note (10 October 2026): this guide documents the original backend delivery. The client now integrates these workflows; "outside this change" below describes that historical implementation scope. Read the current [business rules](../../docs/BUSINESS_RULES.md), [feature status](../../docs/PROJECT_STATUS.md) and [notification runtime](notifications.md) alongside it. Referenced Postman exports are not present in this checkout; use the checked-in Bruno collection.

This backend implements the account, affiliation, consent and coordinator approval
parts of the supplied `Flow.pdf` and pasted implementation request. It extends the
existing FastAPI/SQLAlchemy/PostgreSQL backend; personal details remain in
`user_profiles`, geography remains in the generic Locations module, and document
uploads use the existing private Files service. Frontend work is outside this change.

## Setup

From `server/`:

```powershell
uv sync
uv run alembic upgrade head
uv run python -m app.seeders.seed_countries
uv run python -m app.seeders.seed_bhutan_locations
uv run python -m app.seeders.seed_rbac
uv run python -m app.seeders.seed_organization_types
uv run uvicorn app.main:app --reload
```

Configure `DATABASE_URL`, JWT/cookie/CORS settings and bootstrap Admin credentials
locally as described in the existing README. These commands act on that configured
database; the implementation was validated on a separate disposable database.
Country/Dzongkhag seeders are existing idempotent geography seeders; no new geography
masters are introduced. Organization types seed six categories and preserve existing
names/deactivation decisions. RBAC seeders retain existing legacy COORDINATOR roles
and add APPLICANT, CLUSTER_COORDINATOR and DZONGKHAG_COORDINATOR.

Open `/docs` for the complete generated OpenAPI contract. All relative API paths below
use `/api/v1`. Lists generally use `page=1&page_size=20`, maximum page_size 100;
the six-item public organization-type catalog is an array. Success returns
`{success:true,message,data}`; paginated responses additionally include `meta`;
errors return `detail`, including Pydantic arrays for validation failures.
Submission date filters require a timezone, for example `2026-10-06T00:00:00Z`.
The full operation list is in [onboarding-api-reference.md](onboarding-api-reference.md).

## Configurable business defaults

These are provisional operational defaults, not a claim about an approved YDF policy.
Confirm them with the responsible business owner before production rollout.

| Setting                                            | Default | Meaning                                                                                                                   |
| -------------------------------------------------- | ------- | ------------------------------------------------------------------------------------------------------------------------- |
| ONBOARDING_CONSENT_POLICY                          | ALL     | ALL, UNDER_AGE or NONE; ALL requires verified consent for every Volunteer.                                                |
| ONBOARDING_CONSENT_AGE_THRESHOLD                   | 18      | UNDER_AGE threshold; age uses birthday month/day and Asia/Thimphu calendar date. Unknown age requires consent.            |
| ORGANIZATION_MEMBERSHIP_REQUIRES_VERIFICATION      | true    | Affiliation starts PENDING; authorized review activates it. false activates on submission.                                |
| ONBOARDING_ALLOW_INDEPENDENT_VOLUNTEERS            | false   | Participation normally requires a primary ACTIVE affiliation to an ACTIVE canonical organization.                         |
| ONBOARDING_CONSENT_FALLBACK                        | ADMIN   | ADMIN or ADMIN_AND_AREA. Area fallback applies only without an eligible Cluster Coordinator and within the assigned area. |
| ONBOARDING_AREA_CAN_REVIEW_ORGANIZATIONS           | false   | Optional area-scoped organization proposal approval; Admin review remains default.                                        |
| ONBOARDING_ALLOW_MULTIPLE_COORDINATORS             | false   | One active coordinator per organization/area by default; enabling allows secondary coordinators, with one active primary. |
| ONBOARDING_REQUIRE_VERIFIED_EMAIL_FOR_APPLICATIONS | true    | Coordinator submission and approval require verified email by default.                                                    |
| ONBOARDING_ALLOW_MANUAL_COORDINATOR_ASSIGNMENT     | false   | Controlled Admin exception to application-based appointment.                                                              |
| EMAIL_VERIFICATION_TTL_SECONDS                     | 3600    | Expiry of the one-time email challenge; request cooldown is 60 seconds.                                                   |
| EMAIL_VERIFICATION_DEBUG_TOKENS                    | false   | Token returned only with explicit opt-in and APP_ENV=development; rejected outside development.                           |

## Accounts and email verification

Public registration has no existing-account mode. Unknown fields, including mode
flags, are rejected. After email verification and normal sign-in, the frontend
opens the dashboard. Personal details, location, affiliation and consent are
completed there using authenticated owner endpoints. Saving a completed step
persists it for subsequent visits; pending reviews are not missing user actions.

Everyone signs up through `/auth/register` and receives the User role. Volunteer
enrollment and coordinator applications are separate workflows.
Duplicate normalized email or username returns 409. Existing accounts keep their
account role until a coordinator appointment is approved.

Registration generates a username when omitted, and the owner may change it through
`PATCH /me/profile` later. `POST /auth/login` requires verified email and returns an access JWT in `data.access_token`. Refresh remains in
the HttpOnly `vmis_refresh` cookie. Send the configured trusted `Origin` header on
login/refresh/logout; preserve the native client's cookie jar. Use separate bearer
variables for Volunteer, applicant, Admin and Cluster Coordinator. A new login on
the same API origin replaces the refresh cookie with that account's session.

Before full login, use `/auth/email-verification/session` with email/password to
obtain a 15-minute verification-only credential. It is rejected by ordinary private
APIs. `/auth/email-verification/request` creates an expiring keyed-hash challenge
and transactional outbox event. `/auth/email-verification/confirm` accepts
`verification_id` and the six-digit string `code` for that owner. Changed email,
expiry, other ownership, wrong code and code reuse fail. Five incorrect attempts
exhaust a challenge. Resend cooldown is 60 seconds with five requests per hour.
Confirmation invalidates old sessions; full login follows verification. Google SMTP delivery is
implemented by the email worker; configure it using [email.md](email.md). It runs with
the API by default when enabled, or separately when EMAIL_WORKER_IN_APP=false.
**QUEUED does not mean sent.** Codes are never returned in API/debug responses;
delivery uses the configured worker and SMTP mailbox.

## Canonical organizations and proposals

Public `/organizations` supports active discovery by type/location/name; get-by-ID
also restricts to ACTIVE organizations. Public organization responses contain
organization contact/address fields, without applicant or reviewer identities.
Admin manages organizations through activate, suspend and permission-gated permanent
deletion. Deletion rejects records referenced by current or historical workflows;
existing archived records remain readable. Proposals remain separate from official organizations.

Proposal workflow:

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> APPROVED: authorized approval
    PENDING --> REVISION_REQUIRED: review with reason
    PENDING --> REJECTED: review with reason
    PENDING --> CANCELLED: owner cancels
    REVISION_REQUIRED --> PENDING: owner edits and resubmits
    REVISION_REQUIRED --> CANCELLED: owner cancels
```

Only REVISION_REQUIRED records can be patched. Duplicate active proposals from the
same applicant/type/location/name conflict, including missing location. Approval
creates an official organization or uses the explicit `existing_organization_id`
when identity/registration matching establishes the duplicate. It resolves linked
pending coordinator applications but grants no coordinator role or assignment.
Rejection/cancellation/approval retain records and action history; there are no
hard-delete workflow APIs.

## Memberships, consent and eligibility

`POST /me/organization-memberships` submits affiliation to an ACTIVE organization.
Multiple affiliations are permitted; one ACTIVE primary affiliation per user is
enforced in PostgreSQL. An authorized Cluster Coordinator or Admin can approve/reject
pending membership. Owner actions make an ACTIVE membership primary or leave it.
Rejection uses REJECTED; corrections use REVISION_REQUIRED with explicit owner resubmission. Leaving/withdrawal uses LEFT, without deleting history. Decisions/resubmission require the current membership version. Rich reasons and actions are retained; see [membership review](../../docs/MEMBERSHIP_REVIEW.md).

Consent contains guardian contact data and a private READY file reference.
It starts PENDING and moves to VERIFIED, REVISION_REQUIRED or REJECTED. Rejected
consent is retained; a new submission creates a new record. Revision records retain
previous document references in `volunteer_consent_actions`; the current record
never overwrites the private object. Status PATCH and arbitrary reviewer metadata
are rejected. Pending/revision consent blocks participation when consent is required.

Review authorization requires permission plus an effective current assignment and
active, unexpired coordinator role. Cluster review requires the Volunteer's current
PENDING, REVISION_REQUIRED or ACTIVE primary affiliation to the same ACTIVE organization as the consent. Runtime admin settings can direct reviews to administrators only; after the first runtime save, coordinator/admin routing replaces the legacy area fallback described below.
Unrelated coordinators receive 403 for direct details/review/download; scoped list
queries exclude those records. Optional Dzongkhag fallback checks the organization's
location or personal location against the active assigned area subtree and applies
only when no eligible Cluster Coordinator exists. Admin override is a distinct
permission; global read permission alone grants no global consent write access.

Lists omit guardian details. Scoped Volunteer directory lists omit contact details
and guardian data; detail is permitted only within organization/area assignment
scope or with `volunteers.read_all`. Consent detail/document endpoints additionally
use the stricter consent-specific review scope.

Volunteer directory queries support `search` (name, username or email), `account_status`, `organization_id`, `country_id` and `location_id` before pagination. Country and location refer to the current address; a location includes its descendants. Existing volunteer scope still applies to every result, and a scoped reviewer cannot select an Organization / Institution outside their managed scope. Coordinator directory queries support `account_status` alongside the existing assignment type, assignment state, target and search filters. No additional personal fields are returned by these filters.

`GET /me/volunteer-eligibility` computes future participation eligibility from:

1. ACTIVE account and verified email.
2. Effective VOLUNTEER role.
3. First name and date of birth in the existing personal profile. Middle and last names are optional.
4. ACTIVE primary affiliation to an ACTIVE organization, unless independent Volunteers are enabled.
5. VERIFIED consent when the configured age/consent policy requires it.

It returns flags, age, affiliation/consent states and stable `blocking_reasons`.
`GET /me/onboarding-status` adds account/profile progress and the latest 20 coordinator
applications. This calculation supports future modules; no events, attendance,
service hours, achievements, portfolios or certificates are implemented here.

## Coordinator applications and assignments

`application_type=ORGANIZATION` requires exactly one canonical `organization_id`
or owned `organization_registration_request_id`, with no administrative area.
`ADMINISTRATIVE_AREA` requires only `administrative_area_id`; the target must be an
active Bhutan location of type DZONGKHAG. UUID/name-string mixing and conflicting
targets return 422. Pending/revision duplicates per applicant/target are prevented.
An applicant does not need the VOLUNTEER role.

Applications use the same PENDING/revision/approval/rejection/cancellation workflow
as proposals. Admin approval requires an ACTIVE account and a valid target; a linked
proposal must already be APPROVED. Approval grants CLUSTER_COORDINATOR or
DZONGKHAG_COORDINATOR and the matching scoped assignment atomically with history,
audit and outbox events. Repeated/concurrent approval creates one appointment;
invalid transitions return 409. Scope requires both role and assignment, and checks
assignment start/end dates. Deactivation retains history and immediately removes
that assignment's scope; keeping the role cannot preserve its old authority.

Manual assignment routes exist as an explicitly disabled-by-default Admin exception;
when enabled they still enforce active account, target, role, dates and duplication
constraints, and record `source=ADMIN_MANUAL`.

## Private document flow

Use the existing Files collection/service:

1. Create upload with `purpose=GUARDIAN_CONSENT`, `ORGANIZATION_DOCUMENT` or `COORDINATOR_DOCUMENT`.
2. PUT bytes to the returned signed storage URL using the required headers, without a VMIS bearer header.
3. Complete upload and obtain a READY file.
4. Submit only the file UUID in the domain request.
5. Download through the authorized domain `document-url`/`supporting-document-url` route.

These purposes allow PDF/JPEG/PNG, PRIVATE visibility, maximum 10 MiB subject to
stricter global limits. File owner, purpose, visibility and READY state are checked;
attaching promotes retention in the same database transaction as the domain record.
Generic deletion/purge/temporary cleanup cannot remove promoted documents. Signed
URLs remain usable until expiry: revoking a role prevents new URLs, while existing
capabilities expire according to the configured Files TTL. Malware scanning retains
the existing NOT_CONFIGURED boundary; file signature checks are not an antivirus.

## Audit and notification integration boundary

`audit_logs` records actor, action, entity and IDs/states/changed-field names in the
same transaction as each business mutation. Guardian details, tokens, presigned
URLs and document contents are excluded. Specialized immutable action histories
record review reasons and document references for traceability.

`workflow_events` is the durable transactional outbox for applicant outcome and
review-required events, plus verification email requests. The standalone email worker
dispatches them into durable jobs, resolves scoped reviewers, retries transient SMTP
failures and marks `delivered_at` only when all event messages are accepted by SMTP.
See [email.md](email.md) for Google setup, sender quotas, queue administration and
deployment. The renderer checks challenge ownership/expiry/current email before
sending. Raw verification tokens are derived with a purpose-specific
HMAC and stored only as hashes, not in event payloads. Outbox/audit access is internal;
there are no public table-browsing APIs.

## Bruno and Postman

Open the existing `server/vmis-api-docs` collection in Bruno and select **onboarding
local**. All new requests are in **Onboarding**, with native YAML and scalar Markdown
Docs. Set credentials in local secret storage. `base_url` includes `/api/v1`;
`api_origin` is origin-only. Login requests capture separate runtime tokens; create
requests save workflow IDs. Set `organization_type_id` from public types and
`location_id` to an existing active Bhutan Dzongkhag UUID from Locations.
Set `document_file_id`/`supporting_file_id` from completed uploads.

The original implementation described Postman exports under
`postman/VMIS_Files.postman_collection.json`. That directory/export is not present
in this checkout; the runnable onboarding reference is the Bruno collection above.
Keep credentials and live signed URLs out of collection exports.

Requests are an API reference menu. Review/approve/reject/cancel are mutually
exclusive; run a scenario with fresh synthetic records, rather than executing every
request consecutively. Regenerate with:

```powershell
uv run python -m scripts.build_onboarding_collections
```

### Scenario A: Volunteer with an existing organization

Register once or log in an existing Volunteer; verify email and complete profile;
select ACTIVE organization; create membership; authorized coordinator approves it;
upload/complete GUARDIAN_CONSENT; submit consent; coordinator lists scoped pending
consents and verifies; Volunteer checks eligibility. It becomes eligible only when
all other required flags are satisfied.

### Scenario B: Consent revision

Submit consent; coordinator requests revision with a reason; owner reads the reason,
uploads a replacement consent file if needed and patches while REVISION_REQUIRED;
owner resubmits; coordinator verifies. History retains the previous document.

### Scenario C: Missing organization

Applicant submits proposal; Admin requests revision; owner patches/resubmits;
Admin approves; capture `approved_organization_id`; public discovery can now use
that official organization. No coordinator approval is implied.

### Scenario D: Cluster Coordinator for an existing organization

Create basic account once or log in the existing user; verify email; submit
ORGANIZATION application; Admin reviews/approves; inspect Admin coordinator detail
and organization assignments; log in as the appointed coordinator and use scoped
membership/consent/Volunteer APIs. No duplicate Volunteer signup is required.

### Scenario E: Cluster Coordinator with a missing organization

Submit own organization proposal; submit coordinator application referencing it;
try approval before proposal approval: 409 and no new role/assignment; approve the
organization; application resolves official target; approve coordinator separately;
inspect one role/assignment. Repeated approval returns 409.

### Scenario F: Dzongkhag Coordinator

Read active Bhutan Dzongkhags from Locations; submit ADMINISTRATIVE_AREA application
with that location UUID; Admin approves; inspect DZONGKHAG_COORDINATOR role and area
assignment. Area consent fallback and proposal review remain separately configurable.

### Scenario G: Scope security

Use separate organizations A/B, active Coordinator A and Volunteers affiliated to
each; A can list/read/review its own consent; B's consent is absent from A's list
and direct detail/download/review returns 403. Verify that role-only, deactivated,
expired-role and not-yet-started assignment users cannot bypass scope.

## Validation and deferred scope

Real PostgreSQL/API tests use the disposable migrated validation database and an
injected object-storage Protocol fake. Independent sessions verify concurrent
approval. Rollback injection checks role/assignment/status/audit and file promotion
atomicity. These tests do not validate the configured production/application database,
live RustFS, real Google account delivery or Bruno/Postman GUI interaction.

Exact YDF age, independent affiliation, reviewer delegation and staffing policies
remain configurable; confirm approved requirements before changing defaults.
Events and reporting use their own [domain contract](events-api.md).
