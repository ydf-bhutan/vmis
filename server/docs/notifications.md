# Shared notifications with Celery and Redis

## Architecture and migration

Notifications owns workflow fanout, in-app receipts, preference policy, real-time hints and Celery execution. The existing `emails` package remains the compatible job/SMTP adapter; old callers, tables, admin endpoints and token/scope checks remain available. Replacing imports throughout authentication/onboarding is unnecessary and would introduce migration risk.

Generic `NotificationService.send` writes common content once, bounded unique receipts and email jobs in the caller's transaction. Workflow events remain a transactional outbox; one dispatcher processes both channels in resumable recipient batches and then marks processing complete. Review requests stay separate in the inbox but share one delayed email per reviewer (`REVIEW_EMAIL_DELAY_SECONDS`); submission receipts are in-app only. Decisions share one email per applicant, and repeated edits to an event share one email per volunteer (`NOTICE_EMAIL_DELAY_SECONDS`). Once a request is decided, withdrawn or cancelled, it is marked read for every reviewer. Event reminders are tracked per volunteer: each is due 24 hours before the event, or at once for later registrations, and one EVENT_REMINDER email covers all of a volunteer's events on that Bhutan date. Cancelled places and events are dropped at send time. Email verification and invitations/recovery retain their specialized templates and derive private tokens only while rendering.

All email families use the shared [email templates](email-templates.md): minimal
VMIS/YDF branding, readable HTML and matching plain text, purpose-specific next
steps, and Bhutan-time expiry. OTPs are single selectable six-digit strings;
custom clipboard buttons are omitted because mail-client scripting support is
not reliable. The preview gallery uses synthetic content and sends no email.

Celery tasks carry IDs and publication tokens. PostgreSQL remains authoritative for pending jobs, idempotency, attempt/lease ownership, quota reservations and terminal state. A short broker reservation commits before Redis publication; failed/lost publication is retried after its reservation expires. Duplicate or stale Celery messages cannot claim a new publication token. Sender-wide rate/daily limits and current recipient/challenge/reviewer checks happen before SMTP. Network sending holds no database transaction.

SSE uses authenticated fetch streaming and a multiplexed Redis subscription per API process. Inbox records are persistent; Pub/Sub is only an update hint. Each connection receives a first hint once its Redis subscription exists, and REST reconciliation recovers missed hints. Streams never end by themselves, so the API needs a shutdown limit (`--timeout-graceful-shutdown`, 20 seconds in production). Queries use account-specific cache keys and keyset pagination; a partial unread index and bounded retention indexes avoid full-history queries. A hint says only whether the recipient's account may have changed (`account`) and how long to spread refreshes (`spread`, in milliseconds, longer for larger audiences). Browsers reload the profile and permissions only for account news, because that request is costly. Slow-client hints coalesce, stream counts are capped, preference queries load on demand, and incoming hints refresh inbox/counts without repeatedly loading preferences.

## Local setup: one API command manages Celery

From `server/`:

```powershell
uv sync
docker compose -f compose.notifications.yml up -d redis
uv run alembic upgrade head
uv run uvicorn app.main:app --reload --timeout-graceful-shutdown 10
```

Redis binds only `127.0.0.1:6379`, uses a persistent named volume, AOF with every-second synchronization, no eviction, and a health check. Do not expose this unauthenticated development service to external networks. Production requires managed/private Redis authentication, appropriate network controls and persistence/availability settings.

The existing `.env` SMTP settings remain in use. New defaults:

```dotenv
NOTIFICATIONS_ENABLED=true
NOTIFICATIONS_WORKER_IN_APP=true
REDIS_URL=redis://127.0.0.1:6379/0
NOTIFICATION_NAMESPACE=vmis
NOTIFICATION_BATCH_SIZE=100
NOTIFICATION_MAX_INFLIGHT=32
NOTIFICATION_PUBLISH_LEASE_SECONDS=120
NOTIFICATIONS_POLL_SECONDS=2
NOTIFICATION_RETENTION_DAYS=180
NOTIFICATION_MAX_STREAMS_PER_USER=5
DB_POOL_SIZE=5
DB_MAX_OVERFLOW=5
```

These are examples. `REDIS_URL` is treated as a secret. The development API starts separate dispatch, maintenance, critical-email, and regular-email workers plus a bounded scheduler. Email workers remain available for settings changes while sending is paused. If a managed worker exits, the API logs `notification_worker_exited` and restarts it with a delay of up to 60 seconds. Start Redis separately. Stop or reload the API to stop or restart its children. A parent watcher exits orphan workers after a forced parent termination, and unfinished database leases remain recoverable.

In-app processing remains enabled when EMAIL_ENABLED is false. Requested email jobs stay durably pending until delivery is enabled, except categories disabled by recipient preferences. EMAIL_ENABLED pauses transport; NOTIFICATIONS_ENABLED pauses reconciliation. Own-inbox history APIs remain readable. No registration/account API waits for SMTP.

