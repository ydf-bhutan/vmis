# Audit log history and retention

See the [audit logging rollout plan](AUDIT_COVERAGE_PLAN.md) for the worker architecture and module-by-module progress.

## Coverage review

Audit entries travel from domain services or Celery through the existing PostgreSQL `audit_logs` table. The audit API loads bounded pages and a single-event projection under `audit_logs.read`. The dashboard uses these projections for the table, event detail, and CSV. CSV downloads now call a separate endpoint that also requires `audit_logs.export`. Retention policy, preview, and run status require `audit_logs.retention.manage` and contain no actor or target identities.

The dedicated Python module is `app.modules.audit`. Audit-log CSV issuance, retention policy changes, cleanup outcomes, selected audit API failures, Organizations / Institutions, Service Hours, Events, Files, Reports, Authentication and User accounts stage their snapshots with `capture(db, ...)` in PostgreSQL. The caller controls its transaction. The separate audit worker promotes committed outbox rows into `audit_logs`, using the staged event ID and UTC timestamp. API reads and CSVs reflect processed events, typically within a scheduler tick. Domains awaiting their rollout pass use the existing writer.

| Action | Previous capture and confirmed gap | Implemented coverage and verification |
| --- | --- | --- |
| Password sign-in and MFA sign-in | Session and last-login data existed, while successful and failed attempts did not appear in audit history. | Committed sign-ins write verified account snapshots. Restricted failures write safe HTTP reason codes independently, with unknown actors until credentials establish identity. Checked session integration and real browser sign-in history. |
| Password changes, resets, invitations, MFA, and logout | Password change and authenticator changes used the onboarding audit writer. Token-based resets and revocation lacked equivalent events. | Preserved transaction-bound events and added token-based password changes, queued account links and session revocation. Recovery requests with no verified requester use an unknown actor. Refresh rotation stages a SESSION_REFRESH event in the transaction that replaces the token hash. Admission refusals before routing stay in telemetry. |
| Volunteer registration, managed accounts, and deletion | Managed create/update recorded field names. Retained account deletion recorded IDs, status and a written reason. Reads resolved identity live. | Account creation, managed identity/role/status changes, and deletion have historical names, emails and stable IDs. Deletion records the pre-delete status and a safe code. The original reason stays on the retained account. Tested rename and physical removal, retained deletion, rollback and direct API permissions. |
| Role and permission administration | The dedicated permission update wrote added/removed codes. Other role lifecycle changes lacked audit rows. | Create, update, activation/deactivation and delete record the role and allowlisted changes. Permission changes retain their existing code deltas. |
| Privileged settings | Email and some programme settings recorded changed field names or new values. | Event, onboarding, email and retention settings record approved before/after values or changed-field names. SMTP credentials and sender identities are omitted from audit changes. Vimo credential changes retain field names. |
| Approvals and rejections | Membership, consent, portfolio and coordinator workflows used audit/outbox. Event publication and event change reviews had their own history without a shared audit entry. | The shared writer records event-time records and applicable Organization / Institution or location context. Event reviews now emit committed transitions. A successful rejection is an applied decision with a succeeded outcome. |
| Sensitive files and export | File capability issuance wrote operational logs. Audit CSV was generated in the browser with read access. | Private file and selected protected evidence flows write capability-issuance events after authorization and storage checks. Audit CSV checks both permissions, redacts the same fields as detail, escapes formulas and records each issued export. Event participant, event feedback, event report and overall feedback exports record issuance. Actual object transfer happens outside the API and requires storage telemetry if needed. |
| Cleanup | No audit retention policy, schedule, or durable history. | Opt-in policy, bounded UTC scheduling, version conflicts, durable run status and strict cutoff. Rehearsed the migration with pre-existing audit rows and a Redis-delivered cleanup task. |

