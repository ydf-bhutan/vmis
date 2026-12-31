# Business rules and workflows

## Account and portfolio boundary (30 October 2026)

User Accounts manages registration identity and access. Personal/contact and programme information is completed in a private shared portfolio for volunteers and coordinators. Portfolio edits do not grant roles, approve affiliations, verify consent or appoint coordinators. Coordinator submissions use saved portfolio details and require personal/contact completion. See [the implemented flow](PORTFOLIOS.md).

Public registration creates a new account, verifies email, signs in and opens
the dashboard. Participation details are completed from the dashboard, with
completed personal and affiliation steps saved for later visits. Pending reviews
are distinguished from missing user actions. Existing users use the login page;
there is no existing-account mode in public registration.

These rules describe current code at the assessment revision. Settings defaults are provisional operational choices, not confirmed YDF policy or observed production values. Frontend permissions control presentation; backend actor, permission, ownership, live scope and state checks control authority.

## Roles and effective authority

Each account has exactly one assigned role. Public signup assigns **User**.
Under **My profile**, a verified user can submit a volunteer application.
Reviewers with the **Review volunteer applications** grant decide submissions
in **Volunteer Applications**. Approval assigns **Volunteer** to a **User**
account and records the approval, audit entry and notification in one
transaction. Rejection requires a reason and allows a new application. Pending
and rejected applications leave the current role in place. An approved
coordinator keeps the coordinator role and can participate under the same
profile, affiliation and consent rules.

| System role | Default authority |
| --- | --- |
| Administrator | System-wide administration and review, including volunteer applications and role permission management. |
| Cluster Coordinator | Manage assigned Organizations / Institutions, their volunteers, and scoped events and reviews. |
| Dzongkhag Coordinator | Manage assigned Dzongkhags and their volunteers, scoped events, Organization / Institution reviews, and limited account administration. |
| User | Manage own profile, browse events, and apply to volunteer or coordinate. |
| Volunteer | Manage own profile, browse and participate in events when eligible, and submit testimonials. |

System role names, descriptions, status and deletion are protected. Authorized
operators can change their permission grants and manage custom roles. A custom
role can be deleted after it has no account or content references. The catalog
has 46 permissions, each one job that works on its own, and keeps assigned-area
access separate from access to every area. Nobody can create or assign a role with more
access than they have. Backend checks still validate ownership, state and live
coordinator assignments. Seeding preserves changes to existing role grants.

Approving a coordinator application or manually appointing a coordinator replaces
the account role. Users can hold multiple assignments of the same type. End the
existing appointments before switching coordinator type. Ending the last
assignment restores **Volunteer** for an approved volunteer and **User** for
other accounts. While a coordinator awaits PSEA clearance, participation and
self-service use that same baseline role, with the existing scoped read access.
The Administrator account cannot be appointed as a coordinator, so the server also
refuses its coordinator applications and drafts. An application sent before the person
became an administrator can still be read and cancelled.

Administrators see only the personal pages they can use. Their own skills and
achievements need the *Add their own skills and achievements* permission, which they
lack by default. **My Organizations / Institutions** appears when they have a current
membership or a request (`has_own_organizations` in `GET /auth/me`).

At least one administrator who can sign in always remains: active, not deleted, with a
verified email and an unexpired role. The server refuses (409) deleting, deactivating,
changing the role or replacing the email of the only one; a replaced email starts
unverified, so a typing mistake would lock everyone out. The checks share one lock, so two
administrators cannot remove each other at once. Administrators also cannot
deactivate themselves or remove their own administrator role; another one must do it.
See [administrator guard](../server/app/modules/users/services/administrators.py).
For recovery outside the app, see the [restore command](../server/app/seeders/restore_admin.py).

[Permission groups](../server/app/modules/permissions/groups.py), [system role defaults](../server/app/modules/roles/defaults.py), [permission resolution](../server/app/modules/permissions/repositories/permissions.py).

## Account and session rules

