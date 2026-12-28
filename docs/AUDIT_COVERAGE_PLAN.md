# VMIS audit logging rollout plan

**Current status:** Steps 0 through 7 use the audit outbox and worker. The remaining 26 passes include the eight catalogs and rules tracked separately under Step 21.

**Next:** Step 8, Roles and permissions. Migrate role administration and verify permission deltas. Keep managed account changes and appointment changes distinct from role administration.

Use this file as the handoff when resuming work. Start with the next agreed module, update its row after verification, and record what should follow. The [audit history guide](AUDIT_LOGGING.md) describes the current implementation. The executable code is authoritative when it differs from the coverage inventory.

See the [audit event delivery decision](../decisions/README.md#audit-event-delivery).

## Target architecture

`server/app/modules/audit/` owns the event contract, recorder, durable audit outbox, final audit records, worker tasks, read and export services, and retention. The rollout reuses the existing PostgreSQL `audit_logs` table, event IDs, dashboard API, CSV permissions, retention policy and run history.

```mermaid
flowchart LR
    A["Domain operation"] --> B["Capture event-time evidence through the shared recorder"]
    B --> C["Commit business change and audit outbox row together"]
    C --> D["Dedicated Celery audit worker"]
    D --> E["Write the final audit row and consume the outbox row together"]
    E --> F["Existing audit dashboard and CSV"]
    G["Existing Celery Beat scheduler"] --> D
```

- **Shared capture.** Import `capture(db, ...)` from `app.modules.audit.capture` in services, middleware and workers. Use the `AuditRecorder` interface when injecting a recorder at a workflow boundary. The caller's SQLAlchemy session controls the commit. Domain services continue to choose the action, enforce permissions and identify material changes. Extend the contract and allowlists as each domain pass requires. [Shared audit capture](../server/app/modules/audit/capture.py)
- **Atomic staging.** The API captures a sanitized, immutable event in a dedicated PostgreSQL audit outbox in the same transaction as a successful business change. Capture actor and target snapshots while the source is available, including before destructive actions. A rollback removes the staged success. An audit-required mutation fails if its evidence cannot be staged. Keep the outbox separate from notification payloads because the two have different access and retention requirements. [Transactional outbox pattern](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html)
- **Worker-owned final writes.** Run a separate, supervised audit Celery worker with a dedicated queue, using VMIS's existing Celery app, Redis broker, and bounded Beat scheduler. Give ingestion and retention bounded work so a large cleanup cannot monopolize ingestion. PostgreSQL is the durable queue. Redis carries task signals or opaque IDs. A periodic sweep picks up staged events even if a broker signal is missed. Confirm the rollout and shutdown behavior against VMIS's installed Celery version. [Current Celery configuration](../server/app/integrations/celery.py) · [Celery task reliability](https://docs.celeryq.dev/en/stable/userguide/tasks.html)
- **Retries and duplicates.** Claim bounded batches with short database transactions and row locks, using `SKIP LOCKED` for concurrent drainers. Insert with the staged event ID as the final primary key, then consume the outbox item in the same transaction. A crash before commit leaves work available. A redelivery after commit finds the item already consumed. Reuse domain idempotency for a client retry of the same business operation. Preserve distinct events for distinct operations. Back off transient failures, isolate malformed or persistently failing entries for investigation and replay, and expose backlog age, retry counts, and failure counts without payloads. [PostgreSQL queue row locking](https://www.postgresql.org/docs/17/sql-select.html#SQL-FOR-UPDATE-SHARE)
- **Timing and outcomes.** Use the producer's server-generated UTC event time for display and retention, with request or job correlation. Track ingestion lag independently. The dashboard becomes eventually consistent while staged records wait for the worker. A completed business rejection is a successful decision event. Explicitly selected denied and failed attempts use the same ingestion path through an independent transaction after a rollback. Preserve the original security response and emit a sanitized operational signal if a failed attempt cannot be durably staged. [Current failure recording](../server/app/modules/onboarding/services/audit_request.py)
- **Privacy and lifecycle.** Capture stable IDs, necessary event-time names and emails, actor type, relevant roles or assignment scope, safe outcome and reason codes, and allowlisted before/after values. Treat the outbox as restricted audit data. Exclude credentials, signed URLs, raw bodies, document content, private chat text, and unnecessary personal data. Preserve dedicated read, export, and retention permissions. Keep pending or failed outbox items out of routine audit cleanup and consume completed items atomically. Track cleanup runs independently and send their audit events through the recorder. Verify that retention cannot remove a pending event and that delayed events respect the effective audit policy once inserted. [OWASP logging guidance](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) · [Existing retention policy](AUDIT_LOGGING.md#data-and-operations)

## Migration and completion checks

1. Add the outbox with a forward migration and deploy the consumer before enabling producers. Keep existing audit rows and legacy missing values. Preserve existing action codes and response shapes where clients depend on them.
2. Keep the existing recorder callable through a temporary compatibility bridge. Switch each module's existing writers and new events to the outbox during that module's pass. For shared onboarding helpers, preserve workflow history and notification outbox behavior while routing audit capture for the migrating callers. Each operation uses a single audit path during the transition. On rollback, keep the worker draining previously committed outbox entries.
3. For each module, inventory its routes and worker entry points, choose auditable actions, and identify existing domain history and telemetry that investigators still use. Verify the production call path with synthetic data. A committed operation should stage one event and produce one dashboard row. Verify rollback, repeat delivery, authorization, redaction, event-time snapshot durability, and the applicable failure or deletion paths.
4. Rehearse the foundation against disposable PostgreSQL and Redis with concurrent drainers and a worker restart. Verify backlog recovery after missed signals, atomic consume-and-write, retention interaction, and visibility through the existing API. For each later module, run relevant unit and integration tests and report the exact result. Check the dashboard or export browser flow when its behavior changes.
5. After the last module, search for direct writes to `audit_logs`, remove the temporary bridge, and verify that final writes and retention cleanup come from the audit worker. Enforce that boundary with separate runtime database privileges where the deployment supports splitting the API, worker, and migration roles. Confirm the deployed grants before recording database-level enforcement as complete.

Routine public browsing, inbox interactions, unverified upload bytes, and ordinary reads remain telemetry unless a specific investigation or policy requires audit evidence. Capture access to protected evidence, sensitive exports, and meaningful privileged operations at their authorization boundaries. Review pending coverage when moving a module. Actual storage transfers need authorized storage-side telemetry if YDF requires that evidence.

## Module tracker

Each row represents one implementation pass. **Pending** means pending this rollout. Existing central coverage is recorded in the baseline column.

| Order | Module | Baseline | Work for this pass | Status |
| --- | --- | --- | --- | --- |
| 0 | Audit foundation | Central read, CSV and retention existed. Producers wrote final rows directly. | Add the recorder, outbox and separate audit worker. Migrate CSV issuance, retention updates, cleanup outcomes and existing audit API access failures. | **Complete** |
| 1 | Organizations / Institutions | Registration, membership, Organization / Institution lifecycle, and type changes emit central events. | Migrated the existing producers, corrected registration-request snapshots, and added approved change and scope details. | **Complete** |
| 2 | Service Hours | Participant verification and coordinator contributions had domain history. | Added central events for the dedicated event credit adjustment, participant verification and revocation, contribution assignment and review, and event management access changes. Kept the existing domain histories. | **Complete** |
| 3 | Events | Approvals, change reviews, closing and reopening registrations, finalization, deletion, certificate events, and selected exports emit central events. | Captured lifecycle and schedule changes, roster transitions, attendance decisions, feedback administration, report saves, templates, certificates and exports. Attendance and Service Hours share the request correlation ID. | **Complete** |
| 4 | Files | Private link issuance and selected protected evidence routes emit central events. Upload and purge activity uses file telemetry. | Captured verified or rejected uploads, promotions, sensitive metadata, protected link issuance, soft deletion and completed purges. Storage telemetry covers actual transfers. | **Complete** |
| 5 | Reports | Several report submissions, reviews, settings, and record changes emit central events. | Migrated report mutations and recorded export issuance for saved system reports, overview and filtered reports, Y-VIA, annual work plans and UPSHIFT. Programme PDFs use file issuance. | **Complete** |
| 6 | Authentication | Sign-ins, selected failures, password and MFA changes, account links, and revocation have central events. | Migrated credential and session events, including verified refresh rotation, MFA enrollment and selected independently committed failures. Pre-routing admission stays in telemetry. | **Complete** |
| 7 | User accounts | Managed creation, identity and role updates, status changes, avatar changes, and account deletion emit central events. | Migrated registrations, managed accounts, invitations, recovery links, personal profile fields, avatars and retained deletion. Captured pre-deletion identity and suppressed unchanged managed updates. | **Complete** |
| 8 | Roles and permissions | Role lifecycle and role-permission changes emit central events. The permissions catalog is primarily read-only. | Migrate existing role writers and confirm before/after permission deltas. Coordinate with user and assignment role changes to avoid duplicate events. | **Next** |
| 9 | Coordinators | Application actions, drafts, role grants, and assignment changes emit central events. | Migrate existing writers. Verify assignment-scope snapshots, reassignment transitions, and workflow history. | Pending |
| 10 | Volunteer onboarding | Enrollment, programme profile changes, and consent workflows emit central events. | Migrate existing writers. Verify approval, rejection, revision, and consent metadata. Exclude guardian contents and unnecessary identifiers. | Pending |
| 11 | Public coordinator profiles | Profile revisions and reviews use separate domain history. | Add central events for profile revisions, submissions, decisions, publication, and unpublication. | Pending |
| 12 | Portfolio records | Skill and achievement reviews, achievement categories, and review settings emit central events. | Migrate existing capture. Verify submission, revision, review, withdrawal, and evidence-access ownership. | Pending |
| 13 | Portfolio setup | Profile setup drafts emit central events. | Migrate existing capture and preserve draft save, completion, and discard behavior. | Pending |
| 14 | Feedback | Overall feedback submissions, settings, publication, deletion, and exports emit central events. | Migrate writers and verify deletion and export redaction. Coordinate event feedback with the Events pass. | Pending |
| 15 | Shortlists | Automatic selection and deletion emit central events. | Migrate existing capture. Cover manual shortlist changes, membership and status changes, and sensitive selection exports for supported routes. | Pending |
| 16 | Announcements | Edits and deletion emit central events. | Migrate writers. Cover creation, publication, scheduling, cancellation, archive, and scheduled publication with a worker identity. | Pending |
| 17 | Testimonials | Staff-created entries and deletion emit central events. Other transitions use testimonial history. | Migrate existing capture and add moderation, publication, unpublication, and withdrawal. Evaluate submission separately from private content. | Pending |
| 18 | Resource Library | Deletion emits a central event. | Migrate deletion. Cover creation, material edits, audience or access changes, archive and restore. Coordinate attachment access with Files. | Pending |
| 19 | Geography | Country, location type, and location deletion emit central events. | Migrate deletion. Add create, edit, activation, and parent-rule changes. Keep seed and maintenance provenance identifiable. | Pending |
| 20 | Qualifications | Create, edit, activation, and deletion emit central events. | Migrate writers and verify foreign-key conflict rollback and pre-deletion snapshots. | Pending |
| 21a | Skills catalog | No dedicated central events. | Capture catalog create, edit, status, and deletion actions. Portfolio skill verification is tracked in the Portfolio Records pass. | Pending |
| 21b | Occupations catalog | No dedicated central events. | Capture create, edit, status, and deletion actions where supported. | Pending |
| 21c | Event Types catalog | No dedicated central events. | Capture create, edit, status, and deletion actions where supported. | Pending |
| 21d | Focus Areas catalog | No dedicated central events. | Capture create, edit, status, and deletion actions where supported. | Pending |
| 21e | SDGs catalog | No dedicated central events. | Capture create, edit, status, and deletion actions where supported. | Pending |
| 21f | GNH Pillars catalog | No dedicated central events. | Capture create, edit, status, and deletion actions where supported. | Pending |
| 21g | Resource Categories | No dedicated central events. | Capture create, edit, status, and deletion actions where supported. | Pending |
| 21h | Badge and milestone rules | No dedicated central events for rule mutations. | Capture rule create, edit, status, and deletion. Coordinate badge-award decisions with the Service Hours pass. | Pending |
| 22 | Notifications | Notification delivery has operational records. | Cover privileged sends and administrative mutations where applicable. Keep routine inbox actions in their existing history. | Pending |
| 23 | Email | Delivery settings and manual retry/cancel emit central events. | Migrate those producers. Preserve routine processing telemetry and keep credentials and message contents out of audit payloads. | Pending |
| 24 | Onboarding settings and verification | Review policy updates and email verification completion emit central events. | Migrate both paths. Verify policy before/after values and version checks. Capture verification completion with no codes, tokens, or other verification credentials. | Pending |
| 25 | Vimo | Settings emit central events. Confirmations and outcomes live in separate assistant action history. | Migrate settings and define central correlation for confirmed privileged actions. Reuse the underlying domain event for the committed business change and preserve assistant provenance without private text. | Pending |
| 26 | Cutover completion | Existing writers are migrated incrementally. | Audit all producers and database grants, retire the compatibility bridge, rehearse deploy and rollback, and update the audit guide with the verified architecture and remaining policy exclusions. | Pending |

## Progress log

| Module | Implemented and verified | Remaining work |
| --- | --- | --- |
| Planning | Source-backed baseline, worker design, cutover approach and module order documented. | Use this inventory for each pass. |
| Audit foundation | Migrated audit CSV issuance, retention updates, cleanup outcomes and selected audit API failures. Verified the authorization boundaries, PostgreSQL rollback and duplicate delivery, event-time snapshots, bounded retry, legacy migration and real Beat/worker recovery after downtime. | Roll out the migration and worker together as documented. Domains awaiting their pass still use the compatibility writer. Database grants for worker-only final writes are part of the final cutover. |
| Organizations / Institutions | Moved all 16 existing audit call sites in registration, memberships, Organization / Institution management, and type management onto the shared recorder. Retained request names, scope, relevant before/after values, and the original review and notification behavior. The 67 focused unit tests and eight PostgreSQL workflow, audit API and concurrency checks passed. A Redis-delivered worker rehearsal promoted three events from a type that had already been deleted. | Step 4 covers evidence access. Existing events with missing snapshots display **Unavailable**. |
| Service Hours | Captured event credit adjustments, participant hour reviews and attendance-derived changes, and versioned coordinator actions. Verified authorization, rollback, repeated attendance and reviews, and the event-time title through a Redis-delivered worker rehearsal. | Step 3 covers general event and schedule edits. The existing contribution overlap test still fails its badge assertion. |
| Events | Checked schedule retries, event and report workflows, certificate issuance, registration, attendance changes and correlation with Service Hours. | Existing public summary and recognition assertions also fail on the unchanged branch. |
| Files | Checked private link issuance, sanitized payloads, replay, attachment ownership and cleanup retries with PostgreSQL and injected storage. | Physical transfer verification requires storage telemetry. |
| Reports | Checked system report XLSX and DOCX issuance, deletion with retained title, and Y-VIA, UPSHIFT and annual work plan exports. | The separate shortlist quota assertion in the reporting scenario still calls an unavailable endpoint. |
| Authentication | Checked credential rollback after an outbox constraint failure, rotation, replay, logout and independently committed denials. | All ten admission tests passed with an isolated Redis-compatible service. |
| User accounts | Checked invitation, profile history, credential redaction, concurrent username claims, avatar retries and deletion through ingestion. | Role administration follows in Step 8. |

### Steps 3?7 verification

Across the scoped runs, 694 distinct tests passed, 13 test cases failed and one Bruno collection test lacked its converter and Chai dependencies. All 13 failures reproduced at the unchanged branch tip. They concern public event fields, recognition awards, the shortlist quota endpoint, retained-identifier migration tests, coordinator application evidence, and obsolete registration or enrollment helpers. The quota check runs as a subtest so the remaining report workflows and export assertions run even if it fails. The type checker returned the same 21 errors in seven files on both trees. Ruff and formatting passed on all changed Python files.

The PostgreSQL 17 rehearsal used disposable databases and injected storage. A Celery worker on an isolated Redis-compatible broker promoted a retried session revocation once and retained the original actor and target email after a rename.

### Merge with event report revisions and scheduling (28 December 2026)

Main added report withdrawal, returned-report revisions, bulk waitlist capacity increases and a minimum scheduling gap. The merge moved these writers onto the shared recorder.

- Report saves use the actions `save_draft`, `submit`, `resubmit` and `withdraw`. These replace `EVENT_REPORT_SAVED`, which remains only on older rows.
- The report timeline reads `event_report_actions`. It previously read `audit_logs`, where worker delay or retention cleanup could hide entries.
- `minimum_gap_minutes` and waitlist capacity values are on the audit allowlist. A waitlist entry skipped for a scheduling conflict records `SCHEDULE_CONFLICT`.
- Revision `20261228_0175` joins the two migration branches. Rehearsals from an empty database and from both parent revisions with synthetic history produced the same schema.

Steps 0 through 7 have no remaining calls to the compatibility writer.

When finishing a module, update its row, then add a progress entry with the specific events converted or added, the checks run and their results, any remaining gaps, and the next agreed module. Leave underlying business rules and authorization with the owning module.
