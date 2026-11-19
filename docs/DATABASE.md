# Database architecture and migration guide

Revisions `20261117_0100` and `20261117_0101` grant scoped coordinator membership and Organization / Institution management permissions. They must be deployed with the matching server and client after a verified backup; they do not grant national organization administration.

Revision `20261117_0102` removes coordinator primary flags and the multiple-coordinator setting, and enforces one active coordinator per Organization / Institution or Dzongkhag. It refuses to upgrade if a target has multiple active assignments; resolve those through the application before retrying. It retains assignment records, but removed primary flags cannot be restored by downgrading, so verify a backup first and deploy the matching client and server together.

Before upgrading, identify conflicting targets with these read-only queries:

```sql
SELECT organization_id, count(*) FROM organization_coordinator_assignments
WHERE is_active GROUP BY organization_id HAVING count(*) > 1;
SELECT administrative_area_id, count(*) FROM administrative_area_coordinator_assignments
WHERE is_active GROUP BY administrative_area_id HAVING count(*) > 1;
```

## Source of truth

Revision `20261119_0110` stores reviewed public coordinator profiles, portrait references, and revision history. A profile's draft and published pointers and each history entry can reference only a revision owned by that profile. Applying the migration leaves the directory empty until a profile is approved for a coordinator with an active appointment.