- Identity email/username is normalized and unique case-insensitively among accounts that have not been deleted, including pending, suspended and deactivated accounts. Public registration generates a username when omitted; users can change it through their own profile. Deleted accounts release these login identifiers for fresh registration. Passwords are 12–128 characters; whitespace is not silently changed. First name is required; last name is optional. There is no separate middle-name field.
- The signup form requires agreement to the [terms of service](../client/features/legal/components/terms-of-service.tsx) and [privacy policy](../client/features/legal/components/privacy-policy.tsx). This is a client-side check; the API does not record acceptance or the version accepted. Update `legalEffectiveDate` whenever either text changes.
- Administrators with `onboarding.settings.update` can close public sign-ups in Onboarding settings. While closed, `POST /auth/register` returns 403 `REGISTRATION_CLOSED`; invitations, login and email verification of existing accounts continue to work. The default is open.
- Public registration creates ACTIVE + User with email verification required. The signed-in volunteer application endpoint submits a review request for a completed personal profile. Administrator invitation creates PENDING with an unusable initial credential and an account action token.
- Login, refresh and ordinary bearer access require an active, nondeleted account with verified email. Five failed password attempts lock authentication for 15 minutes. Unknown accounts use dummy hash verification and generic failure. Correct credentials for an unverified account can obtain only a 15-minute email-verification credential, which ordinary private routes reject.
- Access JWT validates issuer/type/time/password version against current account. Refresh cookies are HttpOnly/SameSite Lax and rotate a hashed DB session token under lock. For 60 seconds, or until its replacement is used, a replaced token returns the same replacement again, so a reload or a second tab does not sign the user out. Sign-out, password changes and deactivation end both tokens at once.
- Logout revokes refresh state; access JWT is not blacklisted and can remain valid until expiry unless current status/password checks invalidate it.
- Password change validates old credentials, rejects the same password, changes credential version, revokes refresh/action tokens and records credential-free audit/outbox atomically.
- Invitation/recovery tokens are hashed, single-use and expiry-bound. Invitation set-password activates the account and verifies email.
- Email verification binds to the account and its current email. Six-digit codes expire within ten minutes, allow five incorrect attempts, are single-use and are replaced on resend. Resends have a 60-second cooldown and a five-per-hour account limit. Only purpose-separated keyed hashes and challenge references are stored; no API/debug response exposes a code. User/challenge locks serialize guesses and confirmation. Verification rotates the account credential version and revokes older refresh sessions, preventing old unverified sessions from becoming valid after confirmation.

Sources: [auth services](../server/app/modules/auth/services), [auth router](../server/app/modules/auth/routers/auth.py), [verification service](../server/app/modules/onboarding/services/email_verification.py), [authorization](../server/app/modules/permissions/services/authorization.py).

## Onboarding defaults and participation eligibility

| Setting                                            | Source default | Consequence                                                                               |
| -------------------------------------------------- | -------------- | ----------------------------------------------------------------------------------------- |
| ONBOARDING_CONSENT_POLICY                          | ALL            | Verified consent required; UNDER_AGE/NONE are alternatives                                |
| ONBOARDING_CONSENT_AGE_THRESHOLD                   | 18             | Unknown age requires consent under UNDER_AGE                                              |
| ORGANIZATION_MEMBERSHIP_REQUIRES_VERIFICATION      | true           | Submitted affiliation begins PENDING                                                      |
| ONBOARDING_ALLOW_PUBLIC_REGISTRATION               | true           | Visitors may create accounts; the saved setting overrides it                              |
| ONBOARDING_ALLOW_INDEPENDENT_VOLUNTEERS            | false          | Active primary affiliation to active organization normally needed                         |
| ONBOARDING_CONSENT_FALLBACK                        | ADMIN          | Optional ADMIN_AND_AREA fallback has additional scope conditions                          |
| ONBOARDING_AREA_CAN_REVIEW_ORGANIZATIONS           | false          | Default district grants alone do not enable proposal review                               |
| ONBOARDING_REQUIRE_COORDINATOR_DOCUMENTS           | false          | Supporting document not generally required by default                                     |
| ONBOARDING_REQUIRE_VERIFIED_EMAIL_FOR_APPLICATIONS | true           | Coordinator submission/approval require verification                                      |
| ONBOARDING_ALLOW_MANUAL_COORDINATOR_ASSIGNMENT     | false          | Manual appointment is an explicit disabled-by-default exception                           |

[Settings](../server/app/core/config.py) is authoritative for names/defaults. Public onboarding options expose only registration-relevant policy fields, not every internal reviewer/appointment capability. Administrators with onboarding settings permissions can change manual coordinator assignment, alongside membership and consent policy, in **Settings > Onboarding Settings**. Saved settings override environment defaults.