Evidence coverage is explicit at each service call. A stable ID remains available where a historical label could not be captured. Ordinary file reads and denials outside the selected security routes still rely on their domain or infrastructure logs. The audit API does not project live identity over historical gaps. For account events it offers a live link only after checking current directory permission and record scope. Other resources use their historical labels and identifiers.

### Organizations / Institutions

| Workflow | Previous evidence | Worker-backed evidence |
| --- | --- | --- |
| Registration requests | Action, status and reference. A lookup mismatch left the proposed name unavailable. | Event-time proposed name, type and location. Proposal edits capture changes to identifying fields. An approval records the resulting Organization / Institution ID, and a new record created by approval references its source request. Existing notification topics and review history are preserved. |
| Memberships | Status transitions and membership/Organization / Institution references. Some actions only recorded their action code. | Event-time member name and Organization / Institution scope, before/after membership state and version, prior primary membership reference when replaced, and an automatic flag when policy activates a new membership. |
| Organizations / Institutions and types | Names, lifecycle action codes, changed field names and limited pre-deletion state. | Snapshots and approved before/after values for identifying fields, status or activation. Deletion retains the last name and relevant state. Contact details and private document data stay out of the audit changes. |

Old events with missing snapshots display **Unavailable**. This pass uses the existing outbox migration. Step 4 covers protected evidence access.

The [audit API tests](../server/tests/integration/audit/test_organization_audit.py) verify the retained proposal name and actor identity, member state and scope, privacy exclusions, and Organization / Institution and type deletion history. The [membership concurrency test](../server/tests/concurrency/onboarding/test_membership_review_concurrency.py) verifies that competing reviews stage one event and produce one final row.

The broader audit and onboarding run finished with 235 passed, one skipped because Bruno was unavailable, and one failure. The existing public onboarding options test omits `allow_public_registration`, a field already declared and returned at the branch baseline.

### Service Hours

| Workflow | Previous evidence | Worker-backed evidence |
| --- | --- | --- |
| Event-level credit adjustment | The event's current credited amount and history for any affected participants. | The event, actor, previous/new credited amount, and number of participant records credited by that save. Saving the same amount produces no additional event-level adjustment. |
| Participant verification, rejection and revocation | The retained Service Hours action and its note. | Participant, registration ID and event title, before/after recorded and verified amounts, status, source, and a safe reason code. Attendance paths record one Service Hours event for each material credit change. The Events pass can link or correlate these entries when it records attendance decisions. |
| Coordinator contributions | Versioned contribution history with its review feedback, description and time ranges. | Assignment, event management grant/revocation, submission, resubmission, and review decisions. The audit retains before/after duration, interval count, status, version and event management access. The contribution's domain history retains the full time ranges and review text. |

Event management revocation is an existing access change. A general manual per-participant balance editor and a coordinator verified-credit revocation workflow are outside the supported service-hours operations. The Events pass covers credit configuration changes made through the general event and schedule editors. Private notes, comments and individual time ranges stay out of the central audit payload. No schema change is needed beyond the existing audit outbox migration.

Verification included 10 focused unit tests, a PostgreSQL run with eight passed and one existing overlap badge assertion failure, and a separate passing contribution audit lifecycle test. The disposable Redis rehearsal promoted a participant credit and revocation and preserved the original event title after a rename.

### Events, files and report exports

Event edits record the names of changed fields, affected schedule boundaries and session counts. Attendance decisions target the registration or record a batch of affected registration IDs. The request correlation ID connects an intervention to any resulting Service Hours entries. Attendance notes, feedback answers, private meeting links and report narratives stay in their respective domains.

File evidence identifies the file and purpose. The service records verification, validation rejection, promotion, selected sensitive metadata reads, private link issuance, soft deletion and successful purge. Storage cleanup retries produce a purge entry only when the purge marker commits. Protected programme PDFs and report attachments use the file service for issuance.

