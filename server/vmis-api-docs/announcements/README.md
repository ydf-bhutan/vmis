# Announcement APIs

Base path: `/api/v1/announcements`. All endpoints require an active bearer-authenticated account. Success uses `{success,message,data}`; list adds `meta`. Errors use `{detail}`. Responses are private/no-store.

| Method | Route | Authorization | Purpose |
| --- | --- | --- | --- |
| GET | `/announcements` | Authenticated; `announcements.read` sees all, others see their feed | Search/filter/sort/page |
| GET | `/announcements/options` | create or update | Active roles, Dzongkhags, institutions, upload policy |
| GET | `/announcements/{id}` | Management read or matching published audience | Detail |
| POST | `/announcements` | `announcements.create` | Draft/publish/schedule |
| PATCH | `/announcements/{id}` | `announcements.update` | Edit without resetting lifecycle timestamps |
| POST | `/{id}/publish` | `announcements.publish` | Publish draft/scheduled now |
| POST | `/{id}/schedule` | `announcements.publish` | Schedule/reschedule |
| POST | `/{id}/cancel-schedule` | `announcements.publish` | Return schedule to draft |
| POST | `/{id}/archive` | `announcements.archive` | Retire published record |
| POST | `/{id}/attachments` | `announcements.update` | Attach owned verified upload |
| GET | `/{id}/attachments/{attachment_id}` | Same visibility as announcement | Authorized signed download |

There is deliberately no DELETE endpoint, soft deletion, or bulk deletion.

## Audience and validation

`target_all: true` clears specific criteria. Otherwise at least one valid active role, Dzongkhag, or organization is required. Categories combine with AND: when roles and Dzongkhags are supplied, a user must match both. IDs within one category combine with OR. Effective, unexpired role assignments are used. Location eligibility includes the user's profile ancestry and live area assignment; institution eligibility includes active memberships and live coordinator assignments. Hidden details and attachments return 404.

Title is trimmed and limited to 200 characters. Publication requires 3+ title characters and visible content. Rich HTML is server-sanitized to basic formatting, safe HTTP(S)/mailto links, and constrained alignment. Drafts may retain partial title/content. All request models reject extra fields.

Status transitions are `DRAFT → PUBLISHED`, `DRAFT → SCHEDULED`, `SCHEDULED → DRAFT/PUBLISHED/SCHEDULED`, and `PUBLISHED → ARCHIVED`. Published edits retain the original `published_at`; archived edits cannot republish the record. Invalid transitions return 409.

## Scheduling and files

Clients submit timezone-aware ISO 8601 values (the dashboard labels Asia/Thimphu, UTC+06:00); PostgreSQL stores normalized timezone-aware timestamps. The existing Celery Beat `vmis.notifications.tick` reconciliation selects due rows with `FOR UPDATE SKIP LOCKED` and commits `PUBLISHED` plus the actual UTC `published_at`. State is durable across restarts, repeated ticks are idempotent, and cancelled/archived rows do not match. Production must run the existing notification Celery worker and Beat; development's in-app worker starts them when `NOTIFICATIONS_WORKER_IN_APP=true`.

Attachments reuse `/files/uploads` with purpose `ANNOUNCEMENT_ATTACHMENT`; PDF/JPEG/PNG are limited to 10 MiB (or a lower global cap). Complete the signed storage upload before creating/attaching the announcement. Create accepts `attachment_file_ids`; later attachment uses the domain endpoint. Storage keys never appear in responses.

Common errors: 400 malformed request, 401 auth, 403 permission, 404 hidden/unknown, 409 state/file conflict, 413 upload too large, 422 validation, 503 storage unavailable. Run migration `20261011_0024` and authenticate with an ADMIN account. Create requests capture `announcement_id`; attachment requests capture their IDs. Do not point Bruno at production records.
