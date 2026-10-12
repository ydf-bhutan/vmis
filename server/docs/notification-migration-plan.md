# Notification and Celery migration plan

## Existing behavior to preserve

- User-management invitations and recovery enqueue ACCOUNT_ACTION jobs directly in the caller's transaction.
- Email verification emits email.VERIFICATION_REQUESTED; tokens are derived at render time and never enter queue payloads.
- Organizations, coordinator applications, consent, and memberships emit workflow events. Reviewer fanout and send-time scope checks protect private review details.
- Email jobs have idempotency keys, lease ownership, bounded retries, sender-wide quota reservations, and existing admin retry/cancel APIs.
- The API currently starts an asyncio email polling worker. PostgreSQL holds delivery state; no Celery integration exists.

## Implementation sequence

1. Add Celery/Redis settings and local Docker Redis with persistent storage, loopback binding, no eviction, and health checks. Use JSON-only task arguments and keep credentials/message bodies out of broker payloads.
2. Add shared notification messages, unique recipient receipts, preferences, cursor indexes, and bounded workflow fanout progress. Preserve existing email tables, jobs and `/admin/emails` contracts; add broker publication leases/tokens rather than resetting delivery state.
3. Build NotificationService for in-app/email/both delivery and optional channel-specific email content. Resolve channels/preferences on the server. Keep EmailService as a compatible delivery adapter so existing callers and token checks continue to work.
4. Move workflow fanout ownership to Notifications. A Celery dispatcher writes inbox receipts and email jobs atomically before marking an event processed. In-app processing operates independently of EMAIL_ENABLED. Handle large recipient groups in resumable bounded batches.
5. Publish durable email jobs to Celery using database reservations and small ID/token arguments. Reconcile lost broker publications, claim each job atomically, preserve quota/backoff/suppression, and finalize only matching lease owners. Redis/Celery does not provide exactly-once SMTP delivery.
6. Start managed Celery children and a bounded scheduler with FastAPI in development. Separate the dispatch and email queues so local Windows solo workers do not block inbox processing on SMTP. Production uses standalone Linux workers and Celery Beat, with embedded startup disabled.
7. Add authenticated own-inbox/read/dismiss/preferences/stream APIs, authorized admin sending and queue statistics. SSE uses a short authentication session and releases it before streaming; Redis signals are hints and REST inbox reconciliation recovers missed updates.
8. Connect a shared shadcn notification bell and inbox/preferences page using the current bearer-token API client, account-isolated TanStack Query caches, bounded pagination and authenticated fetch streaming.
9. Render branded, minimal HTML + plain-text emails with escaped content and safe application links. Keep token/challenge validity and reviewer scope rechecks immediately before delivery.
10. Document all APIs and native Bruno workflows; test migration upgrade/rollback, legacy email callers, channel combinations, duplicate/rollback/retry handling, scoped access, live Redis/Celery with synthetic SMTP, and responsive UI.

## Rollout constraints

- Study and plan precede application implementation; this file records the agreed working sequence.
- Existing unrelated workspace edits remain intact. No real users receive validation messages; integration checks use a disposable local database and synthetic SMTP/storage.
- The email package remains the delivery subsystem/compatibility surface while Notifications owns orchestration. This avoids import/API breakage and duplication of SMTP/job state.
- Apply the additive migration to the local development database only after disposable database checks pass. Do not reset SENT jobs or discard pending jobs.
- Native Windows local workers use solo mode as a development convenience; supported production deployment uses Linux workers. Document commands for both modes.

## Completed

All implementation steps above are complete. Migrations 0021/0022 were applied to
the local development database after isolated rollback/upgrade validation. Existing
email job states were preserved. See [implementation and validation](notifications-implementation-report.md)
for executed checks and the remaining production load/provider validation boundaries.
