# Business rules and workflows

Public registration creates a new account, verifies email, signs in and opens
the dashboard. Participation details are completed from the dashboard, with
completed personal and affiliation steps saved for later visits. Pending reviews
are distinguished from missing user actions. Existing users use the login page;
there is no existing-account mode in public registration.

These rules describe current code at the assessment revision. Settings defaults are provisional operational choices, not confirmed YDF policy or observed production values. Frontend permissions control presentation; backend actor, permission, ownership, live scope and state checks control authority.

## Roles and effective authority

[Seeder](../server/app/seeders/seed_rbac.py), [onboarding grants](../server/app/seeders/onboarding_permissions.py), [permission resolution](../server/app/modules/permissions/repositories/permissions.py).

| Role                  | Seed-default purpose and authority                                                         | Restrictions                                                                                                                  |
| --------------------- | ------------------------------------------------------------------------------------------ | ----------------------------------------------------------------------------------------------------------------------------- |
| ADMIN                 | All seeded permissions; national administration, reviews, catalogs and audit               | Generic permission checks still consult grants; ADMIN is not a universal implicit bypass                                      |
| APPLICANT             | Own profile/files and owner application flows                                              | Registration never grants arbitrary submitted roles or coordinator authority                                                  |
| VOLUNTEER             | Own profile/files, volunteering details, affiliation and consent                           | Future activity/registration/hour codes do not establish operational APIs                                                     |
| CLUSTER_COORDINATOR   | Scoped volunteers, membership and consent review                                           | Active role + live assignment + active organization; consent review additionally checks relevant primary affiliation          |
| DZONGKHAG_COORDINATOR | Scoped volunteers/consent, conditional organization review and limited user administration | Live area scope; proposal review policy must allow it; cannot assign privileged roles; no default membership review authority |
| COORDINATOR           | Legacy role with selected own/admin/future programme grants                                | Does not acquire new cluster/area scope merely from its name                                                                  |
| Custom roles          | Configurable permissions                                                                   | Actual live grants unknown; do not hardcode a role-name-to-permission matrix                                                  |

Effective permissions union active roles/permissions and nonexpired user-role relationships. Seeding adds missing defaults and can re-add a default grant removed in the UI; it does not remove extra grants. ADMIN cannot be edited/deactivated; system roles cannot be deleted; custom roles must be unassigned before deletion. The administration editor selects/replaces a role list, while volunteer conversion and coordinator approval can add roles separately.

## Account and session rules

- Identity email/username is normalized and unique case-insensitively among accounts that have not been deleted, including pending, suspended and deactivated accounts. Public registration generates a username when omitted; users can change it through their own profile. Deleted accounts release these login identifiers for fresh registration. Passwords are 12–128 characters; whitespace is not silently changed. First name is required, middle/last names optional.
- Public volunteer registration creates ACTIVE + VOLUNTEER. Basic registration creates ACTIVE + APPLICANT. Administrator invitation creates PENDING with an unusable initial credential and an account action token.
- Login, refresh and ordinary bearer access require an active, nondeleted account with verified email. Five failed password attempts lock authentication for 15 minutes. Unknown accounts use dummy hash verification and generic failure. Correct credentials for an unverified account can obtain only a 15-minute email-verification credential, which ordinary private routes reject.
- Access JWT validates issuer/type/time/password version against current account. Refresh cookies are HttpOnly/SameSite Lax and rotate a hashed DB session token under lock.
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
| ONBOARDING_ALLOW_INDEPENDENT_VOLUNTEERS            | false          | Active primary affiliation to active organization normally needed                         |
| ONBOARDING_CONSENT_FALLBACK                        | ADMIN          | Optional ADMIN_AND_AREA fallback has additional scope conditions                          |
| ONBOARDING_AREA_CAN_REVIEW_ORGANIZATIONS           | false          | Default district grants alone do not enable proposal review                               |
| ONBOARDING_ALLOW_MULTIPLE_COORDINATORS             | false          | Multiple active coordinators per target restricted; at most one active primary per target |
| ONBOARDING_REQUIRE_COORDINATOR_DOCUMENTS           | false          | Supporting document not generally required by default                                     |
| ONBOARDING_REQUIRE_VERIFIED_EMAIL_FOR_APPLICATIONS | true           | Coordinator submission/approval require verification                                      |
| ONBOARDING_ALLOW_MANUAL_COORDINATOR_ASSIGNMENT     | false          | Manual appointment is an explicit disabled-by-default exception                           |

[Settings](../server/app/core/config.py) is authoritative for names/defaults. Public onboarding options expose only registration-relevant policy fields, not every internal reviewer/appointment capability.

[Eligibility calculation](../server/app/modules/volunteers/services/eligibility.py) requires an ACTIVE account, verified email, active VOLUNTEER role, first name and DOB, required active primary affiliation, and VERIFIED current consent when policy requires it. It returns stable blocking reasons. Event registration also enforces event-specific participation requirements.

When both approved and pending primary affiliations exist, eligibility selects the
active affiliation first. A dashboard profile edit that selects an existing current
secondary affiliation promotes that relationship and preserves its review status
and provenance; it does not insert another current user/organization membership.
Unselected secondary affiliations remain unchanged.

The registration UI enforces ages 8–24, while the public account DTO checks only that an optional DOB is in the past. Initial DTO date checks use UTC; eligibility uses Asia/Thimphu birthday semantics. Record this difference; do not invent a uniform enforced age policy. [Public schema](../server/app/modules/users/schemas/volunteer.py), [registration](../client/features/registration), [business date](../server/app/shared/dates.py).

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