Report endpoints stage REPORT_EXPORT_ISSUED after authorization and response preparation. For streaming responses this records issuance before the first byte. The event includes the report kind and format. Saved reports use the source record ID. Overview and filtered collections use the report_export target. The audit excludes filter text and generated document content.

Event report transitions also write `event_report_actions` in the same transaction. The report page reads that table, so its timeline does not depend on audit ingestion or retention.

### Account history

Managed edits capture permitted changes in identity and role assignments. Personal profile events include changed field names. The audit preserves the account name and email at the time of the event. Account deletion snapshots the target before deactivation. Sign-in failures use a separate short transaction, and unverified identity claims stay out of the actor snapshot. Recovery, refresh and MFA records exclude secrets, codes, token hashes and challenge payloads.

## Data and operations

- Apply Alembic revision `20261220_0173` through the existing database release job before rolling out the API, frontend, Beat, and maintenance worker. For a supervised deployment, run `uv run alembic upgrade head` from `server/` against the confirmed target after taking a protected backup. Schedule the upgrade for a window that can tolerate the audit table's schema and index locks. The migration leaves legacy values and IDs intact, removes the actor foreign key, and adds nullable snapshots. Account deletion and anonymization cannot cascade into audit rows. An actor ID cleared before this release is unavailable.
- Apply `20261220_0174` before deploying the outbox producers. Replace the maintenance worker to move cleanup off that process. Start the dedicated audit worker and refresh Beat from the same release before rolling out the API. The audit worker consumes `<namespace>.audit_ingest` and the existing `<namespace>.audit` queue.
- Beat signals ingestion every five seconds and checks for cleanup every minute. Redis carries task signals. Ingestion claims up to 100 ready rows per transaction with PostgreSQL row locks, inserts by event ID and consumes the outbox rows atomically. Even after a broker outage, Beat resumes scanning PostgreSQL. Eligible lock or statement timeout retries use bounded backoff. Malformed events and exhausted retries stay in the restricted outbox. This keeps them available for investigation.
- `GET /api/v1/admin/audit-log-settings/ingestion` reports pending, retrying and failed counts and the oldest pending timestamp under `audit_logs.retention.manage`. Alert on sustained backlog age and any failed row. Use sanitized worker messages and the event ID to diagnose failed items. After correcting the cause, an authorized operator can requeue a valid payload with the same ID by resetting `failed_at`, `failure_code`, `attempts`, and `available_at` in a controlled database transaction. Preserve original evidence and follow the incident handling policy for invalid payloads. Treat the outbox and its backups as restricted audit data.
- When cleanup is due, the audit worker stores a fixed UTC cutoff, deletes only final rows strictly older than it in batches of 500 and commits progress with each batch. PostgreSQL serializes batches and policy changes. Retry or process loss resumes the saved run. A changed policy stops the prior run between batches. The run totals and outcomes survive cleanup. Pending and failed outbox records remain available. An older event promoted after cleanup becomes eligible on a subsequent run under the effective policy.
- Check the deployed role grants. The migration grants the two new permissions to the built-in administrator role. Read, export, and retention management are separately assignable. Settings offers hourly, daily, and Monday schedules in UTC, with 7–3,650 days supported and 365 days shown with cleanup paused on a fresh installation. Preview is a point-in-time estimate. Verify the cutoff, run activity and deleted count on staging before enabling automatic deletion.
- If an API rollback is needed, pause cleanup first and retain the additive schema. Keep the audit worker and Beat running until committed outbox entries drain. Revision `20261220_0174` refuses downgrade while the outbox contains evidence. Recovery of already purged entries requires a protected backup and organizational approval.
- Treat actor names, emails, target references, CSV files, run records, and database backups according to YDF's restricted-data policy. The UI and CSV exclude credential values, signed URLs, raw bodies, free-form reasons, and private contents. Request IDs are generated by the API. No client IP collection was added to the audit table. After an audit-write failure on a successful mutation, the business transaction rolls back. Failure recording uses a separate bounded transaction and emits a safe operational error if PostgreSQL cannot store it. Pre-routing rate-limit rejections stay in the admission telemetry so refused traffic does not generate database writes.
- YDF needs to approve the retention duration, who may review or export PII, export storage and disposal, backups, incident holds, the handling and disposal of quarantined outbox items, and any distinct privacy-erasure procedure. There is currently no per-event legal hold policy. Pause cleanup before an investigation or hold that requires preserving entries, including entries already past the proposed cutoff. Set a policy for longer retention of aggregate cleanup summaries, which the job itself preserves.

