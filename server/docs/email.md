# Reusable email delivery with Google SMTP

VMIS uses a durable PostgreSQL email queue and async workers. API requests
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
EMAIL_WORKER_IN_APP=true
EMAIL_SMTP_HOST=smtp.gmail.com
EMAIL_SMTP_PORT=587
EMAIL_SMTP_SECURITY=STARTTLS
EMAIL_SMTP_USERNAME=your-sending-account@gmail.com
EMAIL_SMTP_PASSWORD=your-google-app-password
EMAIL_FROM_ADDRESS=your-sending-account@gmail.com
EMAIL_FROM_NAME=VMIS
```

The shown addresses/password are placeholders. Copy the app password without its
display grouping spaces. For port 465, set `EMAIL_SMTP_SECURITY=TLS`. Missing
credentials, invalid Gmail port/security combinations and insufficient lease time
fail settings validation without printing the secret value.

From `server/`:

```powershell
uv sync
uv run alembic upgrade head
uv run python -m app.seeders.seed_rbac
uv run uvicorn app.main:app --reload
```

With `EMAIL_WORKER_IN_APP=true` (the default), the API starts the email worker as a
managed background task. **The Uvicorn command is enough for local development**;
no second terminal is needed. It stops on API shutdown/reload and closes SMTP
connections. Shutdown waits up to the SMTP timeout plus five seconds, then cancels
the worker; interrupted jobs remain recoverable through their leases.

For separate workers in deployment, set `EMAIL_WORKER_IN_APP=false` in the API
configuration and start this command in a separate supervised process/container:

```powershell
uv run python -m app.scripts.email_worker
```

The standalone command exits with an explanatory error if EMAIL_ENABLED=false.
Its behavior does not depend on EMAIL_WORKER_IN_APP. SIGINT/SIGTERM
stop polling and let the current bounded batch finish. Allow shutdown time greater
than the SMTP timeout. `--once` dispatches one outbox batch and attempts at most the
configured worker concurrency, then exits; it is not a full queue drain.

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

Organization proposal, coordinator application, consent and affiliation submission/
review outcomes enqueue emails to the current account owner. Review-required events
fan out to eligible reviewers using current permissions, roles, assignments and
the existing configurable consent/proposal scope rules. Candidate selection is
narrowed before fetching permissions, and authorization is checked again at send
time. Completed submissions and revoked assignments suppress obsolete review notices.
Messages contain status/reference information; guardian contacts, document contents,
private download URLs and reviewer free-text reasons are excluded. Users sign in
to see those protected details.

Unsupported audit topics are marked IGNORED rather than emailed indiscriminately.
Malformed known events are marked FAILED/INVALID_EVENT. The dispatcher commits its
fanout jobs and event marker together; a crash before commit rolls both back.
`processed_at` means fanout was processed. `delivered_at` is set only when all of an
event's jobs have been accepted by SMTP. It does not prove inbox placement or that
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
(challenge/user UUIDs only) and WORKFLOW_NOTIFICATION (event UUID only). Extend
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
seconds, with five attempts by default. Authentication failure fails the job and
pauses that worker's delivery for five minutes. Operational failures use fixed error
codes rather than remote SMTP replies, which can contain addresses or secrets.
SMTP timeouts bound the whole connect/auth/send attempt to 30 seconds; the lease
default is 120 seconds and must exceed twice that timeout.

All replicas share PostgreSQL quota reservations keyed by SMTP host and login
mailbox. An advisory transaction lock serializes reservation checks for that sender.
Defaults allow 20 attempts in a rolling minute and 400 in a rolling 24 hours; denied
jobs defer until capacity is available and do not consume an attempt. Reservations
also pause delivery polling for that sender until capacity returns, avoiding repeated
updates across a large backlog. Reservations
count unsuccessful sends conservatively and are cleaned after 48 hours. Use the
same canonical login account and database on every replica. External mail activity
is outside this budget, so leave capacity for it.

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

Admin role seeding grants `emails.read` and `emails.manage`:

| Operation | Permission | Behavior |
| --- | --- | --- |
| GET /api/v1/admin/emails?status=PENDING&page=1&page_size=20 | emails.read | Bounded job metadata; no bodies, contexts, tokens or credentials. |
| GET /api/v1/admin/emails/stats | emails.read | Counts, oldest queued/outbox timestamps and delivery-enabled flag. |
| POST /api/v1/admin/emails/{job_id}/retry | emails.manage | FAILED only; resets attempts/backoff and rechecks validity before sending. |
| POST /api/v1/admin/emails/{job_id}/cancel | emails.manage | PENDING/FAILED only. PROCESSING/SENT cannot be recalled; 409. |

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
and production deployment are not claimed as validated. The configured application
database and `.env` were not modified; apply the migration/configuration to use it.

## Dashboard invitations and recovery

Dashboard account links use the same PostgreSQL queue and Gmail transport. The
`ACCOUNT_ACTION` template stores only the account-action UUID. It derives the
one-time token when sending, validates ownership, account status, expiry and use,
and suppresses stale jobs. Existing randomly generated invitation/recovery
links remain valid until they expire, are consumed or are replaced.

Create User commits the pending account, token hash and email job together. A
successful API response means **queued**, not delivered. With EMAIL_ENABLED=false,
jobs remain queued. Configure EMAIL_* and enable delivery to send them; legacy
SMTP_HOST/SMTP_PORT/SMTP_USERNAME/SMTP_PASSWORD and FROM_EMAIL are fallback aliases.
FRONTEND_URL is the frontend base URL used for `/set-password?token=...`.
The frontend removes the token from history and uses a no-referrer policy.
