# Database architecture and migration guide

## Source of truth

Async SQLAlchemy models define the current mapped schema; Alembic revisions define how it evolves. [Model registry](../server/app/db/models.py), [Base](../server/app/db/base.py), [sessions](../server/app/db/session.py), [migration environment](../server/alembic/env.py). The source inventory contains **53 mapped table declarations**; that count does not verify any live database schema.

PostgreSQL/asyncpg is required. Setup documentation recommends PostgreSQL 17; identity indexes use PostgreSQL features such as NULLS NOT DISTINCT (15+). Do not claim compatibility with an arbitrary older server without checking migrations.

## Entity groups

| Tables                                                                                 | Relationships and purpose                                                                                                                 | Model source                                                                                                                                                                                                                                                                                                                                          |
| -------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| users, user_profiles                                                                   | Account/status/retained deletion; one personal profile keyed by user; country/location, qualification and avatar references               | [users/models](../server/app/modules/users/models)                                                                                                                                                                                                                                                                                                    |
| roles, user_roles, role_permissions, permissions                                       | Many-to-many user roles and role grants; active/expiry affects effective access                                                           | [roles/models](../server/app/modules/roles/models), [permissions/models](../server/app/modules/permissions/models)                                                                                                                                                                                                                                    |
| auth_sessions, account_action_tokens                                                   | Hashed refresh and one-time invitation/recovery credentials                                                                               | [auth/models](../server/app/modules/auth/models)                                                                                                                                                                                                                                                                                                      |
| countries, location_types, location_type_parent_rules, locations                       | Country-specific type/parent metadata and constrained parent tree                                                                         | [locations/models](../server/app/modules/locations/models)                                                                                                                                                                                                                                                                                            |
| organization_types, organizations, organization_memberships                            | Canonical organization and historical user affiliations; primary/current uniqueness                                                       | [organizations/models](../server/app/modules/organizations/models)                                                                                                                                                                                                                                                                                    |
| organization_registration_requests, organization_registration_request_actions          | Owner/reviewer/approved organization/private evidence and retained action history (application append-only, not DB-enforced immutability) | [organizations/models](../server/app/modules/organizations/models)                                                                                                                                                                                                                                                                                    |
| volunteer_profiles, volunteer_consents, volunteer_consent_actions                      | One volunteer profile/user; JSONB declared skills/interests; term FK; private guardian evidence and review history                        | [volunteers/models](../server/app/modules/volunteers/models)                                                                                                                                                                                                                                                                                          |
| coordinator_applications, coordinator_application_actions                              | Organization/proposal or area target, private supporting/PSEA files, approval history                                                     | [coordinators/models](../server/app/modules/coordinators/models)                                                                                                                                                                                                                                                                                      |
| organization_coordinator_assignments, administrative_area_coordinator_assignments      | Appointed user→target, active/primary/dates/source application/provenance                                                                 | [coordinators/models](../server/app/modules/coordinators/models)                                                                                                                                                                                                                                                                                      |
| audit_logs, workflow_events, email_verifications                                       | Actor/entity audit, durable dispatch progress, email-bound hashed challenge                                                               | [onboarding/models](../server/app/modules/onboarding/models)                                                                                                                                                                                                                                                                                          |
| files, file_upload_sessions                                                            | Ownership/purpose, generated storage identities, verification/retention and durable upload lifecycle                                      | [files/models](../server/app/modules/files/models)                                                                                                                                                                                                                                                                                                    |
| email_jobs, email_send_reservations                                                    | Durable rendered-message context, retry/lease/publication tokens and sender quotas                                                        | [emails/models](../server/app/modules/emails/models)                                                                                                                                                                                                                                                                                                  |
| notification_messages, notification_receipts, notification_preferences                 | Idempotent content, per-user read/dismiss state and category delivery preferences                                                         | [notifications/models](../server/app/modules/notifications/models)                                                                                                                                                                                                                                                                                    |
| announcements and three audience joins, announcement_attachments                       | Draft/scheduled/published/archived content, normalized role/location/organization targeting and private file references                   | [announcements/models](../server/app/modules/announcements/models)                                                                                                                                                                                                                                                                                    |
| resources, resource_roles, resource_attachments                                        | Draft/active/archived learning resources, role targeting, categories and private file references                                          | [resources/models](../server/app/modules/resources/models)                                                                                                                                                                                                                                                                                            |
| event_types, skills, occupations, qualifications, resource_categories, volunteer_terms | Reference catalogs; qualification/term profiles use IDs, declared skill strings are not verified Skill FKs                                | [event types](../server/app/modules/event_types/models), [skills](../server/app/modules/skills/models), [occupations](../server/app/modules/occupations/models), [qualifications](../server/app/modules/qualifications/models), [categories](../server/app/modules/resource_categories/models), [terms](../server/app/modules/volunteer_terms/models) |
| gnh_pillars, sdgs, focus_areas                                                         | Framework reference catalogs, not implemented event join tables                                                                           | [GNH](../server/app/modules/gnh_pillars/models), [SDGs](../server/app/modules/sdgs/models), [focus](../server/app/modules/focus_areas/models)                                                                                                                                                                                                         |
| events, event_required_skills, event_focus_areas, event_sdgs, event_gnh_pillars, event_files, event_approval_requests, event_approval_actions, event_registrations, event_reports, event_report_files, event_feedback, event_saved_events | Event lifecycle, certificate release setting, IANA schedule time zone, audience targeting, private banner and attachment files, registrations, attendance, post-completion reports and feedback, and volunteer saved-event bookmarks | [event models](../server/app/modules/events/models), [Events API](../server/docs/events-api.md) |
| recognition_levels, recognition_rules                                                  | Level/rule configuration, compatible recipients/thresholds/dates and artwork                                                              | [badge_rules/models](../server/app/modules/badge_rules/models)                                                                                                                                                                                                                                                                                        |