Each Organization / Institution and Dzongkhag can have at most one active coordinator, enforced by the database. A coordinator may have assignments to multiple targets. Replacement requires assignment management permission and the manual assignment policy. It ends the old appointment and creates the new one in one transaction, retaining appointment history. Failed replacements leave the previous assignment active.

My Organizations / Institutions combines current memberships and live direct coordinator assignments by Organization / Institution; an assignment does not create or approve membership. Dzongkhag assignments are shown separately. A management link requires the relevant permission and live scope, and the destination rechecks authorization. Ending an assignment removes its management scope without ending an independent membership.

[Eligibility calculation](../server/app/modules/volunteers/services/eligibility.py) requires an active, verified account, approved volunteer enrollment, a complete personal profile, active primary affiliation when required, and verified current consent when required. The event endpoint also checks the effective role's participation permission and event-specific requirements.

When both approved and pending primary affiliations exist, eligibility selects the
active affiliation first. A dashboard profile edit that selects an existing current
secondary affiliation promotes that relationship and preserves its review status
and provenance; it does not insert another current user/organization membership.
Unselected secondary affiliations remain unchanged.

The registration UI enforces ages 8–24, while the public account DTO checks only that an optional DOB is in the past. Initial DTO date checks use UTC; eligibility uses Asia/Thimphu birthday semantics. Record this difference; do not invent a uniform enforced age policy. [Public schema](../server/app/modules/users/schemas/volunteer.py), [registration](../client/features/registration), [business date](../server/app/shared/dates.py).

Public signup creates a basic account. Volunteer setup can be saved as a draft. Final confirmation grants Volunteer access in the same transaction as profile completion and any required consent submission. Event registration continues to depend on programme eligibility. Staff take part in events without a volunteer application: an account qualifies when an effective role other than User or Volunteer grants Participate in events, which covers administrators, custom staff roles and coordinators once their PSEA certificate is cleared (uncleared coordinators remain basic accounts). Staff still need an active, verified account, a complete profile and, where the consent policy applies, verified consent, but are exempt from the Organization / Institution membership rule. They submit that consent from their profile without a volunteer application. Each registration records its basis (`VOLUNTEER` or `STAFF`) when the place is taken; programme reports count only volunteer places as volunteers. The event creator and assigned event coordinators run the event and cannot register for it, and a registered participant cannot be added to that event's coordinator team. Coordinator applications use saved personal and contact details and require an expression of interest or appointment letter. Users can choose an appointment type before completing missing personal details and resume that application after saving. Consent follows the volunteer participation policy. Approval reserves the assignment and allows scoped viewing in the coordinator workspace. A reviewer must approve the applicant's private PSEA certificate before they can manage the assignment. Requested changes allow a replacement and another review. Rejection closes the certificate review and keeps management access locked. Existing Volunteer access and other cleared assignments remain available.

Profile completion offers personal details, organization and review tabs that can be visited freely. Incomplete entries can be saved privately and resumed; save does not change submitted profile/affiliation data or notify reviewers. Only Finish validates required data and applies profile changes and the affiliation/proposal in one transaction. Owner-scoped draft versions prevent silent overwrites across sessions. Skills and programme-record existence do not block completion. A profile owner with `profile.read`/`profile.update` may declare a primary organization affiliation, including an applicant without Volunteer access. This reuses the membership review policy and grants no role, appointment or participation eligibility. The older volunteer membership-submit endpoint still requires the Volunteer role. A pending primary affiliation or owned pending organization proposal counts as information submitted while review continues; organization omission follows the configured independent-volunteer policy.

## Proposal and application review state machine

Organization proposals and coordinator applications share this lifecycle, with domain-specific approval effects:

```mermaid
stateDiagram-v2
    [*] --> PENDING: owner submits
    PENDING --> APPROVED: authorized reviewer
    PENDING --> REJECTED: reviewer + reason
    PENDING --> REVISION_REQUIRED: reviewer + reason
    REVISION_REQUIRED --> PENDING: owner resubmits
    PENDING --> CANCELLED: owner cancels
    REVISION_REQUIRED --> CANCELLED: owner cancels
```

Owner editing is allowed only in REVISION_REQUIRED. Owners cannot set reviewer/status fields. Review requires PENDING. Closed records/history remain; these are not hard-delete workflows. Locks, uniqueness and audit/outbox failure rollback protect retries and concurrent reviews.

### Organization registration and canonical lifecycle