OWASP's event attributes and sensitive-data guidance informed the actor, target, outcome, timestamp, correlation, safe reason codes, and field allowlists. NIST's final SP 800-92 informed the log lifecycle, access, retention and operational monitoring. The revision 1 draft informed the planning questions about ownership, use and disposal. [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) · [NIST SP 800-92](https://csrc.nist.gov/pubs/sp/800/92/final) · [NIST SP 800-92 revision 1 draft](https://csrc.nist.gov/pubs/sp/800/92/r1/ipd)

## Foundation verification

- **Backend:** 995 passed across audit, account deletion, notification workers and authorization contracts. The repository-wide route inventory check failed because four existing Email Settings routes are absent from its snapshot. All seven audit route declarations matched. The test run emitted 19 warnings, including asyncpg cancellation warnings. Scoped Ruff, mypy and production Compose validation passed.
- Upgraded a separate disposable database from `20261220_0173` to `20261220_0174`. The legacy entry survived with its original ID and unavailable snapshot. Downgrade was rejected with a non-empty outbox.
- With independent worker and Beat processes on isolated Redis, a committed event became visible after the worker restarted following downtime and an expired scheduler signal. A separate broker rehearsal processed cleanup, preserved the unexpired row and retained the cleanup event and deleted count.

## Historical dashboard and retention verification

- **Focused backend:** 33 passed across audit and account deletion integration tests and scheduler reliability tests. PostgreSQL cases covered stable actor and target IDs after physical removal, pre-deletion state, legacy rows, redaction, scoped access, independent sign-in failure evidence, policy conflict, cutoff equality, lock contention and retry after a failed batch. The run emitted five asyncpg cancellation warnings.
- **Broader backend:** 105 passed and two event tests failed. Both failures reproduced against the baseline checkout. One expects a public event response without `banner_theme`. The other expects overlapping contributions to leave the test badge list empty.
- **Backend units:** 1,338 passed. All 11 failures reproduced against the baseline checkout in coordinator assignment and volunteer enrollment tests that reference removed helpers.
- **Frontend:** 25 Vitest tests passed across navigation and settings. Four Playwright tests passed against the real API and disposable PostgreSQL in desktop and mobile Chromium. These covered keyboard operation, preview and versioned saves, saved state after reload, audit list and details, and unauthorized direct calls. A component test checked last-run failure and retry guidance.
- **Migration and broker rehearsal:** Upgraded a disposable PostgreSQL 17 database from `20261220_0172` to `20261220_0173` with two legacy rows. Both rows and their actor reference survived the migration. Beat's enqueue path and a Celery worker on isolated Redis processed a due cleanup. The worker removed one expired row, kept the recent row and original user, and wrote one successful run with a deleted count of one.

Run the focused backend checks from `server/` with a guarded, migrated `TEST_DATABASE_URL` and reference geography. Run the browser spec from `client/` with an empty, guarded `vmis_test_e2e_<suffix>` database. [Test environment setup](TESTING.md)

```powershell
uv run pytest tests/integration/audit tests/integration/users/test_user_deletion_integration.py tests/unit/notifications/test_worker_reliability.py -q
pnpm exec vitest run features/dashboard/lib/navigation.unit.test.ts tests/integration/audit-logs
pnpm test:e2e audit.spec.ts --project chromium --project mobile-chromium
```