Migration `20261030_0054` replaces `volunteer_profiles` with shared `user_portfolios`, moves qualification references out of `user_profiles`, and removes redundant text catalog/geography fields. Affiliations, consent and appointments retain their authoritative workflow tables. No new seeding or reset is required; see [migration and rollback details](PORTFOLIOS.md#persistence).

Async SQLAlchemy models define the current mapped schema; Alembic revisions define how it evolves. [Model registry](../server/app/db/models.py), [Base](../server/app/db/base.py), [sessions](../server/app/db/session.py), [migration environment](../server/alembic/env.py). Use the complete registered metadata and a migrated disposable database to verify schema integrity; a source declaration count does not verify a live database.

Revision `20261116_0096` removes Organization / Institution registration numbers from official records, requests, and saved drafts. It also removes the independent registration-number uniqueness index; normalized name, type, country, and location remain the identity check. This upgrade permanently discards existing numbers and cannot be downgraded: take and verify a backup before applying it, and deploy the matching client and server together.

PostgreSQL/asyncpg is required. Setup documentation recommends PostgreSQL 17; identity indexes use PostgreSQL features such as NULLS NOT DISTINCT (15+). Do not claim compatibility with an arbitrary older server without checking migrations.

## Entity groups

| Tables                                                                                                                                                                                                                                    | Relationships and purpose                                                                                                                 | Model source                                                                                                                                                                                                                                                                                                                                          |
| ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| users, user_profiles                                                                                                                                                                                                                      | Account/status/retained deletion; one personal profile keyed by user; identity/contact, bio, country/location and avatar references          | [users/models](../server/app/modules/users/models)                                                                                                                                                                                                                                                                                                    |
| roles, user_roles, role_permissions, permissions                                                                                                                                                                                          | Many-to-many user roles and role grants; active/expiry affects effective access                                                           | [roles/models](../server/app/modules/roles/models), [permissions/models](../server/app/modules/permissions/models)                                                                                                                                                                                                                                    |
| auth_sessions, account_action_tokens                                                                                                                                                                                                      | Hashed refresh and one-time invitation/recovery credentials                                                                               | [auth/models](../server/app/modules/auth/models)                                                                                                                                                                                                                                                                                                      |
| countries, location_types, location_type_parent_rules, locations                                                                                                                                                                          | Country-specific type/parent metadata and constrained parent tree                                                                         | [locations/models](../server/app/modules/locations/models)                                                                                                                                                                                                                                                                                            |
| organization_types, organizations, organization_memberships                                                                                                                                                                               | Canonical organization and historical user affiliations; primary/current uniqueness                                                       | [organizations/models](../server/app/modules/organizations/models)                                                                                                                                                                                                                                                                                    |
| organization_registration_requests, organization_registration_request_actions                                                                                                                                                             | Owner/reviewer/approved organization/private evidence and retained action history (application append-only, not DB-enforced immutability) | [organizations/models](../server/app/modules/organizations/models)                                                                                                                                                                                                                                                                                    |
| user_portfolios, volunteer_consents, volunteer_consent_actions                                                                                                                                                                         | Shared portfolio/user; qualification and term FKs; private guardian evidence and review history                        | [volunteers/models](../server/app/modules/volunteers/models)                                                                                                                                                                                                                                                                                          |
| coordinator_applications, coordinator_application_actions                                                                                                                                                                                 | Organization/proposal or area target, private supporting/PSEA files, approval history                                                     | [coordinators/models](../server/app/modules/coordinators/models)                                                                                                                                                                                                                                                                                      |
| organization_coordinator_assignments, administrative_area_coordinator_assignments                                                                                                                                                         | Appointed user→target, status/dates/source application/provenance                                                                 | [coordinators/models](../server/app/modules/coordinators/models)                                                                                                                                                                                                                                                                                      |
| audit_logs, workflow_events, email_verifications                                                                                                                                                                                          | Actor/entity audit, durable dispatch progress, email-bound hashed challenge                                                               | [onboarding/models](../server/app/modules/onboarding/models)                                                                                                                                                                                                                                                                                          |
| files, file_upload_sessions                                                                                                                                                                                                               | Ownership/purpose, generated storage identities, verification/retention and durable upload lifecycle                                      | [files/models](../server/app/modules/files/models)                                                                                                                                                                                                                                                                                                    |
| email_jobs, email_send_reservations                                                                                                                                                                                                       | Durable rendered-message context, retry/lease/publication tokens and sender quotas                                                        | [emails/models](../server/app/modules/emails/models)                                                                                                                                                                                                                                                                                                  |
| notification_messages, notification_receipts, notification_preferences                                                                                                                                                                    | Idempotent content, per-user read/dismiss state and category delivery preferences                                                         | [notifications/models](../server/app/modules/notifications/models)                                                                                                                                                                                                                                                                                    |
| announcements and three audience joins, announcement_attachments                                                                                                                                                                          | Draft/scheduled/published/archived content, normalized role/location/organization targeting and private file references                   | [announcements/models](../server/app/modules/announcements/models)                                                                                                                                                                                                                                                                                    |
| resources, resource_roles, resource_attachments                                                                                                                                                                                           | Draft/active/archived learning resources, optional validated YouTube video IDs, role targeting, categories and private PDF references   | [resources/models](../server/app/modules/resources/models)                                                                                                                                                                                                                                                                                            |
| event_types, skills, occupations, qualifications, resource_categories, volunteer_terms                                                                                                                                                    | Reference catalogs; qualification/term profiles use IDs, declared skill strings are not verified Skill FKs                                | [event types](../server/app/modules/event_types/models), [skills](../server/app/modules/skills/models), [occupations](../server/app/modules/occupations/models), [qualifications](../server/app/modules/qualifications/models), [categories](../server/app/modules/resource_categories/models), [terms](../server/app/modules/volunteer_terms/models) |
| gnh_pillars, sdgs, focus_areas                                                                                                                                                                                                            | Framework reference catalogs, not implemented event join tables                                                                           | [GNH](../server/app/modules/gnh_pillars/models), [SDGs](../server/app/modules/sdgs/models), [focus](../server/app/modules/focus_areas/models)                                                                                                                                                                                                         |
| events, event_required_skills, event_focus_areas, event_sdgs, event_gnh_pillars, event_files, event_approval_requests, event_approval_actions, event_registrations, event_reports, event_report_files, event_feedback, event_saved_events, event_certificate_template_versions, event_certificate_template_assets | Event lifecycle, audience targeting, registrations, attendance, post-completion reports and feedback, and volunteer saved-event bookmarks | [event models](../server/app/modules/events/models), [Events API](../server/docs/events-api.md)                                                                                                                                                                                                                                                       |
| feedback_form_versions, feedback_questions, feedback_submissions, feedback_answers                                                                                                                                                         | Versioned overall-feedback forms, immutable submitted question wording, repeat user submissions and typed answers                         | [feedback models](../server/app/modules/feedback/models), [overall feedback](FEEDBACK.md)                                                                                                                                                                                                                                                             |
| recognition_levels, recognition_rules                                                                                                                                                                                                     | Level/rule configuration, compatible recipients/thresholds/dates and artwork                                                              | [badge_rules/models](../server/app/modules/badge_rules/models)                                                                                                                                                                                                                                                                                        |

Historical `legacy_*` tables may remain in migrated databases; Alembic excludes them from automatic schema-diff removal. Event management, registration, and attendance tables are implemented; verified-hour ledger, issued award and GYA tables are not. Participation certificates use pinned immutable event template versions.

Application sessions and Alembic both call `app.db.models.register_models()` so
standalone commands and schema comparison include every domain, including
testimonials, the Resource Library and notifications. Event reports use a unique
`event_id` constraint and a separate lookup index, matching the published migration.

Revision `20261030_0056` adds `profile_setup_drafts`, one private draft per user,
with a positive version, validated tab and JSON object bounded to 64 KiB. Owned
organization-request/supporting-file references have restrictive foreign keys.
Drafts store allowlisted partial form fields, never credentials or approval inputs,
and are absent from staff portfolio reads. Final validation, profile/affiliation or
proposal writes, audit and draft deletion share one transaction. Apply with the
matching backend; no reset or seed is required. Downgrade refuses to remove a
nonempty draft table. The portfolios module is included by both shared model
registration and Alembic metadata.

Revision `20261031_0057` removes the old organization-search geography keys
from profile drafts. `20261031_0058` permits a nested `requestLocation` only
when the organization mode is `request`, preserving location collection for new
organization proposals. Selecting an existing affiliation has no location input.
Personal current addresses and organization master geography are independent.
The `0058` upgrade changes no saved data; downgrade refuses to discard request
locations that an older backend cannot read.

Revision `20261031_0059` names organization/request geography explicitly as
`address_country_id` and `address_location_id`, preserving restrictive country,
location and composite consistency FKs plus identity indexes. Existing API/Python
names remain `country_id`/`location_id`. The old `address_text` column becomes
`legacy_address_text`, retained only for historical preservation and excluded from
current input/output contracts. Draft text notes move to retained legacy JSON keys;
affected draft versions advance. Normal saves preserve those keys server-side.

Nullable indexed `logo_file_id` FKs on organizations/requests and
`organization_logo_file_id` FKs on profile/coordinator drafts reference private
files with RESTRICT deletion. Approval carries the proposed logo into a newly
created organization; linking an existing organization preserves that record's logo.
No reset or seed is required. Deploy the migration and matching backend together;
rollback requires the verified backup instead of discarding attached files/history.

Revision `20261030_0055` initially named profile geography as a permanent address:
`user_profiles.permanent_country_id` and `permanent_location_id` reference the
existing country and deepest selected location. `permanent_address_details`
preserves previous free-text notes as supplementary data. The migration renames
columns/indexes in place and retains all existing foreign keys, including the
composite country/location constraint. Python/API names remain `country_id`,
`location_id` and `address_text` for compatibility.

Revision `20261102_0068` renames those physical columns and lookup indexes in
place to `current_country_id`, `current_location_id` and
`current_address_details`. It preserves all address values and foreign-key
relationships; Python/API attributes remain unchanged for compatibility. See
[profile persistence](PORTFOLIOS.md).

Revision `20261030_0052` adds `users.auth_version` and bounded
`email_verifications.failed_attempts`, retires old long-token challenges, and
enforces one unconsumed challenge per user. A user/creation-time index supports
the resend limit. Six-digit codes are purpose-separated HMAC values bound to a
random challenge UUID; `token_hash` stores a separate keyed verifier. Outbox and
email-job context hold IDs only. Confirmation atomically consumes the challenge,
verifies email, rotates credentials and revokes refresh sessions. Downgrade refuses
to remove the credential version after verification has rotated an account.

Revision `20261030_0053` adds `coordinator_application_drafts`, with a unique
owner/type pair, positive version, bounded JSON form fields and validated step.
The owner FK cascades only on physical account erasure; application deletion
remains soft deletion. Owned organization-request and private file references
use restrictive FKs. Drafts are absent from reviewer/application lists and are
consumed within final submission. Downgrade refuses to drop a nonempty draft
table. Model registration and Alembic share the coordinator package registration.

For an explicitly authorized **development reset**, back up the full database and
verify a restore into a disposable database before rebuilding from migrations.
Historical migrations can recreate superseded geography tables and compatibility
copies of countries, organizations, audit logs and framework catalogs, depending on
which merged branch executes first. Inventory these against the full model registry.
After a full reset, confirmed archives can be removed in dependency order using
ordinary restricted drops; no application model or route reads them. Do not turn
this into a blanket `legacy_*` drop on a database
whose historical records must be preserved. Keep applied migration history intact.
Seed the configured administrator/RBAC, organization types and reviewed Bhutan
hierarchy with `app.seeders.seed_rbac`, `app.seeders.seed_organization_types` and
`app.seeders.seed_bhutan_locations`; the geography seeder also loads countries.
Run `alembic check` and the schema-integrity integration tests against the result.
Database resets do not delete objects from private file storage.

## Relationship overview

```mermaid
erDiagram
    users ||--o| user_profiles : has
    users ||--o| user_portfolios : has
    users ||--o{ user_roles : receives
    roles ||--o{ user_roles : assigned
    roles ||--o{ role_permissions : grants
    permissions ||--o{ role_permissions : included
    users ||--o{ auth_sessions : authenticates
    users o|--o{ organization_memberships : affiliates
    organizations ||--o{ organization_memberships : contains
    organization_types ||--o{ organizations : classifies
    countries ||--o{ locations : organizes
    location_types ||--o{ locations : types
    locations o|--o{ locations : parent
    organizations ||--o{ organization_coordinator_assignments : scoped
    users o|--o{ organization_coordinator_assignments : appointed
    locations ||--o{ administrative_area_coordinator_assignments : scoped
    users o|--o{ volunteer_consents : submits
    files ||--o{ volunteer_consents : evidence
    files ||--o| file_upload_sessions : uploaded
    resource_categories ||--o{ resources : classifies
    resources ||--o{ resource_roles : targets
    roles ||--o{ resource_roles : receives
    resources ||--o{ resource_attachments : contains
    files ||--o| resource_attachments : backs
    notification_messages ||--o{ notification_receipts : delivered
    users ||--o{ notification_receipts : receives
    users ||--o{ events : creates
    event_types ||--o{ events : classifies
    events ||--o{ event_required_skills : requires
    skills ||--o{ event_required_skills : identifies
    events ||--o{ event_focus_areas : aligns
    focus_areas ||--o{ event_focus_areas : identifies
    events ||--o{ event_sdgs : aligns
    sdgs ||--o{ event_sdgs : identifies
    events ||--o{ event_gnh_pillars : aligns
    gnh_pillars ||--o{ event_gnh_pillars : identifies
    events ||--o{ event_files : attaches
    files ||--o{ event_files : references
    events ||--o{ event_approval_requests : submits
    events ||--o{ event_registrations : receives
    events ||--o{ event_saved_events : bookmarked
    users ||--o{ event_saved_events : saves
    events ||--o{ event_feedback : receives
    users ||--o{ event_feedback : writes
    events ||--o| event_reports : documents
    users ||--o{ event_reports : submits
    event_reports ||--o{ event_report_files : attaches
    events ||--o{ event_sessions : schedules
    event_sessions ||--o{ event_session_attendance : records
    event_registrations ||--o{ event_session_attendance : links_same_event
    event_sessions ||--o{ event_session_files : attaches
    files ||--o{ event_session_files : references
    users ||--o{ volunteer_shortlists : owns
    volunteer_shortlists ||--o{ volunteer_shortlist_members : contains
    users ||--o{ volunteer_shortlist_members : shortlisted
    files ||--o{ event_report_files : references
    users ||--o{ event_report_files : uploads
    users ||--o{ event_registrations : registers
    event_approval_requests ||--o{ event_approval_actions : records
    recognition_levels ||--o| recognition_rules : configures
```

This is a selected FK relationship diagram, not an exhaustive ERD or a claim of mandatory account completeness immediately after every creation path.

## Constraints and persistence rules

- UUID identity and timezone-aware timestamps are common; geography and simple reference tables have their own definitions. Follow the specific model rather than imposing uniform fields.
- Normalized case-insensitive identity/name indexes and database unique constraints back service prechecks. A concurrent uniqueness race must still produce controlled rollback/conflict.
- Composite country/location FKs prevent cross-country mismatches. Geography type/parent rules and active-state policies are validated in services under country locks.
- Membership/assignment/consent partial uniqueness preserves current/primary invariants while retaining history.
- File READY/deletion/purge/session/checksum states are constrained; physical JSONB `metadata` is exposed as `File.attributes` because SQLAlchemy reserves the name.
- User deletion is retained soft deletion. Some FK ON DELETE behavior exists for physical deletion, but it does not authorize bypassing domain retention policies.
- Revision `20261030_0051` scopes case-insensitive email/username uniqueness to `users.deleted_at IS NULL`. Retained deleted accounts keep their original identifiers while fresh accounts may reuse them. Login and duplicate lookup exclude deleted rows; inactive but undeleted accounts still reserve identifiers. Profile CID uniqueness remains global. Downgrade refuses duplicate retained login identifiers before changing indexes.
- Service transactions own commits. Onboarding promotion, records, action histories, audit and outbox must commit together. Lock order and independent-session concurrency tests matter.

See [business rules](BUSINESS_RULES.md) and exact model/migration definitions for deletion and scope.

## Migration history

Revision `20261101_0063` adds nullable profile metadata and explicit registration
status, exemption reason and registration-certificate foreign keys to organizations
and requests. New API submissions require a status; historical rows remain unknown.
Named CHECK constraints enforce status/evidence consistency, including SQL NULL
semantics, and bounded text/year values. Profile/coordinator draft JSON bounds increase to
128 KiB for Unicode vision/mission text, with a server size precheck. Certificate references use RESTRICT deletion
and indexes. Previous supporting documents are retained separately. Approval transfers
new details to new official records. No reset/seed is required. Deploy migration,
backend and client together after backup; downgrade refuses data loss. See the
[organization profile contract](../server/docs/organization-profiles.md).

The source head is **20261113_0095**; revision 0090 joins the assistant and feedback migration branches, 0091 adds configurable feedback formats, and 0092 joins the testimonial workflow branch. Feedback revisions 0087?0089 were renamed during integration because their original IDs collided with assistant revisions; databases previously migrated on the standalone feedback branch need a separately planned reconciliation before upgrading. An application's applied revision must be
checked against its configured database.

Revisions `20261106_0085` and `20261106_0086` add testimonial withdrawal,
retained owner-deletion metadata and their default permission grants. Revision
`20261113_0092` merges these with the development migration graph. Downgrades
refuse to discard retained withdrawal or deletion history. The merged graph was
upgraded on disposable PostgreSQL from an empty database, development revision
`20261113_0091`, and testimonial revision `20261106_0086`; the latter two checks
used freshly migrated databases without application records.

Revision `20261104_0087_feedback` permits the authenticated-user feedback cohort and
lowers the configurable written-question minimum to 1 character. Application
validation still caps new written-question limits at 1,000 characters while the
database retains historical forms configured under the former upper bound.

Revision `20261104_0088_feedback` adds `feedback.delete` and grants administrator
deletion to ADMIN. Revision `20261105_0089_feedback` adds the independently configurable
`feedback.delete_own` permission and initially grants it to the standard
authenticated roles.
Response deletion uses the existing `feedback_answers.submission_id ON DELETE
CASCADE`; immutable question/form versions continue to preserve undeleted
historical submissions.

Revision `20261103_0086` publishes corrected required defaults only when the
original feedback form remains untouched. Existing version-one responses remain
linked to their historical form; customized or draft forms are skipped.

Revision `20261103_0085` adds the independent overall-feedback domain and its
permission grants. Published versions are immutable, answers retain their exact
question version, and downgrade refuses when submissions exist. See the
[overall-feedback rollout guide](FEEDBACK.md).

Revision `20261101_0061` adds versioned membership decisions, REVISION_REQUIRED/REJECTED states, retained review actions, bounded rich feedback and runtime onboarding settings with permissions. It migrates never-joined REMOVED reviews to REJECTED and imports previously retained feedback; it cannot recover discarded reasons. Current-pair uniqueness includes revision requests. Downgrade refuses to discard new workflow data. See [membership review and rollout](MEMBERSHIP_REVIEW.md); the migration was checked on a disposable database, not the application database.

Revision `20261031_0060` adds nullable `reviewed_at` and `review_comment` to organization memberships so owners can follow review feedback. Existing affiliations, history and uniqueness constraints are retained. Historical comments discarded by the former service cannot be recovered. Apply the additive migration with the matching backend after a verified backup; no reset or seed is required.

```mermaid
flowchart LR
    Initial[20260925_0001 identity/auth] --> RBAC[20260927_0002 RBAC]
    RBAC --> Dash[dashboard/account revisions through 20261005_0011]
    RBAC --> Geo[geography 20261004_0003]
    Geo --> Files[files 20261005_0004]
    Files --> Onboard[onboarding/email/registration through 20261006_0007]
    Dash --> Merge[20261007_0012 merge]
    Onboard --> Merge
    Merge --> Canonical[0013 qualification/country relationships]
    Canonical --> Accounts[0014 deletion / 0015 audit / 0016 avatar]
    Accounts --> Catalogs[0017 location delete / 0018 skills-types / 0019 occupations / 0020 recognition]
    Catalogs --> Notify[0021 notifications-Celery / 0022 retention]
    Notify --> Framework[20261009_0023 GNH-SDG-focus]
    Framework --> Events[20261009_0024 event management]
    Events --> Allowance[20261014_0034 allowance details]
    Allowance --> Audience[20261014_0035 audience targets]
    Audience --> Coordinator[20261014_0036 coordinator event permissions]
    Coordinator --> Participation[20261014_0037 registrations and attendance]
    Participation --> Reports[20261014_0038 event reports]
    Reports --> Completed[20261014_0039 completed status]
    Completed --> Feedback[20261014_0040 event feedback]
    Feedback --> Saved[20261014_0041 saved events]
    Saved --> Withdrawal[20261014_0042 withdrawal reasons]
    Withdrawal --> RichReports[20261015_0045 rich event reports]
    RichReports --> RemoveLocationCode[20261023_0046 remove location code]
    Framework --> Announcements[20261011_0024 announcements]
    Announcements --> Resources[20261011_0025 resource library]
    Resources --> AnnouncementPermission[20261011_0026 announcement permission]
    AnnouncementPermission --> RemovePermission[20261012_0027 remove announcement permission]
    Framework --> ApplicationMerge[20261012_0028 framework/application merge]
    RemovePermission --> ApplicationMerge
    ApplicationMerge --> Testimonials[20261012_0029 testimonials]
    Withdrawal --> LegacyEventHead[20261013_0033 applied-revision bridge]
    LegacyEventHead --> UnifiedHead[20261014_0043 merge histories]
    Testimonials --> UnifiedHead
```

Revision `20261013_0033` is a no-op bridge for databases that applied the event
branch before its revision IDs were renumbered. Its schema is equivalent to the
renumbered event head `20261014_0042`; the bridge lets Alembic recognize the
recorded revision and apply the remaining application branch, including the
resource-library migration. It must not run the event DDL again.

Preserve the two-parent merge revision and archive compatibility helpers. Older validation harnesses may assume an earlier head; notably `scripts/validate_merge_migrations.py` targets 0012 and is not a current turnkey check.

The framework branch and application branch have overlapping table definitions.
Compatibility guards skip obsolete table creation when the canonical schema already
exists. When upgrading an older framework database, incompatible audit and catalog
tables are retained as `legacy_*` archives, with their indexes renamed to release
canonical names. Revision 0028 imports compatible catalog rows, preserves UUIDs,
uses `LEGACY_<UUID>` codes for older GNH/focus records, and advances the SDG identity
sequence. Conflicting or invalid catalog rows and the old audit representation remain
available in the archives; historical audit records are not converted automatically.
Use `upgrade head` with this unified graph rather than bypassing the conflict with
`upgrade heads`.

## Schema-change procedure

Categories & Frameworks text limits are standardized by revision `20261028_0047`: human-readable names use `VARCHAR(255)` and descriptions use `TEXT` with a 10,000-character CHECK constraint. This includes geographic names/local names while preserving ISO codes and other identifiers. Upgrade widens name columns and refuses any previously unconstrained descriptions over the maximum rather than truncating them. Downgrade preflights all narrower limits and refuses incompatible content before DDL. This revision is source-controlled; its presence does not establish that an application database has been migrated.

From `server/`, inspect revision files/graph and the approved target before mutation:

```sh
uv run alembic heads
uv run alembic history
uv run alembic revision --autogenerate -m "describe schema change"
```

Autogeneration writes a candidate revision and can connect to the configured database; review constraints/indexes, rename versus drop/create, backfills, downgrade effects and imports. Register new models in `db/models.py` and `alembic/env.py`. Migrations should not import evolving application services/models for historical data transformations.

Only against the explicitly approved development or disposable validation target:

```sh
uv run alembic current
uv run alembic upgrade head
uv run alembic check
```

Do not run these during a documentation-only review. Never use application `create_all` as a migration replacement. Downgrades/round trips can drop data and have explicit refusal conditions for retained deleted users or notification receipts. Existing `verify_*_migrations.py` scripts create/modify targets and need their own host/name guards reviewed. Do not run a historical harness blindly against today's schema.


Migration `20261102_0064` normalizes evidence-backed skills and achievements into `portfolio_records`, `portfolio_record_actions` and `achievement_categories`. It removes the unverified free-text `user_portfolios.skills` column. See [the relationship, locking and limits guide](SKILLS_AND_ACHIEVEMENTS.md).


Migration `20261102_0065` adds two versioned `portfolio_review_policies`, their submission snapshots and explicit `PUBLISHED` state. Verification is required by default. The skill uniqueness index includes policy-published entries, and a database check prevents publishing them as human-verified. See [policy locking and behavior](SKILLS_AND_ACHIEVEMENTS.md#administrator-verification-settings).

Migration `20261102_0066` adds nullable `organization_memberships.application_message_html` for the applicant's optional message to a membership reviewer. Input is sanitized and bounded by the API; list responses omit the content while owner and reviewer detail responses include it.

Migration `20261102_0067` seeds empty `user_profiles.bio` values from the former `user_portfolios.motivation` field. It does not overwrite an existing bio or remove the legacy programme column.

## Integrated event schema

The profile/resource history ends at `20261102_0069`; selected event updates continue through `20261102_0082`. Original event-branch revision identifiers were renumbered on development because they collided with portfolio migrations. No migration history reset or application data wipe is required.

Events reference immutable `event_certificate_template_versions`. `event_certificate_template_assets` retains each template's private image references with foreign keys, while feedback references the matching `(event_id, volunteer_user_id)` registration. Attendance checkout cannot precede check-in. Event audience/catalog/file reverse indexes and the pending-review partial index support scoped queries and retained references; unique composite indexes replace redundant single event-ID indexes. See [Events API](../server/docs/events-api.md) for lifecycle and certificate rules.

## Event-work integration (13 November 2026)

The incoming event branch reused testimonial and feedback revision IDs. Its nine
incoming revisions use an `_event` suffix on development; existing development
revisions are unchanged. Revision `20261113_0094` joins the event chain with
`20261113_0092`. Revision `20261113_0095` enforces composite registration identities
for credited hours and issued certificates. Fresh upgrades and upgrades from
`20261113_0092` were checked on disposable PostgreSQL 17, without application data.

Databases already migrated on the standalone event-work branch need explicit
revision reconciliation before upgrading: its unsuffixed IDs refer to different
DDL from development. Do not stamp or rerun those revisions blindly. Existing
development databases can follow the normal backed-up upgrade to head.

Revision `20261119_0108` adds nationality country and CID availability to private user profiles. Nationality is required when completing a profile; Bhutanese users must supply an 11-digit CID or explicitly select that they have none. Other nationalities do not supply CID. Nationality is never inferred from residence. Existing CID values are retained; existing profiles must confirm nationality. Apply with the matching client and server after a verified backup.