Authenticated owner submits a proposal against active catalogs/country/location, optionally with an owned READY ORGANIZATION_DOCUMENT. Review checks current scope, state, duplicate identity and reason. Approval creates a canonical organization or links an explicitly matching existing one; unrelated matches fail. It resolves linked pending application targets **without approving those applications or granting roles**.

Canonical organizations can be activated or suspended. Authorized deletion permanently removes only an unreferenced Organization / Institution; memberships, coordinator records, proposals, event and announcement references block deletion, including historical references. Existing ARCHIVED records remain available to administrators, but new archiving is no longer offered. Public discovery exposes ACTIVE organizations with active type. Identity combines normalized name/type/country/location. [Registration service](../server/app/modules/organizations/services/registration.py), [organization model](../server/app/modules/organizations/models/organization.py).

New Organization / Institution records and proposals declare whether they are
registered, not registered, or registration is not required. Registered declarations
require a private registration certificate. Government/public-institution or other
exemption declarations require an explanation and no certificate; staff still review
the proposal. Editable organization-type names do not grant exemptions automatically.
Historical supporting documents are preserved without treating them as certificates.
See [registration evidence](../server/docs/organization-profiles.md).

### Coordinator application and appointment

Account creation and email verification precede coordinator application editing
inside the dashboard. Each verified owner may retain one private draft per
coordinator type, including incomplete answers and private uploaded documents.
Drafts are separate from the review lifecycle above: saving grants no role,
assignment or reviewer notification. Owners can resume, version-check saves, or
explicitly discard a draft. Submission consumes the matching current owned draft
atomically and creates the normal PENDING application. Profile prefill and draft
recovery do not require completing unrelated volunteer participation/consent.

Application targets exactly one canonical organization or an owned organization proposal, or one administrative area. Area applications require an active Bhutan DZONGKHAG. Document policy is checked on submission/edit; approval rechecks account/email, target and appointment availability but does not rerun attachment validation. Linked organization approval must precede appointment.

Authorized approval atomically creates an organization/area assignment, grants/reactivates the matching role, and writes history/audit/outbox. Manual appointment additionally requires its policy and permission. Deactivation ends scope and retains history; after the last same-type assignment, it removes the coordinator role only when that role was created by the assignment workflow. Independent and legacy grants with unknown provenance are preserved. Repeating an invalid transition yields 409. [Applications](../server/app/modules/coordinators/services/applications.py), [assignments](../server/app/modules/coordinators/services/assignments.py).

Coordinator Organization / Institution management uses the separate `organizations.read_scoped` and `organizations.update_scoped` permissions plus a live cluster or Dzongkhag assignment. A cluster coordinator can manage their assigned active Organization / Institution; a Dzongkhag coordinator can manage active Organizations / Institutions whose locations fall within the assigned Dzongkhag hierarchy. A Dzongkhag-only editor cannot move a record outside their scope. Administrator-wide permissions continue to work independently.

People → Coordinators gives Dzongkhag Coordinators a read-only list of current, cleared Cluster Coordinator appointments at active Organizations / Institutions in their live assigned Dzongkhags, including descendant locations. The directory includes coordinators without a published profile and shows their name, Organization / Institution and appointment date. It requires `coordinators.assignments.read_scoped` and is available while the viewer's PSEA certificate awaits approval.

Coordinators can view active members and remove another member within this scope with a reason and current version. Removal retains membership history, clears the primary designation, records an audit/outbox event and immediately affects eligibility. Pending decisions still follow the configured membership review routing.

## Public coordinator profiles

A public profile belongs to a user and is stored separately from appointments.
Coordinators can save and preview drafts, submit them for administrator review,
and hide their profile. Reviewers can publish a submitted version, request
changes, or reject it with feedback. A newer draft leaves the approved version
visible. Hiding withdraws any pending submission and requires a fresh review
before republication. Publication actions are version-checked and recorded in
history. They never grant or change a role or appointment.

Reviewers (`coordinators.assignments.manage`) can also add or edit a card for
any eligible coordinator and publish it directly, without a submission. The
same portrait, introduction and name rules apply. A reviewer's edit to a
submitted profile keeps it awaiting review; a coordinator's own edit withdraws
the submission until they submit again. Reviewers are notified of submissions,
and coordinators are notified when a reviewer publishes, returns, rejects or
unpublishes their profile.

When a draft has no portrait, saving with an account photo creates a separate
portrait upload for review. Later account photo changes do not alter the
approved public portrait.