Canonical lifecycle is ACTIVE ↔ SUSPENDED and ACTIVE/SUSPENDED → ARCHIVED; archive is terminal for that action. Public discovery exposes ACTIVE organizations with active type. Identity combines normalized name/type/country/location; registration numbers have independent normalized uniqueness. [Registration service](../server/app/modules/organizations/services/registration.py), [organization model](../server/app/modules/organizations/models/organization.py).

### Coordinator application and appointment

Application targets exactly one canonical organization or an owned organization proposal, or one administrative area. Area applications require an active Bhutan DZONGKHAG. Document policy is checked on submission/edit; approval rechecks account/email, target and appointment availability but does not rerun attachment validation. Linked organization approval must precede appointment.

Authorized approval atomically creates an organization/area assignment, grants/reactivates the matching role, and writes history/audit/outbox. Manual appointment additionally requires its policy and permission. Deactivation ends scope and retains history/role; repeating an invalid transition yields 409. [Applications](../server/app/modules/coordinators/services/applications.py), [assignments](../server/app/modules/coordinators/services/assignments.py).

## Membership and consent review

| Workflow                   | Actors / preconditions                                                                                                                                                                           | Transitions and outcome                                                                                                                                   |
| -------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | --------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Affiliation                | Active volunteer role; active organization; current pair/primary uniqueness                                                                                                                      | Submit PENDING or ACTIVE by policy; scoped reviewer PENDING→ACTIVE or REMOVED with rejection reason; owner ACTIVE/PENDING→LEFT; ACTIVE may become primary |
| Primary affiliation change | Owned active membership                                                                                                                                                                          | Previous primary cleared; history not erased; dashboard declaration may create PENDING, never silently verify it                                          |
| Consent                    | Active volunteer and owned READY GUARDIAN_CONSENT file; an organization may be absent, but a supplied/inferred one must match owned primary PENDING/ACTIVE affiliation to an active organization | Submit PENDING; reviewer→VERIFIED/REVISION_REQUIRED/REJECTED; owner edits only revision and resubmits→PENDING                                             |

Consent has one current PENDING/REVISION_REQUIRED/VERIFIED record. A new current submission cannot bypass existing verified/revision state; a rejected record permits new submission. No generic consent cancellation/withdrawal operation was observed. Guardian data/downloads have their own review/owner scope rather than appearing in the volunteer directory.

Sources: [memberships](../server/app/modules/organizations/services/memberships.py), [consents](../server/app/modules/volunteers/services/consents.py), [transaction helper](../server/app/modules/onboarding/services/common.py).

## Scope differences agents must preserve

[General coordinator scope](../server/app/modules/coordinators/services/scope.py) combines active membership in assigned organizations, organizations in assigned area descendants, or personal-profile location in those descendants. Live means active and started, with no end or a future end. Broad permissions and consent override/read permissions are distinct authorities.

[Managed-user scope](../server/app/modules/users/services/management_scope.py) is separate: users with `users.manage_all` manage across areas; other permissioned actors are limited by live administrative-area assignments. Scoped actors cannot manage targets with system-wide account access, and writes cannot assign roles whose effective grants include privileged management permissions. Its assignment query requires no end date, unlike general future-end support. User status PATCH requires both activation/deactivation grants; dedicated actions require their corresponding grant.

## Deletion, geography and recognition invariants

- [Account deletion](../server/app/modules/users/services/deletion.py): explicit permission, fresh actor/scope, email confirmation/reason; forbids self, accounts with `users.manage_all`, and active coordinator assignments. Retains profile/history, marks DEACTIVATED/deleted, revokes credentials/challenges and cancels pending mail atomically. Email and username become reusable for a new account; the old UUID, credentials, roles, verification, affiliation and approvals are not transferred. Profile CID remains globally unique and is not part of public registration. Retry is idempotent. Soft deletion is not anonymization.
- [Location deletion](../server/app/modules/locations/services/deletion.py): checks all registered FK references, including inactive/history/SET NULL relationships; rejects dependency rather than detaching other domains. Generic geography prevents cycles/cross-country inconsistencies; active node needs active country/type/parent; active-child deactivation needs explicit cascade or prior child changes.
- [Location hierarchy](../server/app/modules/locations/services/location_service.py): configured types/rules with increasing levels; Bhutan DZONGKHAG→GEWOG→CHIWOG; guarded depth and bounded reads. Do not infer hierarchy from names.
- [Catalog helpers](../server/app/shared/catalog_service.py): normalized uniqueness and FK deletion conflicts; use deactivate where referenced. Contracts differ between catalog families.
- Qualification and organization-type deletion require dedicated `qualifications.delete` / `organizations.types.delete` permissions. Deletes lock the selected record and commit audit/outbox atomically; existing profile, proposal and organization references prevent deletion (409). Existing manage/update grants alone do not authorize deletion. See [delete API contracts](../server/docs/catalog-deletion.md).
- [Recognition configuration](../server/app/modules/badge_rules/services/badge_rules.py): recipient/measurement compatibility, positive finite thresholds for hours/years, MANUAL/no threshold for achievements, timezone-aware effective/expiry order, private validated artwork. AUTOMATIC is metadata; no actual award engine exists.
- Framework tags do not prove outcomes. SDG goal_number is internal identity metadata, not an enforced 1–17 collection or event relationship.

## Future rules are not current invariants

Event capacity/deadlines, schedule conflicts, QR attendance, hour approval, issued certificates and portfolio verification are planned requirements. There are no operational registered tables/routes for them. Obtain authoritative business decisions before implementing them; seeded permission names and Vimo examples are not a specification.
