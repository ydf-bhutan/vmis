# Announcement APIs

Base path: `/api/v1/announcements`. All endpoints require an active bearer-authenticated account. Success uses `{success,message,data}`; list adds `meta`. Errors use `{detail}`. Responses are private/no-store.

| Method | Route                               | Authorization                                                       | Purpose                                               |
| ------ | ----------------------------------- | ------------------------------------------------------------------- | ----------------------------------------------------- |
| GET    | `/announcements`                    | Authenticated; `announcements.read` sees all, others see their feed | Search/filter/sort/page                               |
| GET    | `/announcements/options`            | create or update                                                    | Active roles, Dzongkhags, institutions, upload policy |
| GET    | `/announcements/{id}`               | Management read or matching published audience                      | Detail                                                |
| POST   | `/announcements`                    | `announcements.create`                                              | Draft/publish/schedule                                |
| PATCH  | `/announcements/{id}`               | `announcements.update`; also `announcements.publish` for non-drafts  | Edit Draft, Scheduled or Published content              |
| DELETE | `/announcements/{id}`               | `announcements.delete`                                              | Retain record and remove from view; 204 without body    |
| POST   | `/{id}/publish`                     | `announcements.publish`                                             | Publish draft/scheduled now                           |
| POST   | `/{id}/schedule`                    | `announcements.publish`                                             | Schedule/reschedule                                   |
| POST   | `/{id}/cancel-schedule`             | `announcements.publish`                                             | Return schedule to draft                              |
| POST   | `/{id}/archive`                     | `announcements.archive`                                             | Retire published record                               |
| POST   | `/{id}/attachments`                 | `announcements.update`                                              | Attach an owned verified upload to a draft            |
| GET    | `/{id}/attachments/{attachment_id}` | Same visibility as announcement                                     | Authorized signed download                            |

There is no announcement deletion endpoint or UI.

## Management and recipient views

List summaries include a plain-text excerpt truncated to 240 characters and the number of attachments. `announcements.read` receives status and audience labels/criteria for management; ordinary authenticated readers receive no audience labels or criteria and see only eligible published items. The client renders those records as a feed and hides workflow status on the reader detail page. Announcements currently have no per-user read receipts or separate email/push delivery.

## Audience and validation

`target_all: true` clears specific criteria. Otherwise at least one valid active role, Dzongkhag, or organization is required. Categories combine with AND: when roles and Dzongkhags are supplied, a user must match both. IDs within one category combine with OR. Effective, unexpired role assignments are used. Location eligibility includes the user's profile ancestry and live area assignment; institution eligibility includes active memberships and live coordinator assignments. Hidden details and attachments return 404.

Title is trimmed and limited to 200 characters. Publication requires 3+ title characters; the description is optional. Rich HTML is server-sanitized to basic formatting, safe HTTP(S)/mailto links, and constrained alignment. Drafts may retain a partial title or partial description, but cannot be saved when both are empty. All request models reject extra fields.

Status transitions are `DRAFT → PUBLISHED`, `DRAFT → SCHEDULED`, `SCHEDULED → DRAFT/PUBLISHED/SCHEDULED`, and `PUBLISHED → ARCHIVED`. Draft, Scheduled and Published content can be edited with the permissions above; only drafts receive new attachments. Edits preserve publication/scheduling times. The optional timezone-aware `expected_updated_at` rejects stale edits with 409. Read/list responses include nullable `edited_at`, set only by actual published edits. Deleted records are retained for audit but return 404 through normal APIs and are excluded from the due publisher. Invalid lifecycle transitions return 409. See [backend rules](../../docs/announcements.md).

## Scheduling and files

Clients submit timezone-aware ISO 8601 values (the dashboard labels Asia/Thimphu, UTC+06:00); PostgreSQL stores normalized timezone-aware timestamps. The existing Celery Beat `vmis.notifications.tick` reconciliation selects due rows with `FOR UPDATE SKIP LOCKED` and commits `PUBLISHED` plus the actual UTC `published_at`. State is durable across restarts, repeated ticks are idempotent, and cancelled/archived rows do not match. Production must run the existing notification Celery worker and Beat; development's in-app worker starts them when `NOTIFICATIONS_WORKER_IN_APP=true`.

Attachments reuse `/files/uploads` with purpose `ANNOUNCEMENT_ATTACHMENT`; PDF/JPEG/PNG are limited to 10 MiB (or a lower global cap). Complete the signed storage upload before creating/attaching the announcement. Create accepts `attachment_file_ids`; later attachment uses the domain endpoint. Storage keys never appear in responses.

Common errors: 400 malformed request, 401 auth, 403 permission, 404 hidden/unknown, 409 state/file conflict, 413 upload too large, 422 validation, 503 storage unavailable. Run migrations through `20261012_0027` and authenticate with an ADMIN account. Create requests capture `announcement_id`; attachment requests capture their IDs. Do not point Bruno at production records.