The homepage preview and public directory use the same published-profile API.
An active account needs an eligible current appointment, a profile name, and an
approved portrait. One public entry lists all current eligible appointments.
The public projection excludes usernames, contact details, and application
documents. New portrait requests recheck publication and appointment eligibility.

## Membership and consent review

| Workflow                   | Actors / preconditions                                                                                                                                                                           | Transitions and outcome                                                                                                                                   |
| -------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | --------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Affiliation | Active organization; owner submission permissions; current-pair/primary uniqueness | PENDING or ACTIVE by policy; review PENDING ? ACTIVE / REVISION_REQUIRED / REJECTED; owner PENDING/REVISION_REQUIRED/ACTIVE ? LEFT; revision ? explicit owner resubmit ? PENDING |
| Primary affiliation change | Owned active membership | Previous primary cleared; history retained; a pending/revision affiliation never grants participation eligibility |
| Consent | Owned READY GUARDIAN_CONSENT evidence; supplied/inferred organization must match primary PENDING/REVISION_REQUIRED/ACTIVE affiliation to an active organization | PENDING ? VERIFIED / REVISION_REQUIRED / REJECTED; owner edits revision and explicitly resubmits to PENDING |

Consent has one current PENDING/REVISION_REQUIRED/VERIFIED record. A new current submission cannot bypass existing verified/revision state; a rejected record permits new submission. No generic consent cancellation/withdrawal operation was observed. Guardian data/downloads have their own review/owner scope rather than appearing in the volunteer directory.

Membership rejections remain visible in the owner current-request view; corrections retain rich reasons and action history. Exact request authorization permits a safe full applicant projection without widening directory scope. Runtime settings choose organization-coordinator/admin routing and membership/consent requirements; admin retains oversight and receives fallback notifications. Review/resubmission uses locked version checks; rejection/revision requires bounded sanitized rich text. Consent verification remains independent of affiliation approval. See [membership review](MEMBERSHIP_REVIEW.md).

Sources: [memberships](../server/app/modules/organizations/services/memberships.py), [consents](../server/app/modules/volunteers/services/consents.py), [transaction helper](../server/app/modules/onboarding/services/common.py).

## Scope differences agents must preserve

[General coordinator scope](../server/app/modules/coordinators/services/scope.py) combines active membership in assigned organizations, organizations in assigned area descendants, or personal-profile location in those descendants. Live means active and started, with no end or a future end. Broad permissions and consent override/read permissions are distinct authorities.

[Managed-user scope](../server/app/modules/users/services/management_scope.py) is separate: Dzongkhag Coordinators manage by profile location and Cluster Coordinators by membership of their assigned Organizations / Institutions. They cannot manage ADMIN targets, and may assign only the User role. Its assignment query requires no end date, unlike general future-end support. Permission checks remain required even where no extra area predicate applies. User status PATCH requires both activation/deactivation grants; dedicated actions require their corresponding grant.

Nobody decides on their own record. Another reviewer must handle a person's own consent, membership, volunteer or coordinator application, portfolio entry, certificate request, Organization / Institution request, event approval or event change, and someone else must record their attendance and review their service hours. The one exception is event approval by a holder of `events.manage_all`, who publishes directly and has no approval to wait for. Review alerts are never sent to the person who submitted the record.

## Deletion, geography and recognition invariants

