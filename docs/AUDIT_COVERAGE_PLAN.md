# VMIS audit logging rollout plan

**Current status:** The code rollout is complete. Every module uses the audit outbox and worker, and the compatibility bridge is gone.

**Next:** On each deployment, an operator creates the separate database logins and confirms the grants. Until then PostgreSQL does not enforce worker-only writes there. [Follow these steps](AUDIT_LOGGING.md#restrict-audit-history-writes).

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
| 8 | Roles and permissions | Role lifecycle and role-permission changes emit central events. The permissions catalog is primarily read-only. | Migrated all role writers. Added changed fields and permission deltas, and suppressed unchanged updates. Managed account edits and appointments keep their own events. | **Complete** |
| 9 | Coordinators | Application actions, drafts, role grants, and assignment changes emit central events. | Migrated applications, PSEA reviews, drafts, appointments and role grants. Assignment snapshots name the coordinator and scope, and ended appointments carry reason codes. | **Complete** |
| 10 | Volunteer onboarding | Enrollment, programme profile changes, and consent workflows emit central events. | Migrated applications, consent and programme profile changes. Edits record field names. Guardian details and review comments are excluded. | **Complete** |
| 11 | Public coordinator profiles | Profile revisions and reviews use separate domain history. | Added events for saves, submissions, decisions, publication and unpublication with before/after state. Profile text and feedback stay in the domain history. | **Complete** |
| 12 | Portfolio records | Skill and achievement reviews, achievement categories, and review settings emit central events. | Migrated submission, revision, review, withdrawal, category and review settings writers. Revisions list changed fields. Category events carry before/after values. Evidence access is recorded by the Files pass. | **Complete** |
| 13 | Portfolio setup | Profile setup drafts emit central events. | Migrated draft save, completion and discard. The owner's name stays on the event after the draft is removed. | **Complete** |
| 14 | Feedback | Overall feedback submissions, settings, publication, deletion, and exports emit central events. | Migrated submissions, form edits, publication, deletion and exports. Form edits count the questions added, edited and removed. A deletion names the person whose feedback was removed. Answers and question wording are excluded. | **Complete** |
| 15 | Shortlists | Automatic selection and deletion emit central events. | Migrated automatic selection and deletion. Added creation, edits, archive, restore, member changes and PDF exports. Member changes name the people added or removed. The purpose and selection rationale are excluded. | **Complete** |
| 16 | Announcements | Edits and deletion emit central events. | Migrated edits and deletion. Added creation, publication, scheduling, cancellation, archive and added attachments. Scheduled publication records the system actor **Announcement publisher**. | **Complete** |
| 17 | Testimonials | Staff-created entries and deletion emit central events. Other transitions use testimonial history. | Migrated staff entries and deletion. Added submission, rejection, publication, unpublication and withdrawal. The story, lessons learned and author details are excluded. | **Complete** |
| 18 | Resource Library | Deletion emits a central event. | Migrated deletion. Added creation, material edits, audience and visibility changes, attachments, archive and restore. Corrected the snapshot so events keep the resource name. | **Complete** |
| 19 | Geography | Country, location type, and location deletion emit central events. | Migrated deletion. Added create, edit, move, activation and parent-rule events with the country named on each. Seed and normalization changes use the system actor **Geography seed**. | **Complete** |
| 20 | Qualifications | Create, edit, activation, and deletion emit central events. | Migrated all writers with before/after values. Checked that a deletion blocked by a reference adds no event. | **Complete** |
| 21a | Skills catalog | No dedicated central events. | Added create, edit, status and deletion events with before/after values. | **Complete** |
| 21b | Occupations catalog | No dedicated central events. | Added create, edit, status and deletion events with before/after values. | **Complete** |
| 21c | Event Types catalog | No dedicated central events. | Added create, edit, status and deletion events with before/after values. | **Complete** |
| 21d | Focus Areas catalog | No dedicated central events. | Added create, edit, status and deletion events with before/after values. | **Complete** |
| 21e | SDGs catalog | No dedicated central events. | Added create, edit, status and deletion events with before/after values. | **Complete** |
| 21f | GNH Pillars catalog | No dedicated central events. | Added create, edit, status and deletion events with before/after values. | **Complete** |
| 21g | Resource Categories | No dedicated central events. | Added create, edit, status and deletion events with before/after values. | **Complete** |
| 21h | Badge and milestone rules | No dedicated central events for rule mutations. | Added create, edit, status and deletion events with the rule's criteria before and after. Changed descriptions and artwork are listed by name only. | **Complete** |
| 22 | Notifications | Notification delivery has operational records. | Added `NOTIFICATION_SENT` for direct sends by staff, with category, channels and recipient counts. A replayed request adds no event. The title and body are excluded. Inbox actions, preferences and delivery processing keep their existing history. | **Complete** |
| 23 | Email | Delivery settings and manual retry/cancel emit central events. | Migrated settings updates and resets, and manual retry and cancel. Job events name the message type and recipient, with the previous status. Repeated saves with no change add no event. | **Complete** |
| 24 | Onboarding settings and verification | Review policy updates and email verification completion emit central events. | Migrated policy updates with before/after values and version, and email verification completion without codes or challenge IDs. | **Complete** |
| 25 | Vimo | Settings emit central events. Confirmations and outcomes live in separate assistant action history. | Migrated settings with before/after values. Added `VIMO_ACTION_CONFIRMED` and `VIMO_ACTION_FAILED`, which share a correlation ID with the resulting business event. Chat text, arguments and API keys are excluded. | **Complete** |
| 26 | Cutover completion | All writers use the shared recorder. | Audited all producers and database grants, retired the compatibility bridge, rehearsed deploy and rollback, and updated the audit guide with the verified architecture and remaining policy exclusions. | Code complete. Deployed grants unconfirmed. |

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
| User accounts | Checked invitation, profile history, credential redaction, concurrent username claims, avatar retries and deletion through ingestion. | None. |
| Roles and permissions | Moved all five writers. Updates record changed fields and added or removed permission codes. Repeated saves with no change add no event. Checked retained names after deletion and rollback when evidence cannot be staged. | None. |
| Coordinators | Moved all nine writers. Assignment events name the coordinator and the Organization / Institution or area. Ended appointments carry a reason code for replacement or account deletion. An approval, its appointment and its role grant share one correlation ID. | A submitted draft is recorded by the application's `SUBMITTED` event, with no separate draft event. |
| Volunteer onboarding | Moved the five remaining writers for applications, consent and programme profiles. Edits record field names only. Checked that guardian details and review comments stay out of the payload. | None. |
| Public coordinator profiles | Added events for saves, submissions, decisions, direct publishing and unpublishing. Checked rejected stale requests and rollback. | None. |
| Onboarding settings and verification | Moved both writers. Policy events include before/after values and the saved version. Checked that verification events hold no code or challenge ID. | Failed verification codes stay in the challenge's attempt counter. |
| Portfolio records | Moved all writers. Events name the record and its owner, with the previous status. The reviewer notification hint `REVIEW_REQUIRED` is no longer recorded as an audit action. The notification itself is unchanged. | Older `REVIEW_REQUIRED` rows remain in the history. |
| Portfolio setup | Moved the three draft writers. Checked that draft answers stay out of the payload. | Each save adds an event, as before. |
| Announcements | Moved two writers and added the rest of the lifecycle. Checked automatic publication with a system actor. Repeating an edit or schedule with no change adds no event. | Read receipts stay out of the audit history. |
| Testimonials | Moved two writers and added submission, moderation and withdrawal. | None. |
| Resource Library | Moved deletion and added the other changes. Audience edits record role codes before and after. | Resource and announcement attachment downloads stay in file telemetry. Only sensitive file purposes, such as portfolio evidence, record link issuance. |
| Resource Categories | Added four events. Rejected duplicates and blocked deletions add no event. | None. |
| Geography | Moved deletion and added the other changes. Location events name the type and parent. A cascading deactivation adds one event with the number of active child locations it closed. A seed run that changes data adds one summary event, plus one event for each renamed or removed record. | Rows inserted by a seed are counted, not listed. |
| Qualifications | Moved the three writers. Repeated saves with no change add no audit or workflow event. | None. |
| Skills, Occupations, Event Types, Focus Areas, SDGs, GNH Pillars | Added four events for each catalog in the two shared catalog services, which now require an actor. Checked rollback when evidence cannot be staged. | None. |
| Badge and milestone rules | Added four events. Equal amounts and times written differently are not a change. | None. Badge awards are covered below. |
| Notifications | Added direct staff sends. Checked replay, an added recipient, rejected conflicts and denied access. | Messages sent by a workflow are evidenced by that workflow's event. |
| Email | Moved both writers. Checked that recipient addresses and message contents stay out of the payload. | Routine delivery stays in the job history. |
| Feedback | Moved all writers. Checked retries of the same submission, administrator deletion and both export views. | None. |
| Shortlists | Moved two writers and added the rest of the lifecycle. Checked rollback when evidence cannot be staged. | Previews and result pages are ordinary reads. A selection event records counts. Deleting a shortlist also removes its ranked results. |
| Vimo | Moved settings and added confirmed actions. Checked the shared correlation ID, replay and a failed action. | Marking notifications as read and saving events are personal actions and add no event. |
| Badge awards | Added `BADGE_AWARDED` with the system actor **Badge awards**, the badge, recipient, verified hours and threshold. Checked that a repeat award check adds nothing. | None. |
| Seed and recovery commands | Added events for catalog, Organization / Institution and access seeds, and for administrator recovery. Recovery now ends the account's existing sessions. | The presentation events seed creates demonstration data without audit events. |

### Steps 3 to 7 verification

Across the scoped runs, 694 distinct tests passed, 13 test cases failed and one Bruno collection test lacked its converter and Chai dependencies. All 13 failures reproduced at the unchanged branch tip. They concern public event fields, recognition awards, the shortlist quota endpoint, retained-identifier migration tests, coordinator application evidence, and obsolete registration or enrollment helpers. The quota check runs as a subtest so the remaining report workflows and export assertions run even if it fails. The type checker returned the same 21 errors in seven files on both trees. Ruff and formatting passed on all changed Python files.

The PostgreSQL 17 rehearsal used disposable databases and injected storage. A Celery worker on an isolated Redis-compatible broker promoted a retried session revocation once and retained the original actor and target email after a rename.

### Merge with event report revisions and scheduling (28 December 2026)

Main added report withdrawal, returned-report revisions, bulk waitlist capacity increases and a minimum scheduling gap. The merge moved these writers onto the shared recorder.

- Report saves use the actions `save_draft`, `submit`, `resubmit` and `withdraw`. These replace `EVENT_REPORT_SAVED`, which remains only on older rows.
- The report timeline reads `event_report_actions`. It previously read `audit_logs`, where worker delay or retention cleanup could hide entries.
- `minimum_gap_minutes` and waitlist capacity values are on the audit allowlist. A waitlist entry skipped for a scheduling conflict records `SCHEDULE_CONFLICT`.
- Revision `20261228_0175` joins the two migration branches. Rehearsals from an empty database and from both parent revisions with synthetic history produced the same schema.

Steps 0 through 7 had no remaining calls to the compatibility writer at this merge.

### Steps 8 to 11 and Step 24 verification (28 December 2026)

Ran the unit, contract, audit, roles, onboarding, public coordinator, account, volunteer, authentication, event and email suites, plus the onboarding and account concurrency suites, against disposable PostgreSQL 17 databases. 2,754 tests passed, 11 were skipped and 18 failed. All 18 failures reproduce on the unchanged code. Eleven are unit tests that call removed coordinator and enrollment helpers. The type checker reports the same 23 errors as before, and Ruff passes.

New coverage is in `server/tests/integration/audit/test_onboarding_audit.py` and the public coordinator tests. Rollback tests that counted `audit_logs` rows now count outbox rows. The competing approvals test had an invalid PSEA fixture. It now passes and confirms one approval event.

These steps need no schema migration. They were not rehearsed with a Redis-delivered worker. The tests call the worker's ingestion function directly.

### Steps 12, 13, 16 to 18 and 21g verification (28 December 2026)

Ran the unit, contract, audit, announcement, testimonial, resource, catalog, onboarding, assistant, notification, cache, file, event and email suites, plus the onboarding concurrency suite, against disposable PostgreSQL 17 databases. 2,795 tests passed, 10 were skipped and none failed. An earlier run had 36 failures that also occurred on the unchanged code. They came from outdated test setup and an incomplete API collection, and were repaired separately. This includes the 18 failures noted under Steps 8 to 11. The type checker reports the same 23 errors as before, and Ruff passes.

New coverage is in `server/tests/integration/audit/test_content_audit.py`. The testimonial workflow suite granted permission codes that the application no longer honors, so 14 of its 28 tests failed before reaching moderation. Its fixture now uses `testimonials.moderate`, and all 28 pass.

These steps need no schema migration. They were not rehearsed with a Redis-delivered worker. The tests call the worker's ingestion function directly.

### Steps 19 to 21 verification (28 December 2026)

Ran the full server suite (unit, contract, integration and concurrency) against disposable PostgreSQL 17 databases. 3,009 tests passed, 20 were skipped and two failed. Neither failure concerned these steps:

- `test_central_registry_covers_all_domain_models_in_a_fresh_process` exceeded its 30-second limit while the suites ran in parallel. It passes on its own.
- A testimonial withdrawal test read two status events with the same time, because the history used the transaction start time. Status events now use the insert time. All 28 testimonial tests pass after this change. The full suite was not run again.

An earlier run had eight failures. One was a qualification history test that read events before the worker step. The others were outdated tests, now repaired. The type checker reports the same 23 errors as before, and Ruff passes.

The run also logged audit fields rejected by the allowlist and events without a target name. It found none for geography, catalogs or badge rules. Edits that change only a description or artwork no longer show empty before and after values.

New coverage is in `server/tests/integration/audit/test_catalog_audit.py`. These steps need no schema migration. They were not rehearsed with a Redis-delivered worker. The tests call the worker's ingestion function directly.

### Steps 14, 15, 22, 23 and 25 verification (28 December 2026)

Ran the full server suite against disposable PostgreSQL 17 databases. 3,039 tests passed, 20 were skipped and six failed. One Vimo reporting test failed while 19 suites ran in parallel and passes on its own. Five migration tests expected permission codes and a revision head from before permissions were grouped. They are now corrected, and CI runs them.

A live rehearsal used Beat and a separate audit worker on an isolated Redis-compatible broker. Events staged while the worker was stopped were recorded after it restarted, with no loss or duplicates. New coverage is in `server/tests/integration/audit/test_delivery_audit.py`. The type checker's 23 earlier errors are fixed.

### Step 26 verification (28 December 2026)

- **Bridge:** removed the direct writer and the old model import. A unit test fails if application code outside the worker's modules writes `audit_logs`.
- **Database logins:** `vmis_app` cannot add, change or delete history. `vmis_audit` can add and expire it, but not edit it. Running the full suite with only these two roles' privileges showed that the reporting views also needed read access, which is fixed. The remaining 13 failures were tests that change the schema or grants. Those files pass when run as the owner.
- **Producers:** checked the write routes with a probe during the full suite, then read the routes that tests had not completed. Added events for event feedback, automatic event completion, certificate CID checks and PDFs built in the browser. The guide lists [what is still not recorded](AUDIT_LOGGING.md#changes-and-access-without-an-audit-event).
- **Deploy and rollback:** rehearsed on a private PostgreSQL 17 cluster, from the previous release to this one, then to separate logins, back, and forward again. Ingestion and retention cleanup ran under `vmis_audit`. Under `vmis_app` the previous release's direct writes were refused and the change was not saved, so a rollback must return to the owner login first. This rehearsal ran before the four new events and the reporting view grant were added. It ran the services as processes, not in the production containers, and did not check passwords.
- **Final run:** 3,052 tests passed, 20 were skipped and none failed, on the finished code. The client's report tests, lint and type check pass. CI now runs the audit and migration suites.

When finishing a module, update its row, then add a progress entry with the specific events converted or added, the checks run and their results, any remaining gaps, and the next agreed module. Leave underlying business rules and authorization with the owning module.