The old EMAIL_WORKER_IN_APP setting and old runtime import are legacy compatibility surfaces. Use NOTIFICATIONS_WORKER_IN_APP for the new supervisor. Restart workers/API after changing credentials/settings. Tests skip embedded startup automatically; the isolated test harness uses explicit opt-in for managed-worker validation.

## Separate workers later

Set `NOTIFICATIONS_WORKER_IN_APP=false` in API deployment and supervise these processes separately:

```powershell
uv run python -m app.scripts.notification_worker --queue-group dispatch
uv run python -m app.scripts.notification_worker --queue-group maintenance
uv run python -m app.scripts.notification_worker --queue-group audit
uv run python -m app.scripts.notification_worker --queue-group critical
uv run python -m app.scripts.notification_worker --queue-group regular
uv run python -m app.scripts.notification_worker --beat
```

Run one Beat scheduler per namespace. Dispatch and maintenance have independent running leases. Scheduled retries recover failed reconciliation, and PostgreSQL reservations preserve jobs across broker or worker failures. Account links and verification use `vmis.email_critical` and have reserved publication capacity, dedicated workers, and reserved sender quota. Other email uses `vmis.email`. Beat also sends a heartbeat to each email queue every 15 seconds, and deliveries refresh it while a queue is busy. `/health/worker` and the container health checks use these keys. Maintenance processes certificates, due events and announcements, retention, and file work independently of email dispatch. Each step runs separately: a failure is logged as `maintenance_step_failed` and the rest still run, but the worker only reports healthy after a run with no failures. [Email settings deployment](../../docs/DEPLOYMENT.md#email-settings-and-google-workspace)

Windows uses solo workers as a tested local-development convenience. Celery does not officially support native Windows; supported production uses Linux workers with prefork concurrency. The standalone CLI chooses solo on Windows and prefork on Linux; worker concurrency is configurable. Avoid using thread pools with these tasks: each worker process reuses one async event loop, database pool and SMTP transport. Budget total PostgreSQL connections across API and worker replicas.

`uv run python -m app.scripts.email_worker` forwards to the Celery worker command for compatibility. `--once` submits separate reconciliation and maintenance tasks and exits. Workers drain both queues asynchronously. Deploy Beat separately when embedded API scheduling is disabled.

## Reuse from any module

```python
from app.modules.notifications.schemas import NotificationSend
from app.modules.notifications.services import NotificationService

await NotificationService(db).send(
    NotificationSend(
        type="events.schedule_changed",
        category="EVENT",
        title="Event schedule updated",
        body="The schedule changed. Sign in to view details.",
        recipient_ids=[volunteer.id],
        channels=["IN_APP", "EMAIL"],
        action_path="/dashboard/notifications",
        idempotency_key=f"event:{event.id}:schedule:{revision}",
    )
)
# Commit the business change and notifications together in the caller.
```

For email only, select `channels=["EMAIL"]`; for in-app only, select `["IN_APP"]`. `email_subject`/`email_body` optionally provide different email copy. Leave them unset for shared content. Plain text is escaped into the shared minimal professional HTML template, with a plain-text alternative, stable job-based Message-ID, and optional safe application CTA.

Batch calls are limited to 500 recipient IDs. Use `send_many` with an async recipient iterator for bounded chunks and commit/checkpoint chunks according to the domain's transaction needs. Reuse the same key/content across chunks: recipient and email keys remain unique. Avoid materializing entire user directories or passing huge payloads through Redis. Only active, undeleted system users are eligible; arbitrary external email addresses and raw HTML are not accepted by the notification API.

WORKFLOW/EVENT/RECOGNITION preferences default to both enabled. SYSTEM/account/security messages remain mandatory. Existing scoped review notifications recheck access before email delivery; private reasons, guardian contacts and document URLs are excluded. Destination APIs must independently enforce their domain permissions. Saving notification content does not grant access to its linked resource.

Event notices sent by the events service:

| When | Who | Channels |
| --- | --- | --- |
| Published event edited without approval | Registered volunteers, except the editor | In-app; also email when the name, schedule, place, allowance or service hours change. Description and document edits are in-app only |
| Approved changes applied | Registered volunteers | Same as an edit without approval |
| Proposed changes approved | The person who proposed them | In-app |
| Proposed changes rejected | The person who proposed them | Both |
| Changes to a published event need approval | Event approvers, except the proposer | Both, in the shared reviewer email |
| Event report submitted or resubmitted | Current-stage reviewers, except the submitter | Both, in the shared reviewer email. If the Dzongkhag has no active coordinator who can review, admins are told in-app only |
| Event report withdrawn | Current-stage reviewers, except the submitter | In-app |
| Event report returned for corrections | The person who submitted it | Both |
| Registered for an event | The volunteer | In-app |
| Joined the waitlist | The volunteer | In-app |
| Removed from the waitlist because of a schedule conflict, or no longer eligible | The volunteer | In-app |
| Event cancelled | The organizer and co-managers, except whoever cancelled it. Volunteers get their own notice | Both |
| No longer a manager of an event | The person removed, unless they removed themselves | In-app |
| Coordinator hours submitted | The organizer and co-managers who can verify hours. If there are none, people who manage all events | In-app |
| Coordinator hours verified, returned or not accepted | The coordinator | In-app; also email when changes are needed or they were not accepted |
| Verified service hours removed after an attendance correction | The volunteer, once the correction has stood for an hour | In-app |
| Added to an event team as a contributor or manager | The person added, unless they added themselves | In-app |
| Feedback is open | Volunteers marked present who have not answered, once per event. Sent when attendance is confirmed, up to 14 days after the event | In-app |
| Badge earned | The person who earned it, once per badge | In-app |
| Certificates could not be created | The person who approved the request, once per failed attempt | In-app |
| Certificate request approved | The person who requested it | In-app. Rejections also send email |

Account, role and affiliation notices:

| When | Who | Channels |
| --- | --- | --- |
| Password, two-factor authentication, email address, username or account status changed, account deleted, or a recovery code used | The account owner | Email only; see [email delivery](email.md#dashboard-invitations-and-recovery) |
| Role changed by an administrator | The account owner | Both, cannot be turned off. In-app only until a new email address is confirmed |
| Coordinator assigned, replaced or ended directly by an administrator | Each person affected | Both, cannot be turned off. Approved applications send only the decision |
| Removed from an Organization / Institution | The member | Both, without the reviewer's reason |
| Organization / Institution suspended or active again | Its coordinator, and every active member | Coordinator: both. Members: in-app |
| Testimonial submitted | People who can publish testimonials | Both, in the shared reviewer email |
| Testimonial published, not published or taken down | The person who wrote it | Both |
| Cluster programme report submitted | The Dzongkhag coordinator who can forward it. If there is none, admins, in-app only | Both, in the shared reviewer email |
| Programme report forwarded | The person who submitted it | In-app |
| Programme report reaches administrators | Admins who can open the administrator inbox. Reports sent with a summary share its notice | In-app |
| Reviews waiting about three days | Each reviewer who can still decide them | Both, one combined reminder |

Announcements do not create inbox notifications. The dashboard already shows unread ones in a banner with a count and read tracking.

Schedule, place and allowance are locked while volunteers are registered. Edits to capacity, registration deadline, skills or banner send nothing.

## Database, reliability and retention

Migrations 0021/0022 preserve existing email statuses and payloads, add broker tokens/deadlines/priorities, workflow cursor/count progress, shared messages, recipient receipts and preferences. Unique keys protect message/recipient/email insertion. Cursor order is `(created_at,id)`; no deep OFFSET/total-history count is used for inbox pages. Pool size/overflow, fanout batch size, and in-flight broker limits are configurable.

Database receipts, email jobs and workflow processing are committed atomically per batch. A workflow event that fails unexpectedly is rolled back on its own and retried after 30 seconds, doubling up to an hour. After 10 failures it is marked FAILED/DISPATCH_FAILED. Other events continue meanwhile. Redis loss can delay execution/live updates; the next reconciliation republishes durable pending jobs. Read/dismiss state is recipient-specific and separate from SMTP state. SENT means accepted by SMTP. Exactly-once inbox insertion is enforced by unique keys; exactly-once SMTP recipient delivery cannot be guaranteed across network/commit failure.

Every ten minutes per worker process, bounded indexed cleanup removes receipts/shared content, terminal email records, and processed unreferenced workflow events after the configured retention. Pending/processing jobs and their source receipts/content remain. Sender quota reservations age out after 48 hours. Idempotency keys are scoped to retained records. Audit logs and account tokens have their own lifecycle and are not deleted by notification retention.

Existing `/admin/emails` retry/cancel remains authoritative for email jobs. Inspect `/admin/notifications/stats` for pending workflow age, unpublished hints and email state counts. Monitor growing queue age, failed jobs, worker loss, DB pool pressure, broker availability, and SMTP quota deferrals. Tune with measured workloads; this implementation has functional/concurrency checks, not a production throughput benchmark.

## Verification

Native API contracts/examples are in [Notifications API](../vmis-api-docs/notifications/README.md).

Regression tests run against a migrated disposable local PostgreSQL database with Countries/Bhutan fixtures. Coverage includes channel combinations, idempotency/rollback, owner-only APIs, preferences, late suppression, broker claims, workflow fanout, existing invitation/recovery/verification, email concurrency/quota, managed lifecycle, and actual local TLS SMTP.

`python -m scripts.verify_notification_celery` uses real Redis/Celery, an isolated API/database, synthetic recipients and an opt-in capture transport. It verifies both/in-app/email-only, duplicate protection, five rendered email deliveries, account recovery/verification/workflow templates and live authenticated SSE. Captured MIME/preview and process logs are ignored under `server/tmp/notification-celery/`; no real mail is sent.

Frontend: `pnpm typecheck`, focused lint/format, production build, and `node scripts/verify-notifications.cjs` with existing local Playwright/Chrome. Browser fixtures cover bell/inbox/preferences at 320/768/1440, overflow, safe text rendering, cursor loading, read/unread/dismiss, mutation failure recovery, category preferences and empty state. Authentication/API data in browser fixtures is synthetic; backend live tests independently verify Redis/SSE.