Historical `legacy_*` tables may remain in migrated databases; Alembic excludes them from automatic schema-diff removal. Event management, registration, and attendance tables are implemented; verified-hour ledger, portfolio, issued award/certificate and GYA tables are not.

Application sessions and Alembic both call `app.db.models.register_models()` so
standalone commands and schema comparison include every domain, including
testimonials, the Resource Library and notifications. Event reports use a unique
`event_id` constraint and a separate lookup index, matching the published migration.

Revision `20261030_0052` adds `users.auth_version` and bounded
`email_verifications.failed_attempts`, retires old long-token challenges, and
enforces one unconsumed challenge per user. A user/creation-time index supports
the resend limit. Six-digit codes are purpose-separated HMAC values bound to a
random challenge UUID; `token_hash` stores a separate keyed verifier. Outbox and
email-job context hold IDs only. Confirmation atomically consumes the challenge,
verifies email, rotates credentials and revokes refresh sessions. Downgrade refuses
to remove the credential version after verification has rotated an account.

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
    users ||--o| volunteer_profiles : has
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
    files ||--o{ events : banner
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

The source head is **20261030_0052**. An application's applied revision must be
checked against its configured database.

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

Event rich text limits are word-based from revision `20261030_0056`: event descriptions and reports allow 10,000 visible words, and venue text allows 255. Sanitized markup is capped at 500,000 characters per field; matching database checks protect event and report storage. The revision is source-controlled and must be applied through the normal approved migration procedure.

Revision `20261102_0059` records whether a coordinator has finalized a check-in-only attendance review. This prevents completed-event reads from reopening a review after the coordinator marks the participant Present or Absent. Apply it through the normal migration procedure before running the updated event service.

Revision `20261102_0060` adds optional historical rating fields and makes event feedback comments optional. New submissions require overall, organization, relevance and safety ratings from 1 to 5; existing text-only feedback is preserved without backfilled or invented ratings.

Certificate template revisions `20261103_0062` and `20261104_0063` create immutable template versions and add layout, SVG theme, organization branding, and signature settings. `0063` must be applied before using the expanded certificate template API; it stores bounded PNG/JPEG data URLs and SVG markup on the template version rows.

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
