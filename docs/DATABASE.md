# Database architecture and migration guide

## Schema cleanup at revision `20261121_0114`

The current schema installs from an empty PostgreSQL database using the existing
Alembic graph. Revision `20261121_0114` removes superseded compatibility data and
aligns the canonical schema with the ORM. Historical revisions still execute
their original transforms in order. Apply the cleanup with the matching server
after validating the target and taking a pre-upgrade backup when rollback is
needed. A pre-cleanup backup is the rollback path for removed structures.

| Removed structure | Canonical destination and reason |
| --- | --- |
| `legacy_countries` | `countries` held the country catalog until revision `20270102_0185` removed it. |
| `legacy_dzongkhags`, `legacy_gewogs`, `legacy_villages` | The hierarchy is represented by typed `locations`, with parent rules in `location_type_parent_rules`. |
| `legacy_organizations` | `organizations` holds typed organization records and lifecycle state. |
| `legacy_focus_areas`, `legacy_gnh_pillars`, optional `legacy_sdgs` | Canonical framework catalogs own identity and classification metadata. |
| `legacy_audit_logs` | `audit_logs` is the active audit store. The older archive format is discarded by this cleanup. |
| `legacy_address_text` on organizations and registration requests, plus `legacyOrganizationAddress` in drafts | The live address contracts use canonical location references. The old text has no active consumer. Unrelated draft fields and their file references are preserved. |

The earlier geography consolidation and catalog imports already moved the
canonical data to their destinations. This revision creates no new table or
additional entity merge. Appointment tables have separate typed targets and
foreign keys. Proposals, approved organizations, and historical review actions
have different owners and lifecycles. The public profile and its versions keep
publication separate from appointment authority. These boundaries preserve
version history and avoid polymorphic references the database cannot validate.

### Keys, normalization, and query paths

- Owner records use a unique owner key where the business cardinality is at
  most one. Repeating memberships, audiences, event skills, and report sources
  use child rows or junction tables. Per-state unique indexes protect active
  appointments and current or primary memberships under concurrent writes.
  The active-target appointment index subsumes the active user/target index.
- Each feedback answer records its form version as an integrity key.
  Composite foreign keys require both its submission and question to use
  that version. An answer belongs to one submission and one question.
  Deleting a submission removes its answers, and deleting a referenced
  question is restricted. The migration derives this key from the submission
  and fails atomically if a pre-existing answer references a different version.
- Indexes support role member counts by role, membership history by account
  and status, feedback history by respondent and submission order, and
  appointment history by target and start time. Existing unique or composite
  indexes cover the removed shorter indexes on feedback, appointments, and
  event approval requests. The unique event report key already supports
  report-by-event lookups.
- Announcement audience ancestry uses one bounded hierarchy query, and event
  certificate and attendance attachment lookups fetch file metadata in batches.
  Public profile summaries, coordinator listings and shortlists already use
  bounded pages with batch relationship loading. Offset pagination serves
  numbered admin lists, and inboxes with append-heavy history use cursors.
  PostgreSQL used the respondent-history index for a newest-first page in a
  disposable dataset of 20,000 feedback submissions. Search, export, and
  concurrent write performance on production-size data still need measurement.
- Immutable report and certificate snapshots, revision payloads, and audit
  context intentionally capture what was recorded at a point in time. Bounded
  JSON drafts store incomplete form fields, with a 128 KiB database limit per
  draft and typed foreign keys for owned file and proposal references. Typed
  reporting references remain relational. Published documents keep the
  original evidence and signing values when a display name or catalog changes.
- Foreign keys default to `ON UPDATE NO ACTION` because identifiers are stable.
  Cascade deletes cover owned children only where allowed by the workflow.
  Restrictions protect reusable catalogs, evidence and retained relationships.
  Nullable actor references preserve history if an identity is physically
  removed. Production application account deletion retains the identity row.

Revisions `20261117_0100` and `20261117_0101` grant scoped coordinator membership and Organization / Institution management permissions. They must be deployed with the matching server and client after a verified backup; they do not grant national organization administration.

