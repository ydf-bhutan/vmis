# Shared notification APIs

Notifications supports **in-app only**, **email only**, or **both**, including separate email subject/body. PostgreSQL records shared content once, unique recipient receipts, preferences, workflow progress and email delivery state. Celery executes work through Redis. API transactions never send SMTP; existing invitations/recovery, email verification and scoped workflow emails remain supported.

Read [notification architecture and setup](../../docs/notifications.md) for current dependencies, migrations and worker configuration. Follow the database target precautions before applying migrations.

## Endpoints

All URLs below have prefix `/api/v1`. Authentication is `Authorization: Bearer <access_token>` and requires an active user. Own inbox/preferences do not require an admin role.

| Method | Path                                      | Permission / result                            |
| ------ | ----------------------------------------- | ---------------------------------------------- |
| GET    | `/me/notifications`                       | Own cursor-paginated inbox                     |
| GET    | `/me/notifications/unread-count`          | Own `{ count }`                                |
| PATCH  | `/me/notifications/{id}/read`             | Own receipt; `{ is_read: true/false }`         |
| POST   | `/me/notifications/read-all`              | Own `{ updated }`                              |
| DELETE | `/me/notifications/{id}`                  | Soft-dismiss owned receipt, data=null          |
| GET    | `/me/notification-preferences`            | Own category/channel defaults                  |
| PUT    | `/me/notification-preferences/{category}` | Replace own category preferences               |
| GET    | `/me/notifications/stream`                | Authenticated SSE hints                        |
| POST   | `/admin/notifications`                    | `notifications.send`; record notification, 201 |
| GET    | `/admin/notifications/stats`              | `notifications.manage`; queue metadata         |

Existing `/admin/emails`, `/admin/emails/stats`, `/admin/emails/{id}/retry` and `/admin/emails/{id}/cancel` remain compatible and retain their `emails.read`/`emails.manage` permissions. The Notifications module owns fanout and Celery execution; the email subsystem remains the transport/job compatibility adapter.

## Record/send contract

```json
{
  "type": "events.updated",
  "category": "EVENT",
  "title": "Event schedule updated",
  "body": "The schedule has changed. Sign in to view the update.",
  "recipient_ids": ["8911ae3d-5678-45e1-bb25-76990ca85a60"],
  "channels": ["IN_APP", "EMAIL"],
  "action_path": "/dashboard/notifications",
  "email_subject": "VMIS event update",
  "email_body": "Optional separate email copy.",
  "expires_at": null,
  "idempotency_key": "event:8911ae3d-5678-45e1-bb25-76990ca85a60:revision:2"
}
```

| Field           | Validation                                                                                                                                         |
| --------------- | -------------------------------------------------------------------------------------------------------------------------------------------------- |
| type            | Required 1–100 characters, starts with a letter, remaining letters/digits/underscore/dot/hyphen; module-defined logical type                       |
| category        | SYSTEM (default), WORKFLOW, EVENT or RECOGNITION                                                                                                   |
| title           | Required trimmed plain text, 1–200 characters, no header control characters                                                                        |
| body            | Required trimmed plain text, 1–10,000 characters                                                                                                   |
| recipient_ids   | Required 1–500 distinct system UUIDs; inactive/deleted/missing recipients are skipped; no external addresses                                       |
| channels        | One or two distinct IN_APP/EMAIL values; default both; empty or duplicate values rejected                                                          |
| action_path     | Optional/null relative application path, max 1000; external/encoded network paths, backslashes and token/password/secret query parameters rejected |
| email_subject   | Optional/null 1–200 plain-text characters; no header controls; otherwise title is used                                                             |
| email_body      | Optional/null 1–10,000 plain-text characters; otherwise body is used                                                                               |
| expires_at      | Optional/null timezone-aware datetime; expired messages are hidden and unsent generic email is suppressed                                          |
| idempotency_key | Required 1–200 characters; stable logical-event key, unique among retained message records                                                         |

Unknown fields and raw HTML are rejected. Sender authorization is checked before fanout. SYSTEM notifications and account/security emails are mandatory; optional category preferences control other channels. Metadata/payloads in Celery contain only job UUID and publication-token UUID, never message text, email addresses, tokens or credentials.

Same key with the same content returns the existing shared message. Different content/channel configuration under the same key returns 409. Repeated recipient inserts and email keys are unique; separate batches can share the same message key/content. Counts describe eligible/preference-enabled targets in that request, not provider delivery or newly inserted recipients. Use different logical keys for distinct notifications.

Success envelope:

```json
{
  "success": true,
  "message": "Notification recorded for delivery",
  "data": {
    "message_id": "8911ae3d-5678-45e1-bb25-76990ca85a60",
    "eligible_recipients": 1,
    "in_app": 1,
    "email": 1,
    "skipped_recipients": 0
  }
}
```

