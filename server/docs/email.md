# Reusable email delivery with Google SMTP

Delivery runs through the shared Notifications Celery workers and Redis. Existing
EmailService, job state, SMTP configuration, quotas, templates and Admin APIs remain
compatible. See [notifications.md](notifications.md) for channel selection, reuse,
retention, queue recovery and production deployment.

VMIS uses a durable PostgreSQL email outbox and Celery workers. API requests
record workflow events without waiting for SMTP. Workers atomically dispatch events
to validated templates, claim jobs with `FOR UPDATE SKIP LOCKED`, and send through
pooled, certificate-verified Google SMTP connections. SMTP transport is behind the
`EmailTransport` Protocol, so another provider can be introduced without changing
domain services or queue semantics. All implementation lives under `server/`.

## Google setup

Use a dedicated Gmail/Google Workspace sending account. Enable 2-Step Verification
and create an [app password](https://support.google.com/accounts/answer/185833?hl=en).
Use that app password, not the normal account password. Workspace policy or Advanced
Protection can make app passwords unavailable; use your organization's approved
Google SMTP configuration in that case. Keep credentials in local `.env` or deployment
secrets and never paste/export them into API collections.

Google SMTP supports `smtp.gmail.com`, STARTTLS on 587 or implicit TLS on 465.
Both modes require encryption and certificate verification in this implementation.
See Google's [SMTP setup guidance](https://support.google.com/a/answer/176600?hl=en).
The From address must be the sending mailbox or an approved send-as alias.

Set these values in `server/.env` locally:

```dotenv
EMAIL_ENABLED=true
NOTIFICATIONS_WORKER_IN_APP=true
REDIS_URL=redis://127.0.0.1:6379/0
EMAIL_SMTP_HOST=smtp.gmail.com
EMAIL_SMTP_PORT=587
EMAIL_SMTP_SECURITY=STARTTLS
EMAIL_SMTP_USERNAME=your-sending-account@gmail.com
EMAIL_SMTP_PASSWORD=your-google-app-password
EMAIL_FROM_ADDRESS=your-sending-account@gmail.com
EMAIL_FROM_NAME=VMIS
EMAIL_REPLY_TO_ADDRESS=info@bhutanyouth.org
```

The shown addresses/password are placeholders. Copy the app password without its
display grouping spaces. For port 465, set `EMAIL_SMTP_SECURITY=TLS`. Missing
credentials, invalid Gmail port/security combinations and insufficient lease time
fail settings validation without printing the secret value.

Replies go to `EMAIL_REPLY_TO_ADDRESS` (default `info@bhutanyouth.org`), which can be changed in
**Email Settings**; clear it there to use the From address. Every message is marked
`Auto-Submitted: auto-generated` so out-of-office replies are not sent back. Bounces still are.

From `server/`:

```powershell
uv sync
docker compose -f compose.notifications.yml up -d redis
uv run alembic upgrade head
uv run python -m app.seeders.seed_rbac
uv run uvicorn app.main:app --reload
```

With `NOTIFICATIONS_WORKER_IN_APP=true` (the default in development), the API starts
managed Celery child processes and schedules reconciliation. With Redis running,
**the Uvicorn command is enough for local development**. Workers stop on API
shutdown/reload; database leases recover interrupted deliveries. The former
`EMAIL_WORKER_IN_APP` setting is retained for configuration compatibility and no
longer controls startup.

In production, supervise the dedicated worker groups and Beat described in the
[deployment guide](../../docs/DEPLOYMENT.md#email-settings-and-google-workspace).
The standalone command without a group can support local development:

```powershell
uv run python -m app.scripts.notification_worker
uv run python -m app.scripts.notification_worker --beat
```

`EMAIL_ENABLED=false` pauses SMTP while in-app processing continues. The legacy
`app.scripts.email_worker` command forwards to the shared worker. `--email-only`
consumes only email queues and still needs a dispatcher and Beat. `--once` submits
reconciliation and maintenance tasks before exiting. Allow shutdown
time greater than the SMTP timeout. Windows uses solo workers for development;
production workers use Linux prefork. Do not run Beat with the managed API scheduler.

## Verification and workflow integration

The existing authenticated `/api/v1/auth/email-verification/request` endpoint records
`email.VERIFICATION_REQUESTED`. The worker creates one email job per event/recipient,
generates the token only while rendering, and checks current user, email, expiry,
consumption and the stored hash. Changed, replaced, expired or consumed challenges
are suppressed before SMTP. Tokens never enter job context, outbox JSON, logs or
Admin API responses. Email includes the verification token/reference; confirm using
the existing `/auth/email-verification/confirm` API with the account's bearer token.
The registration pages now verify email inline with the actual emailed token.
The development debug-token setting stays
disabled by default and remains forbidden outside development.

Review outcomes (approved, changes requested, rejected and similar) enqueue emails to
the current account owner. Submitted and resubmitted receipts,
cancellations by the owner, entries published without review and automatic affiliation
approvals are in-app only.
Review requests wait REVIEW_EMAIL_DELAY_SECONDS (default 600), so everything submitted
to a reviewer in that time shares one REVIEW_DIGEST email. Items already decided are
left out, and an email with nothing left is cancelled. Review-required events
fan out to eligible reviewers using current permissions, roles, assignments and
the existing configurable consent/proposal scope rules. Candidate selection is
narrowed before fetching permissions, and authorization is checked again at send
time. Completed submissions and revoked assignments suppress obsolete review notices.
Messages contain status/reference information; guardian contacts, document contents,
private download URLs and reviewer free-text reasons are excluded. Users sign in
to see those protected details.

A request that has waited about three days gets one REVIEW_REMINDER, in-app and by email.
Items become due together at 9 AM Bhutan time, so each reviewer gets one combined reminder
listing what still needs their decision. Each request is reminded once; a resubmission
starts again. Requests older than 30 days, and event reports that no coordinator can
review yet, are skipped.

Decisions wait NOTICE_EMAIL_DELAY_SECONDS (default 600) and share one DECISION_DIGEST
email per applicant, listing only the latest decision on each submission. Repeated
edits to one event share one EVENT_UPDATE email in the same way, except changes to
the date or place, which are sent at once.

Email priority is 2 for account email, which has its own queue and reserved quota, 1
for urgent news (event cancelled, date or place changed, a waitlist place opened) and
0 for everything else. Urgent email goes first but still counts towards the regular
quota. Event emails are checked again before sending. They are cancelled with
EVENT_NOTICE_NOT_CURRENT when the event is over or cancelled, or the volunteer no
longer holds the place. A cancellation is sent until the event's planned end.

New events submitted for approval (`event_submission`), changes to published events
(`event_change`), certificate requests (`certificate_request`), event reports
(`event_report`) and public coordinator profiles (`public_profile`) use the same review
path: the people who can review them are told in-app and through the shared digest,
never about their own submission. When a Dzongkhag has no active coordinator to review
an event report, admins are told in-app only, because they can assign one but cannot
review the report.

Unsupported audit topics are marked IGNORED rather than emailed indiscriminately.
Malformed known events are marked FAILED/INVALID_EVENT. Other failures are
retried up to 10 times, then marked FAILED/DISPATCH_FAILED. Email managers are
alerted when events fail or wait more than 10 minutes. The dispatcher commits its
fanout jobs and event marker together; a crash before commit rolls both back.
`processed_at` means fanout was processed. `delivered_at` is set only when all of an
event's own jobs have been accepted by SMTP. Review-required events and decisions leave it unset
because their emails are shared. It does not prove inbox placement or that
the recipient read the message. Cancelled/failed jobs leave delivered_at unset.

## Reuse from another backend module

Use the service inside the caller's database transaction:

```python
from app.modules.emails.schemas import EmailEnqueue
from app.modules.emails.services import EmailService

job = await EmailService(db).enqueue(
    EmailEnqueue(
        recipient_email="recipient@example.com",
        recipient_user_id=recipient.id,
        template_name="TRANSACTIONAL",
        context={
            "subject": "VMIS update",
            "text": "Your request has been processed. Sign in to view details.",
        },
        idempotency_key=f"request:{request.id}:processed:{recipient.id}",
    )
)
# The domain service commits its complete transaction after all its work succeeds.
```

EmailService validates recipient/template/context, flushes an idempotent insert,
and does not commit or contact SMTP. Repeating the same key/content returns the
existing job; using a key for different content is rejected. Reusable template
inputs are TRANSACTIONAL (subject/text/optional trusted HTML), EMAIL_VERIFICATION
(challenge/user UUIDs only), ACCOUNT_NOTICE (kind and time only), WORKFLOW_NOTIFICATION (event UUID only) and
REVIEW_DIGEST (event UUIDs, queued through `queue_review_emails`). `grouping.py` queues the grouped templates, including DECISION_DIGEST and EVENT_UPDATE. Extend
schema, registry and renderer together for future templates. Subjects reject header
control characters; generated HTML escapes plain text. Supply raw HTML only from
trusted application templates. Do not put credentials or verification tokens in
generic job payloads. Private attachments require separate domain authorization and
are not included in these notification templates.

## Reliability and scaling

Jobs move PENDING → PROCESSING → SENT, or back to PENDING after a transient failure.
Permanent errors/exhausted attempts become FAILED; stale/unauthorized notifications
become CANCELLED. Leases recover crashed jobs. Each worker claims only the number of
messages it can immediately process. Completion checks the lease owner; parent-event
locking makes concurrent fanout completion reliable. No SMTP network wait holds an
open database transaction. SMTP connections are reused but each handles one message
at a time, with parallelism provided by separate pooled connections.

Exponential retry delay starts at 30 seconds, includes jitter and is capped at 3600
seconds, with ten attempts by default (about three hours). An unreachable server,
authentication failure, rejected sender or Google sender throttling defers the job
without using an attempt and pauses that sender across replicas. The next retry uses
a single probe lease. Once connected, a failure counts against that message, so one
bad email cannot block the queue. Operational failures use fixed error
codes rather than remote SMTP replies, which can contain addresses or secrets.
SMTP timeouts bound the whole connect/auth/send attempt to 30 seconds; the lease
default is 120 seconds and must exceed twice that timeout.

All replicas share PostgreSQL quota reservations keyed by SMTP host and login
mailbox, or by From address for IP relay. An advisory transaction lock serializes reservation checks for that sender.
Defaults allow 20 attempts in a rolling minute and 400 in a rolling 24 hours; denied
jobs defer until capacity is available without consuming a job attempt. The regular
email worker cannot spend reserved account-email capacity. Reservations
count unsuccessful sends conservatively, except attempts that never connected, and are cleaned after 48 hours. Use the
same canonical login account and database on every replica. External mail activity
is outside this budget, so leave capacity for it.

Every minute the dispatcher checks for a paused sender, a stalled queue, turned-off
delivery, long waits at the sending limit and recent failures. It logs
`email_delivery_problem` and notifies active users with `email_delivery.manage`
in-app, at most once per problem every six hours. Rejected recipient addresses do
not raise an alert.

Horizontal workers improve processing concurrency and resilience; they do not
increase Google's mailbox quotas. Google's [personal Gmail sending limits](https://support.google.com/mail/answer/22839?hl=en)
and [Workspace limits](https://support.google.com/a/answer/166852?hl=en) still apply.
Adjust budgets to the actual account policy. The 400 default is a conservative
application budget, not a statement of Google's limit. For much larger volumes,
the transport abstraction permits a provider appropriate to the expected workload.

SMTP has no transaction shared with PostgreSQL. If SMTP accepts mail and the worker
crashes before recording SENT, recovery can resend it. Stable job-based Message-ID
and unique queue keys limit ordinary duplication, but **exactly-once recipient
delivery is not guaranteed**. Google does not promise deduplication by Message-ID.

## Administration and monitoring

The communication role grant includes the job inspection and recovery permissions
below. SMTP configuration and quota settings require the separate `email_delivery.manage`
permission and are available under **Settings → Email Settings**.

| Operation | Permission | Behavior |
| --- | --- | --- |
| GET /api/v1/admin/emails?status=PENDING&page=1&page_size=20 | emails.read | Bounded job metadata; no bodies, contexts, tokens or credentials. |
| GET /api/v1/admin/emails/stats | emails.read | Counts, oldest queued/outbox timestamps and delivery-enabled flag. |
| POST /api/v1/admin/emails/{job_id}/retry | emails.manage | FAILED only; resets attempts/backoff and rechecks validity before sending. |
| POST /api/v1/admin/emails/{job_id}/cancel | emails.manage | PENDING/FAILED only. PROCESSING/SENT cannot be recalled; 409. |
| GET/PUT /api/v1/admin/email-settings | email_delivery.manage | Read or save versioned sender settings. Passwords are write-only. |
| GET /api/v1/admin/email-settings/quota | email_delivery.manage | Worker reservations, queue totals, sender pause and ready critical-email age. |
| POST /api/v1/admin/email-settings/reset | email_delivery.manage | Remove the stored overrides and restore deployment defaults. |
| POST /api/v1/admin/email-settings/test | email_delivery.manage | Queue one test to the signed-in person's own address. No recipient can be chosen. 409 when email is off; 429 within a minute of the last test. |
| GET /api/v1/admin/email-settings/test/{job_id} | email_delivery.manage | Status of your own test only, with any problem in plain words. |

**Settings → Email Settings** shows failed emails with the person's name, what the email was
and why it failed, with Retry. `services/labels.py` holds that wording: add an entry for every
new template and error code (a unit test checks this). People with only `emails.read` see the
failed list and nothing else on that page.

There is no public arbitrary-send API and no hard-delete job API. Retry/cancel actions
are audited. Failed jobs remain available for operator inspection and retry after
fixing configuration or a permanent recipient problem. Dispatch failures are visible
in outbox counts; inspect/fix the corresponding internal event before reprocessing.
Workers emit JSON logs containing UTC timestamp, job UUID, state and fixed error
code. Alert on FAILED jobs, failed outbox dispatch and growing queue age. Neither
readiness nor these APIs log in to Google or expose SMTP configuration.

Native Bruno **Emails** requests are in the existing `vmis-api-docs` collection;
Postman **Emails** is appended to the existing Files collection. Use the existing
onboarding environment/Admin login; `admin_token` and `email_job_id` are local/runtime
variables. Review actions use no JSON body. Setup and failure codes are in request Docs.

## Verification boundaries

Automated tests cover durable enqueue/rollback/idempotency, SMTP retry/failure,
token secrecy/current-challenge suppression, scoped reviewer fanout/revalidation,
shared quotas and leases, Admin access, and independent-session concurrency.
A local certificate-verified TLS SMTP server exercises real authentication/MIME/send
and connection reuse. Real Google credentials/account delivery, quotas, spam placement,
and production deployment are not claimed as validated. The Celery migration also
has real Redis/HTTP/SSE validation with captured emails; see
[notifications.md](notifications.md) for current setup and validation boundaries.

## Dashboard invitations and recovery

Dashboard account links use the same PostgreSQL queue and Gmail transport. The
`ACCOUNT_ACTION` template stores only the account-action UUID. It derives the
one-time token when sending, validates ownership, account status, expiry and use,
and suppresses stale jobs. Existing randomly generated invitation/recovery
links remain valid until they expire, are consumed or are replaced.

Security changes send an `ACCOUNT_NOTICE` through `queue_account_notice`: password
changed or reset, two-factor authentication turned on or off, a recovery code used to log
in, email address or username changed by an administrator, and account deactivated,
reactivated or deleted (by an administrator or its owner). It uses the account queue and
reserved quota, ignores notification preferences, and contains no password, code or
sign-in link. Email normally goes only to an active account at its current address.
There are three exceptions: a deactivated account is told that it was deactivated, a
deleted account is told that it was deleted (its other waiting email is cancelled), and
the previous address is told that it was replaced, if its owner had verified it. The new
address is never shown there. People who never joined are not told.

Create User commits the pending account, token hash and email job together. A
successful API response means **queued**, not delivered. With EMAIL_ENABLED=false,
jobs remain queued. Configure EMAIL_* and enable delivery to send them; legacy
SMTP_HOST/SMTP_PORT/SMTP_USERNAME/SMTP_PASSWORD and FROM_EMAIL are fallback aliases.
FRONTEND_URL is the frontend base URL used for `/set-password?token=...`.
The frontend removes the token from history and uses a no-referrer policy.
