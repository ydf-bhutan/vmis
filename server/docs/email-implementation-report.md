# Google SMTP email delivery implementation

Implemented under `server/`; frontend and local `.env` files were not changed.
Setup, settings, API contracts and operational semantics are in [email.md](email.md).
The API now manages a background worker when EMAIL_WORKER_IN_APP=true (default)
and EMAIL_ENABLED=true. Its lifecycle is verified for nonblocking startup, disabled
mode, graceful cleanup and timeout cancellation. The standalone CLI remains available.

## Implementation

- `app/modules/emails/` preserves models/schemas/repositories/services/routers layers.
  EmailService validates and queues templates in the caller's transaction; it never
  blocks API requests on SMTP or commits another module's transaction.
- `app/integrations/email/` provides EmailTransport and the async aiosmtplib adapter.
  Google presets are mandatory STARTTLS/587 or TLS/465, certificate validation,
  bounded reusable connections and an overall timeout. Credentials use SecretStr;
  authentication/provider errors become fixed codes.
- `email_jobs` persists template context, unique idempotency key, recipient, state,
  attempts, scheduling, lease ownership and SMTP acceptance timestamp.
  `email_send_reservations` enforces shared rolling sender budgets and expires
  operational reservations after 48 hours. Job/history records are retained.
- `workflow_events` gains processed_at, dispatch_status and dispatch_error_code.
  The dispatcher commits recipient fanout and its marker together. Unsupported
  audit events become IGNORED; invalid event payloads become FAILED.
- `app/scripts/email_worker.py` is a separate supervised worker with bounded batches,
  SKIP LOCKED claims, lease recovery, exponential retry/jitter, quota deferral and
  graceful shutdown. Parent-event locking prevents concurrent completion from
  missing the all-SENT update. Rate-limited workers pause instead of walking a large
  queue and rescheduling every job.
- Verification tokens are derived only while rendering; job/outbox payloads contain
  challenge IDs, not tokens. Current owner/email/hash/expiry/consumption are checked
  before sending. Verification expiry is displayed in Asia/Thimphu time.
- Organization, coordinator, consent and affiliation outcomes use current owner
  addresses. Review-required recipients are selected using existing RBAC/scope
  rules; permissions, assignment state and pending status are rechecked at send
  time. Messages omit guardian details, private files/URLs and free-text reasons.
- Admin-only list/stats/retry/cancel APIs expose delivery metadata, with new
  emails.read/manage permissions granted to ADMIN by idempotent seeding. There is
  no public arbitrary-send endpoint. Retry/cancel are audited and preserve records.
- UTC JSON worker logs contain job UUID/state/fixed error code rather than mail
  content, recipient addresses, provider replies, tokens or credentials.

## Migration and client assets

Migration `20261006_0006_durable_email_delivery.py` follows the onboarding migration.
Only the local disposable database was upgraded. The guarded verifier refuses
populated email tables/event dispatch markers before downgrading and re-upgrading.

Native Bruno Emails folder: `server/vmis-api-docs/emails/`, four documented Admin
requests. Existing Onboarding environment includes email_job_id. Postman Emails
folder is appended to the existing `VMIS_Files.postman_collection.json`; Files and
Onboarding requests are preserved. Generators retain these extension folders.

## Verification

| Check | Result |
| --- | --- |
| Full backend suite | **216 passed, 1 skipped**, with two existing dependency deprecation warnings. The skipped case is live RustFS. |
| New delivery tests | 22 passed, including managed API lifecycle, independent PostgreSQL sessions and real local TLS SMTP. |
| Mypy | 207 application sources passed. |
| Focused Ruff | Changed implementation, migration, helpers and tests passed lint/format. |
| Alembic | Upgrade, guarded empty email downgrade/re-upgrade and metadata check passed. |
| Seeds/startup | RBAC command executed twice; temporary TCP API started/stopped, Admin email list/stats returned 200 and anonymous access returned 401. QA account removed. |
| Native clients | Four Emails requests accepted by native Bruno converter/schema; scripts compile in Bruno and Postman. Existing 102 Onboarding and 47 Files requests remain validated. |

Tests cover queue idempotency/rollback, HTML escaping and MIME alternatives, stable
Message-ID, SMTP retry/backoff and sanitized auth failure, Admin authorization and
safe metadata, shared quota denial without attempt consumption, stale leases and
attempt exhaustion, verification token secrecy/stale challenge suppression, scoped
reviewer fanout and revalidation. Two independent database sessions claim different
jobs, reserve shared quota atomically and complete fanout reliably. A local trusted
certificate SMTP server exercises actual TLS, authentication, MIME transmission
and connection reuse; a separate test verifies mandatory Google STARTTLS parameters.

## Operational boundaries

EMAIL_ENABLED defaults to false until a sending mailbox/app password/From address
is configured. After migration/seeding, use the API-managed worker or the standalone
command. No real Google credentials were provided or used, and no
real external email was sent. SMTP acceptance is not inbox placement or a read
receipt. SMTP/PostgreSQL do not share a transaction, so an acceptance/crash ambiguity
can produce a duplicate; exactly-once recipient delivery is not promised.

Multiple workers improve resilience/concurrency while sharing the mailbox budget.
They do not raise Google's sending limits. Defaults of 20 attempts/minute and
400/rolling day are application budgets; verify the account's actual policy. The
transport abstraction can accommodate a different delivery provider when volume
requirements exceed the chosen mailbox's capability. Live Google delivery and
production load/deployment testing remain operational checks.