EMAIL-only creates a receipt/delivery reference but no inbox entry or unread increment. IN_APP-only creates no email job. BOTH uses shared content by default; email overrides change only email rendering. Preferences are rechecked for informational email immediately before SMTP. Read/dismiss actions do not cancel email jobs or change another recipient's state.

## Inbox and preferences

GET `/me/notifications` accepts `limit` (default 20, 1–100), optional opaque `cursor` (max 300), and `unread_only` (default false). Sorting is newest receipt first with a UUID tie-breaker. The response is `{ success, message, data: [receipt, ...], meta: { next_cursor, has_more, limit } }`. No total-history count or deep OFFSET is needed. Return the supplied cursor unchanged to load older records.

Receipt fields: `id`, `message_id`, `type`, `category`, `title`, `body`, nullable `action_path`, nullable `read_at`, and timezone-aware `created_at`. `id` is the recipient receipt ID for read/dismiss calls; `message_id` identifies shared content. User IDs, SMTP state, contexts and provider credentials are excluded.

PATCH read accepts only strict `is_read` (default true). False clears read_at. Foreign IDs return 404. Read-all operates on current owned undismissed in-app receipts, returns updated count, and is safe to repeat. An optional `up_to` (timezone-aware datetime, normally the `created_at` of the newest item shown) leaves later arrivals unread. Dismiss preserves shared content and other users' receipts; repeating it is safe.

Preferences return WORKFLOW/EVENT/RECOGNITION entries as `{ category, in_app, email }`, defaulting to true/true. PUT requires both strict booleans and replaces one category. SYSTEM cannot be disabled and is not included in editable preferences. Preference changes affect future fanout; disabling informational email also suppresses a still-queued email at send time. Existing inbox records remain until read/dismiss/expiry/retention.

## Real-time delivery

GET `/me/notifications/stream` returns `text/event-stream`, `Cache-Control: no-store` and `X-Accel-Buffering: no`. Bearer authentication is performed in a short database session before streaming. No transaction or PostgreSQL connection remains tied to a connected client. The stream revalidates active account/token periodically, emits heartbeat comments, and closes on session-expired.

Events: `connected`, `notifications.changed`, `session-expired`; data is an empty JSON object, except that `notifications.changed` carries `{"account":false,"spread":2000}`. `account` means the reader's applications, roles or permissions may have changed. Wait a random part of `spread` milliseconds before refreshing. A first `notifications.changed` follows once the server listens for the account, normally within half a second, so clients should reconcile then rather than on `connected`. A client that hears nothing for 35 seconds, including heartbeats, should reconnect. The client obtains authorized content/counts through REST. The frontend uses authenticated fetch streaming, not tokens in URLs. There is one multiplexed Redis Pub/Sub connection per API process and bounded/coalesced hint queues. Default maximum is 5 streams per account; additional connections return 429.

Redis signals are ephemeral. Reconnect reconciles from PostgreSQL, and unread counts also refresh periodically while the UI is active. A lost signal does not delete a persisted receipt; live timing is not an exactly-once delivery guarantee. Configure reverse-proxy streaming and graceful shutdown timeouts appropriately.

## Errors, operational behavior and Bruno

401: missing/invalid/expired bearer or unavailable account. 403: missing admin permission. 404: unknown/foreign receipt. 409: same idempotency key with conflicting content. 422: invalid UUID/fields/enum/cursor/link/boolean or SYSTEM preference edit. 429: per-account stream limit. Responses use `{ detail }`; notification input validation excludes raw rejected message input. Provider/database outages do not discard durable jobs.

In Bruno, login as the intended recipient for inbox/read/preferences. Set `notification_recipient_id` to an active system user UUID before executing manual admin send examples. Edit example content and idempotency keys to avoid unintended duplicates. List captures `notification_id`; a receipt captured for one account cannot be modified by another. Use the streaming request separately from ordinary collection runs because it remains open.

Email jobs preserve PENDING/PROCESSING/SENT/FAILED/CANCELLED. SENT means accepted by SMTP, not verified inbox placement. Broker reservations recover failed publications; task claims require matching publication tokens; SQL leases recover worker loss. Existing quota, bounded retry/backoff, challenge validity and reviewer authorization remain enforced. SMTP may accept a message before a crash prevents SENT persistence, so duplicate recipient delivery is still possible.

Retention defaults to 180 days, with bounded indexed cleanup batches for receipts/shared content, terminal email history, and processed unreferenced outbox events. Pending/processing email jobs are retained. Sender quota reservations expire separately after 48 hours. Idempotency is guaranteed for retained records; keys should identify a business event/revision rather than a perpetual reusable label.