- [Account deletion](../server/app/modules/users/services/deletion.py): managed deletion requires explicit permission, fresh actor/scope, email confirmation and a reason. It forbids self-deletion and ADMIN-role targets and ends active coordinator assignments while retaining and auditing their history. Owners can delete their own active account through account settings after current-password verification and shared password lockout. Owner deletion is available to administrators while another active administrator remains, and ends active coordinator assignments in the same transaction. Deletion retains profile/history, marks DEACTIVATED/deleted, revokes credentials/challenges and cancels pending mail atomically. Email and username become reusable for a new account; the old UUID, credentials, roles, verification, affiliation and approvals are not transferred. Profile CID remains globally unique and is not part of public registration, so deletion clears the retained profile's CID and CID status; the person can then save the same CID on a new account. Issued certificates keep their own keyed CID hash. Retry is idempotent. Soft deletion is not anonymization.
- Deleted applicants' membership requests, guardian consents, coordinator applications, Organization / Institution registration requests, portfolio submissions and testimonials are excluded from reviewer lists. Review decisions and private evidence routes enforce current account availability, and queued review alerts skip these submissions. Submitted records and decisions are retained for audit.
- [Location deletion](../server/app/modules/locations/services/deletion.py): checks all registered FK references, including inactive/history/SET NULL relationships; rejects dependency rather than detaching other domains. Generic geography prevents cycles/cross-country inconsistencies; active node needs active country/type/parent; active-child deactivation needs explicit cascade or prior child changes.
- [Location hierarchy](../server/app/modules/locations/services/location_service.py): configured types/rules with increasing levels; Bhutan DZONGKHAG→GEWOG→CHIWOG; guarded depth and bounded reads. Do not infer hierarchy from names.
- [Catalog helpers](../server/app/shared/catalog_service.py): normalized uniqueness and FK deletion conflicts; use deactivate where referenced. Contracts differ between catalog families.
- Qualification and organization-type deletion require dedicated `qualifications.delete` / `organizations.types.delete` permissions. Deletes lock the selected record and commit audit/outbox atomically; existing profile, proposal and organization references prevent deletion (409). Existing manage/update grants alone do not authorize deletion. See [delete API contracts](../server/docs/catalog-deletion.md).
- [Recognition configuration](../server/app/modules/badge_rules/services/badge_rules.py): recipient/measurement compatibility, positive finite thresholds for hours/years, MANUAL/no threshold for achievements, timezone-aware effective/expiry order, private validated artwork. Hour rules measure verified service hours (volunteer participation plus coordinator contributions, overlapping time counted once) and apply to volunteers and coordinators alike. The service-hour ledger issues automatic awards once that combined total meets an active rule.
- [Administrators and hours](../server/app/modules/service_hours/services/admin_credit.py): the event setting `admins_earn_service_hours` (off by default) decides whether ADMIN accounts earn hours and badges from events they join or create. While it is off, their service at events starting on or after the date they received the role is left out of their totals, badges, directory filters and reports. Earlier service always counts. Attendance credit is still recorded, because event certificates depend on it, so the setting never rewrites a record and turning it on restores everything. Certificates already issued stay valid. The rule follows the current role: once someone stops being an administrator, all their recorded service counts. Every query that totals hours must use `counts_toward_hours`. `GET /auth/me` returns the current answer as `earns_service_hours`, so the menu does not wait for the hours themselves; the client refreshes it after the setting is saved and when the window regains focus.
- Framework tags do not prove outcomes. SDG goal_number is internal identity metadata, not an enforced 1–17 collection or event relationship.

## Testimonial withdrawal and deletion

Authors with `testimonials.withdraw_own` can withdraw their own testimonial from
any active review status. Withdrawal retains its history, removes it from public
display and prevents further moderation. Authors with `testimonials.delete_own`
can remove their own testimonial from personal and public views; administrators
retain the record and its history. Deletion records an audit entry and is
idempotent. These actions and moderation lock the same testimonial row. See the
[testimonial workflow](../server/docs/testimonials.md).

Staff with `testimonials.create` can add a story collected from someone without
an account, such as a partner or community member. They enter the author's name
and role, which the landing page shows, and must confirm the author agreed to
public use; the confirmation time and the person who added it are recorded, with
an audit entry. Publishing immediately also needs `testimonials.publish`. These
stories have no owner, so nobody can withdraw or delete them as their own;
moderators unpublish or reject them.

## Event participation and recognition

Event drafts are private to their creator and co-managers, including from
`events.manage_all`; reports and analytics exclude them. Deleting an account
removes its drafts unless another coordinator co-manages them. The Events page
opens on My events for people who can see other events.

The Events table passes `drafts_only=true` for bulk deletion. The API locks and
rechecks each event's draft or rejected state, management scope, and protected history.
Bulk archive and unpublish use the same lifecycle endpoints as the row actions.
Selection includes only events with an available action on the current page.

The Events API describes the implemented rules for [registration, attendance, service credit and recognition](../server/docs/events-api.md#volunteer-registration-and-attendance).

Certificates use fixed designs. Administrators choose only the template name,
design, title, statement, which details appear and up to two signatories, for
event and badge certificates separately. Each save is a new version; issued
certificates keep the version they were issued with. Event managers can revoke
their own event's certificates; `certificates.revoke` (Admin by default) can
revoke any certificate, including badge certificates. A reason is required and
audited, the volunteer is notified, and the certificate stops being
downloadable. The public page shows the revocation date but not the reason.
See [certificate signing](../server/docs/certificate-signing.md#how-a-certificate-is-made-checkable).