Revision `20261117_0102` removes coordinator primary flags and the multiple-coordinator setting, and enforces one active coordinator per Organization / Institution or Dzongkhag. It refuses to upgrade if a target has multiple active assignments; resolve those through the application before retrying. It retains assignment records, but removed primary flags cannot be restored by downgrading, so verify a backup first and deploy the matching client and server together.

Before upgrading, identify conflicting targets with these read-only queries:

```sql
SELECT organization_id, count(*) FROM organization_coordinator_assignments
WHERE is_active GROUP BY organization_id HAVING count(*) > 1;
SELECT administrative_area_id, count(*) FROM administrative_area_coordinator_assignments
WHERE is_active GROUP BY administrative_area_id HAVING count(*) > 1;
```

Revision `20261120_0113` enforces one role per account and installs 50 permission
grants. Existing active volunteer access is backfilled into
`users.volunteer_enrolled_at`. Existing accounts keep Administrator first,
then the role matching their latest active appointment, then their latest
nonexpired custom role, or User by default. Appointments incompatible with
the retained role are ended and kept in assignment history. Custom roles carry
a consolidated grant forward only when they previously held every operation
covered by it. Built-in roles are initialized from the new system defaults.

Apply the revision with the matching server and client after verifying a
database backup. The migration seeds the catalog and built-in roles. Rolling
back requires restoring the pre-migration backup. The existing
`app.seeders.restore_admin` command can restore the Administrator role's access
to the role editor when run with `--restore-role-management`.

Revision `20261212_0147` restores **Volunteer** as a system role and adds the
volunteer application review queue. Existing enrollments become approved
applications with their original enrollment date. Existing enrolled **User**
accounts move to **Volunteer**. Accounts with coordinator, administrator or
custom roles retain their assignments. The migration preserves the Volunteer
role ID used by existing content audiences and moves the default event
participation and testimonial grants from **User** to **Volunteer**.
Deploy the matching server and client after taking a restorable backup.

## Source of truth

Revision `20261119_0110` stores reviewed public coordinator profiles, portrait references, and revision history. A profile's draft and published pointers and each history entry can reference only a revision owned by that profile. Applying the migration leaves the directory empty until a profile is approved for a coordinator with an active appointment.

Migration `20261030_0054` replaces `volunteer_profiles` with shared `user_portfolios`, moves qualification references out of `user_profiles`, and removes redundant text catalog/geography fields. Affiliations, consent and appointments retain their authoritative workflow tables. Revision `20261129_0124` consolidates the programme fields into `user_profiles`. See [migration and rollback details](PORTFOLIOS.md#persistence).

Revision `20261216_0154` removes `user_profiles.middle_name`. Accounts keep a required first name and an optional last name; existing middle names are merged into the start of the last name (limited to 100 characters), and saved profile and coordinator drafts drop the field. Downgrading restores an empty column. Deploy it with the matching client and server.

Revision `20261217_0155` adds nullable `onboarding_review_policy.allow_public_registration`. NULL uses `ONBOARDING_ALLOW_PUBLIC_REGISTRATION` (default true), so existing deployments stay open. Apply it before starting the matching server.

Revision `20261217_0156` adds nullable `users.appearance`, the account's own theme, text size and motion choice. NULL uses the client defaults. Apply it before starting the matching server, because every account query reads the column.

Revision `20261129_0125` removes ISO 2, ISO 3 and numeric codes from the country catalog. It retains the existing country IDs and identifies the existing Bhutan record with a read-only flag exposed by the API. Restore the pre-migration backup if the removed code values are needed for rollback.

Async SQLAlchemy models define the current mapped schema; Alembic revisions define how it evolves. [Model registry](../server/app/db/models.py), [Base](../server/app/db/base.py), [sessions](../server/app/db/session.py), [migration environment](../server/alembic/env.py). Use the complete registered metadata and a migrated disposable database to verify schema integrity; a source declaration count does not verify a live database.

Revision `20261116_0096` removes Organization / Institution registration numbers from official records, requests, and saved drafts. It also removes the independent registration-number uniqueness index; normalized name, type, country, and location remain the identity check. This upgrade permanently discards existing numbers and cannot be downgraded: take and verify a backup before applying it, and deploy the matching client and server together.

PostgreSQL/asyncpg is required. Setup documentation recommends PostgreSQL 17; identity indexes use PostgreSQL features such as NULLS NOT DISTINCT (15+). Do not claim compatibility with an arbitrary older server without checking migrations.

## Final tables by purpose

The [physical schema reference](DATABASE_SCHEMA_REFERENCE.md) lists every table's primary key and owning model, and every foreign key's columns, cardinality, and delete/update behavior. The view `event_reporting_dzongkhags` derives reporting scope from district and organization targets. The `alembic_version` table records the applied migration revision.

| Domain | Tables and purpose |
| --- | --- |
| Accounts and access | `users` owns account identity and lifecycle. `user_profiles` stores personal and contact details. `user_roles` stores one current role per account. `roles` and `permissions` define access, joined by `role_permissions`. `auth_sessions` stores refresh sessions. `account_action_tokens` and `email_verifications` store expiring one-time account credentials and verification attempts. |
| Geography | Covers Bhutan only. `location_types` and `location_type_parent_rules` define allowed levels and parent types. `locations` stores the canonical hierarchy for all administrative levels. |
| Organizations and memberships | `organization_types` classifies `organizations`. `organization_registration_requests` stores proposals and `organization_registration_request_actions` records decisions. `organization_memberships` records affiliation and `organization_membership_actions` retains its history. |
| Appointments | `coordinator_application_drafts` stores private drafts. `coordinator_applications` stores submitted applications and `coordinator_application_actions` records review events. `organization_coordinator_assignments` and `administrative_area_coordinator_assignments` hold appointments against two different target types and retain ended terms. `onboarding_review_policy` configures review routing. |
| Public directory | `public_coordinator_profiles` identifies profiles. `public_coordinator_revisions` stores separately reviewed versions and portrait references. `public_coordinator_events` stores publication history. |
| Volunteer and portfolio | `volunteer_consents` stores consent review and `volunteer_consent_actions` retains decisions. `user_profiles` stores personal and programme details and `profile_setup_drafts` stores incomplete profile forms. `portfolio_records` represents skills and achievements, `portfolio_record_actions` holds evidence review history, and `portfolio_review_policies` configures verification. `volunteer_shortlists` owns saved lists and `volunteer_shortlist_members` maps selected volunteers. |
| Catalogs | `event_types` classifies events. `skills`, `occupations`, `qualifications` and `achievement_categories` define programme choices. `resource_categories` groups library items. `focus_areas`, `gnh_pillars`, and `sdgs` define impact frameworks. |
| Event lifecycle | `events` holds event configuration. `event_approval_requests` and `event_approval_actions` track publication and change reviews. `event_saved_events` holds bookmarks and `event_files` attaches event documents. |
| Event audiences and catalog links | `event_audience_users`, `event_dzongkhags`, and `event_organizations` target users, districts, and organizations. `event_required_skills`, `event_focus_areas`, `event_sdgs`, and `event_gnh_pillars` connect events to catalogs. |
| Registration and attendance | `event_registrations` records participation, with `participation_basis` (`VOLUNTEER` or `STAFF`) captured when the place is taken. `event_sessions` defines scheduled days. `event_session_attendance` records attendance for a registration on a day of the same event. `event_session_files` holds attendance evidence. `event_feedback` stores responses from registered volunteers. |
| Reporting | `event_reports` holds one report per event, `event_report_files` stores attachments, and `event_report_actions` stores the submission timeline. `consolidated_reports` holds district reports. `consolidated_report_sources` joins those reports to approved event reports. `system_reports` stores system report parameters, history, and export snapshots. |
| Hours, recognition, and certificates | `service_hour_records` and `service_hour_actions` store credited hours and verification history. `recognition_levels`, `recognition_rules`, and `volunteer_awards` store eligibility rules and issued recognition. `event_certificate_template_versions` and `event_certificate_template_assets` version certificate templates and assets. `event_certificates` stores issued, signed certificates, their readable `certificate_code`, PDF state and revocation. `event_certificate_documents` stores each issued PDF once with its SHA-256. |
| Feedback | `feedback_form_versions` versions questionnaires. `feedback_questions` defines questions. `feedback_submissions` links the respondent to the answered form version. `feedback_answers` contains one answer per question and submission. |
| Files and communications | `files` owns object metadata and `file_upload_sessions` tracks verified staging and upload state. `announcements` is targeted through `announcement_roles`, `announcement_locations`, and `announcement_organizations`, with `announcement_attachments` for files and `announcement_receipts` recording each reader's first read. A check constraint requires visible description text on every announcement that is not a draft. `resources` contains library content with `resource_roles` for targeting and `resource_attachments` for files. |
| Delivery and audit | `workflow_events` provides the durable outbox. `notification_messages`, `notification_receipts`, and `notification_preferences` hold inbox content, per-user delivery state and channel preferences. `email_jobs` and `email_send_reservations` coordinate mail delivery and quota. `audit_logs` stores canonical audit history. |
| Testimonials and assistant | `testimonials` and `testimonial_status_events` store stories and publication decisions. `assistant_settings`, `assistant_credentials`, and `assistant_provider_models` configure Vimo. `assistant_chat_rate_limits` tracks per-user rates and `assistant_name_proposals` retains historical name proposals from the retired assistant tool. Migration `20261124_0118` adds `assistant_conversations` and `assistant_conversation_turns` for private transcripts, turn leases and rolling summaries. Migration `20261218_0171` adds `assistant_actions` for change offers Vimo made in a turn: their validated arguments, preview, status and outcome, deleted with the turn. It also adds the personal, coordination and actions Vimo permissions with role grants, and retires the shortlisting permission and switch. |

Revision `20261124_0119` removes the Volunteer Term catalog, portfolio assignments and obsolete permissions. Deploy the matching client and server with the migration after verifying a database backup. Restoring that backup recovers the removed data.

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
`legacy_address_text`, and draft text notes moved to legacy JSON keys.
Revision `20261121_0114` removes both historical representations.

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
which merged branch executes first. Revision `20261121_0114` removes the listed
archives automatically, in dependency order with restricted drops. Keep applied
migration history intact.
Seed the configured administrator/RBAC, organization types and reviewed Bhutan
hierarchy with `app.seeders.seed_rbac`, `app.seeders.seed_organization_types` and
`app.seeders.seed_bhutan_locations`.
Use `uv run python -m app.seeders.seed_reference_catalogs` to insert the bundled
SDGs, GNH pillars, focus areas, qualifications, achievement categories, event
types, Organization / Institution types, resource categories and skills. Existing
conflicting records are retained. The database release runs this seed when
`VMIS_SEED_REFERENCE_DATA=true`.

The same release option seeds the Bhutan school and institution roster after
geography and catalog data. To seed just the roster against an already prepared
database, run `uv run python -m app.seeders.seed_reference_institutions` from
`server/`. Each institution uses its deepest supported location in the Bhutan
hierarchy. Campus point matches use the
[NSDI Education Centers](https://nsdi.systems.gov.bt/server/rest/services/Hosted/Education_Centers/FeatureServer/0)
and [NSDI Chiwog Boundary](https://nsdi.systems.gov.bt/server/rest/services/Hosted/Boundary_Files/FeatureServer/3)
layers. The [roster](../server/app/seeders/data/reference_institutions.json)
records the sources and the names that still require review before insertion.
Run `alembic check` and the schema-integrity integration tests against the result.
Database resets do not delete objects from private file storage.

## Relationship overview

```mermaid
erDiagram
    users ||--o| user_profiles : has
    users ||--o| user_roles : receives
    roles ||--o{ user_roles : assigned
    roles ||--o{ role_permissions : grants
    permissions ||--o{ role_permissions : included
    users ||--o{ auth_sessions : authenticates
    users o|--o{ organization_memberships : affiliates
    organizations ||--o{ organization_memberships : contains
    organization_types ||--o{ organizations : classifies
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
    event_reports ||--o{ event_report_actions : records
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
    feedback_form_versions ||--o{ feedback_questions : defines
    feedback_form_versions ||--o{ feedback_submissions : answered_as
    feedback_submissions ||--o{ feedback_answers : contains_same_version
    feedback_questions ||--o{ feedback_answers : answered_same_version
    users ||--o| public_coordinator_profiles : owns
    public_coordinator_profiles ||--o{ public_coordinator_revisions : versions
    public_coordinator_profiles ||--o{ public_coordinator_events : logs
    consolidated_reports ||--o{ consolidated_report_sources : cites
    event_reports ||--o{ consolidated_report_sources : cited_by
```

The [physical schema reference](DATABASE_SCHEMA_REFERENCE.md#foreign-keys-and-cardinality) lists all relationships, including foreign keys omitted from this diagram.

## Constraints and persistence rules

- UUID identity and timezone-aware timestamps are common; geography and simple reference tables have their own definitions. Follow the specific model rather than imposing uniform fields.
- Normalized case-insensitive identity/name indexes and database unique constraints back service prechecks. A concurrent uniqueness race must still produce controlled rollback/conflict.
- Geography type/parent rules and active-state policies are validated in services under one lock for the whole location tree.
- Membership/assignment/consent partial uniqueness preserves current/primary invariants while retaining history.
- File READY/deletion/purge/session/checksum states are constrained; physical JSONB `metadata` is exposed as `File.attributes` because SQLAlchemy reserves the name.
- User deletion is retained soft deletion. Some FK ON DELETE behavior exists for physical deletion, but it does not authorize bypassing domain retention policies.
- Revision `20261030_0051` scopes case-insensitive email/username uniqueness to `users.deleted_at IS NULL`. Retained deleted accounts keep their original identifiers while fresh accounts may reuse them. Login and duplicate lookup exclude deleted rows; inactive but undeleted accounts still reserve identifiers. Profile CID uniqueness remains global. Downgrade refuses duplicate retained login identifiers before changing indexes.
- Revision `20261217_0159` clears `cid` and `cid_status` on profiles of accounts deleted earlier, matching account deletion, which now clears them. Its downgrade cannot restore the cleared values.
- Revision `20261217_0163` adds `ck_announcements_description` (a non-draft announcement must have visible description text) and the `announcement_receipts` table (`announcement_id`, `user_id`, `read_at`; both keys cascade). Published or scheduled rows that had no description are given their escaped title as the description, so the check validates every existing row.
- Revision `20261217_0164` adds `announcements.is_pinned` (default false) and `pinned_until` (nullable; `ck_announcements_pin_until` allows it only while pinned) with the partial index `ix_announcements_live_pins`. Unread state needs no schema change: it now starts from the later of the reader's account creation and 30 days ago.
- Revision `20261217_0165` lets staff add testimonials for people without accounts: `testimonials.submitter_user_id` and `lessons_learned` become nullable, with new `author_name`, `author_role`, `created_by_user_id` (`SET NULL`) and `consent_confirmed_at`. `ck_testimonials_author` requires a submitter, or an author name, role and consent time; `ck_testimonials_submitter_lessons` keeps lessons learned required for submitted stories. No permission rows change: `testimonials.create` is covered by the existing `testimonials.moderate` group.
- Revision `20261217_0166` drops `testimonials.related_activity` and its check `ck_testimonials_related_activity`. Existing values are deleted; the downgrade restores an empty column.
- Revision `20261217_0162` adds `event_registrations.participation_basis` (`VOLUNTEER` or `STAFF`, default `VOLUNTEER`).
- Revision `20261217_0161` adds nullable `events.registration_scheduled_closes_at`, the deadline held back when registration is closed early, so reopening can restore it. A check keeps it later than `registration_closes_at`. Existing rows stay empty.
- Revision `20261231_0179` adds `event_settings.admins_earn_service_hours` (default false). Existing hour, award and certificate rows are unchanged; the rule is applied when they are read. The downgrade drops the column.
- Revision `20261231_0180` adds the `portfolio.add_own` permission and gives it to every role that has `personal.use`, except ADMIN. No portfolio record changes. The downgrade removes the permission and its grants.
- Revision `20270101_0181` adds the [Knowledge Base](KNOWLEDGE_BASE_PLAN.md) tables: `knowledge_documents`, `knowledge_document_roles`, `knowledge_versions`, `knowledge_sections`, `knowledge_chunks` and `knowledge_jobs`. PostgreSQL maintains `knowledge_chunks.search` itself. It also adds the `knowledge.administer` permission for ADMIN only. The downgrade drops the tables and their text; uploaded files stay in storage.
- Revision `20270101_0182` adds `knowledge_guides`, which holds only what administrators changed about the platform guides in the code, and `knowledge_guide_vectors`, a rebuildable cache of their meaning. Downgrading removes those edits.
- Revision `20270101_0183` adds `context_change` to `assistant_conversation_turns`: where Vimo's memory of a chat was summarized or cleared.
- Revision `20270101_0184` adds `original_version_id` to `knowledge_versions`: the version with the file that a corrected text belongs to. Existing versions are unchanged.
- Revision `20270102_0185` keeps VMIS inside [Bhutan](BHUTAN_ONLY_PLAN.md). It drops `countries`, every country column, nationality and the address text of profiles. Addresses outside Bhutan are cleared; accounts, hours and certificates stay. It stops, without changing anything, when an Organization / Institution or a request is outside Bhutan, or when two would become duplicates. Deploy it with the matching client and server. It can only be undone from a backup.
- Revision `20261217_0160` adds the singleton `event_settings` table (`id = 1`, versioned) holding `auto_finalize_enabled` and `auto_finalize_after_days` (1–90). No row is written; the defaults (on, 14 days) apply until an administrator saves settings. Finalizing an event keeps the stored `ARCHIVED` status.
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

Revision `20261122_0115` adds `coordinator_service_contributions` and `coordinator_service_actions`. The first table allows one versioned contribution per event and user. The second stores the immutable snapshot and actor for each version. Existing `service_hour_records` remain the registration-linked source of volunteer attendance credit. Apply the migration with `uv run alembic upgrade head` from `server/`. Existing records need neither a reset nor a backfill, and this revision adds no seed data. See [coordinator service hours](../server/docs/events-api.md#coordinator-service-hours).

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

Revision `20261119_0108` adds nationality country and CID availability to private user profiles. Nationality is required when completing a profile; Bhutanese users must supply an 11-digit CID or explicitly select that they have none. Other nationalities do not supply CID. Nationality is never inferred from residence. Existing CID values are retained; existing profiles must confirm nationality. Apply with the matching client and server after a verified backup. Revision `20270102_0185` later removed nationality; the CID choice stays.


### Event attendance finalization

Revision `20261125_0122` adds `events.attendance_finalized_at`. It records the transaction that completed roster review preparation. The scheduled end drives completion even before that transaction runs. A partial index on due events supports the reconciliation job and an event index on certificates supports roster-scoped issuance and reporting. Run `uv run alembic upgrade head` from `server/` against the confirmed development database. Existing development data can be retained. Apply the usual RBAC and catalog seeds when creating an empty development database.

The registration identifies one volunteer's participation in an event. Composite foreign keys tie daily attendance to a registration and a session in the same event. Daily rows drive the registration's summary and its single service-hour ledger record. Event-wide attendance is authoritative for events without daily rows. Certificates are unique per registration and retain signed snapshots. Badge awards are unique per volunteer and recognition rule. Coordinator contributions have their own event/user identity and versioned history. Progress merges known coordinator and participant credit ranges when calculating combined hours.

Revision `20261213_0150` removes the old event release flag and retains issued
certificate IDs, signatures, snapshots, and revocation records. It introduces
`event_certificate_requests` for the requester, rationale and decision, and
`event_certificate_recipients` for the approved registrations and hours. A
partial unique index allows only one pending or approved request per event.
Legacy certificates count as previously issued and are excluded from future
approvals, including when a legacy event only issued some certificates.
`volunteer_awards` captures the certificate entitlement and retry date for
newly earned badges. A unique award foreign key on `event_certificates` prevents
duplicate badge certificates while preserving the registration identity check.
Use a pre-migration backup if a deployment must roll back this revision.

Revision `20261217_0157` replaces free-form certificate templates with fixed
designs. Template versions gain `schema_version`, `kind` (EVENT or BADGE),
`design` (CLASSIC or MODERN) and `show_hours`; one active version is allowed per
kind and only schema-2 versions can be active. The migration deactivates every
existing version and creates one active EVENT and one active BADGE template,
copying the previous title, wording and signatory names (not signature images,
which must be uploaded again). Certificates gain a unique `certificate_code`
(back-filled for existing rows), `cid_hash_key_id`, and `pdf_status`
(PENDING, READY or LEGACY), `pdf_sha256`, `pdf_attempts` and `pdf_retry_at`.
`event_certificate_documents` stores one PDF per certificate (RESTRICT, at most
5 MB). The migration also adds the `certificates.revoke` permission and grants
it to ADMIN. Downgrade is not supported; restore a backup instead.

Revision `20261217_0158` allows a third design, FRETWORK, in
`ck_event_certificate_template_design` and removes old merge fields such as
`bearing CID No. {{volunteer_cid}}` from schema-2 template statements, because
the fixed designs add the name, event and details themselves. Downgrade refuses
while any FRETWORK template exists.

### Runtime roles

Migrations run as the schema owner. Optional runtime roles `vmis_app` and `vmis_audit` limit which service can write the audit history. The release job grants their privileges after migrating. After a manual upgrade, run `uv run python -m app.scripts.audit_privileges --apply`, or the runtime roles cannot use new tables. See [setup and checks](AUDIT_LOGGING.md#restrict-audit-history-writes).

### Audit and event report merge

Revision `20261228_0175` joins `20261220_0174` (audit outbox) and `20261227_0173` (event schedule gap). It adds `event_report_actions` and copies existing `submit`, `resubmit` and `return` entries from `audit_logs` and `audit_outbox`. Databases on either parent revision can run `uv run alembic upgrade head`. Downgrade requires a backup restore.

### Workflow event retries

Revision `20261229_0176` adds `dispatch_attempts` and `dispatch_retry_at` to `workflow_events`, so an event that fails to send waits between retries. It changes no existing rows' meaning and can be downgraded.

Revision `20261230_0177` adds `previous_token_hash` and `rotated_at` to `auth_sessions`, so a browser that missed its new refresh cookie can ask for it again for 60 seconds. Existing sessions keep working, and the previous release ignores the new columns.

### Simpler permissions

Revision `20261230_0178` replaces the 70 assignable permissions with 45 and moves every saved role to them. Built-in roles keep their access. A role gets a new permission only if it already allowed everything in it, apart from the person's own profile, files and feedback. Otherwise it loses that feature until an administrator decides.

1. Run `uv run python -m app.scripts.role_permission_report` before the upgrade. It changes nothing, and lists what each role becomes and each decision needed. To keep a feature, first add the missing permissions it names in the current role editor.
2. Upgrade the database, API and client together. The previous API does not know the new permissions, so staff features are refused if it keeps running.
3. Run the report again to see what is still undecided.

`role_permission_backups` keeps the earlier permissions of each role and never grants access. A downgrade restores them exactly, except for roles edited after the upgrade. Those get only the old permissions that their current access fully covers.
