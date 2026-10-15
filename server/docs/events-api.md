# Events API

Base path: `/api/v1/events`. All routes require an authenticated active account and the permission listed below. Send `Authorization: Bearer <access_token>`. Success responses use the standard VMIS `{ success, message, data }` envelope; list responses also include `meta`.

## Endpoints and permissions

| Method | Path | Permission | Purpose |
| --- | --- | --- | --- |
| GET | `/summary` | `events.read` | Management dashboard counts |
| GET | `/` | `events.read` | Searchable, filterable, paginated event list |
| GET | `/calendar` | `events.read` | Return visible events overlapping a requested date range for calendar views |
| GET | `/submission-policy` | `events.publish` | Determine whether this actor publishes directly or submits for review |
| POST | `/` | `events.create` | Create an event draft |
| GET | `/{event_id}` | `events.read` | Read an event and its related records |
| GET | `/{event_id}/report` | `events.read` | Read the post-completion report, if submitted |
| PUT | `/{event_id}/report` | `events.update` | Submit or update the completed event report |
| GET | `/my-feedback` | `activities.read` | List the current volunteer's attended completed events and own feedback |
| GET | `/my-participation` | `activities.read` | List the current volunteer's registered events, attendance, and feedback |
| PUT | `/{event_id}/feedback/me` | `registrations.create` | Submit one read-only feedback response after attending an event |
| GET | `/{event_id}/feedback` | `events.read` | Paginated feedback for an event the actor can view |
| GET | `/{event_id}/report/attachments/{file_id}/download-url` | `events.read` | Download evidence attached to the event report |
| GET | `/{event_id}/attachments/{file_id}/download-url` | Event manager or active volunteer | Create a short-lived download URL for a file attached to an event they can view |
| GET | `/{event_id}/attendance-qr` | `events.read` | Generate the check-in and check-out QR images for a published event |
| POST | `/attendance/scan` | `activities.read` | Record the signed-in volunteer's check-in or check-out from a coordinator QR |
| GET | `/{event_id}/certificate/me` | `activities.read` | Retrieve certificate details after verified attendance |
| PUT | `/{event_id}` | `events.update` | Replace the draft or rejected event details |
| POST | `/{event_id}/publish` | `events.publish` | Publish directly or submit for approval based on coordinator scope |
| POST | `/{event_id}/review` | `events.approve` | Approve or reject a pending event |
| POST | `/{event_id}/cancel` | `events.cancel` | Cancel an open or pending event |
| POST | `/{event_id}/complete` | `events.update` | Mark a published event completed immediately |
| POST | `/{event_id}/archive` | `events.archive` | Archive a completed or cancelled event |
| DELETE | `/{event_id}/registrations/me` | `registrations.cancel` | Withdraw the current volunteer's registration with a reason |
| DELETE | `/{event_id}` | `events.delete` | Delete a draft |

## Create and update drafts

`POST /api/v1/events` creates a `DRAFT`. Drafts may be saved before all five UI steps are complete. `PUT /{event_id}` replaces the editable draft payload. Unknown properties are rejected.

```json
{
  "title": "Community Water Awareness Day",
  "event_type_id": "<event-type-uuid>",
  "description": "Help the community learn about safe water practices.",
  "start_at": "2026-11-20T09:00:00+06:00",
  "end_at": "2026-11-20T13:00:00+06:00",
  "registration_closes_at": "2026-11-18T23:59:00+06:00",
  "participation_format": "IN_PERSON",
  "venue_name": "Paro Community Hall",
  "capacity": 30,
  "min_age": 16,
  "max_age": 30,
  "allowed_gender": "ALL",
  "allowance_provided": false,
  "allowance_amount": null,
  "allowance_payment_basis": null,
  "visibility_scope": "ALL_VOLUNTEERS",
  "organization_ids": [],
  "dzongkhag_ids": [],
  "skill_ids": [],
  "focus_area_ids": [],
  "sdg_ids": [],
  "gnh_pillar_ids": [],
  "attachment_file_ids": []
}
```

`event_type_id` is required. `venue_name` is the single location field and can contain a venue name, meeting point, or online meeting details. Dates are nullable while drafting, but supplied datetimes must include a timezone. End must follow start; registration close must be no later than start. Capacity is 1–50,000. Age values are 0–120 and minimum cannot exceed maximum. When `allowance_provided` is true, set a positive `allowance_amount` (Nu., up to two decimal places) and `allowance_payment_basis` (`FIXED_AMOUNT`, `PER_DAY`, or `PER_HOUR`) before submitting. Drafts may omit these until the volunteer requirements step is complete. When allowance is false, both detail fields must be null. Formats: `IN_PERSON`, `VIRTUAL`, `HYBRID`; gender: `ALL`, `FEMALE`, `MALE`, `OTHER`; visibility: `ALL_VOLUNTEERS`, `RESTRICTED`. Each related-ID list is unique and bounded. Inactive or unknown catalog IDs are rejected.

For `RESTRICTED` visibility, `organization_ids` may contain accepted active organization IDs and `dzongkhag_ids` may contain active Bhutan Dzongkhag IDs. Volunteers matching any selected organization or Dzongkhag are in the event's intended audience. Select at least one target before submitting a restricted event. Both lists must be empty for `ALL_VOLUNTEERS`. Event responses include the selected target IDs and names in `audience_organizations` and `audience_dzongkhags`.

Before submitting for approval, the server requires a start/end, capacity, registration deadline, and a venue name or meeting point for in-person or hybrid events. The registration deadline is mandatory and must be on or before the event start. When allowance is enabled, amount and payment basis are also required. Restricted visibility also requires at least one organization or Dzongkhag target. Drafts can be saved with these fields empty while the event is still being prepared. Submission sets the event to `PENDING_APPROVAL` and creates an approval request.

`description` and `venue_name` accept plain text or limited rich text HTML (paragraphs, headings, emphasis, lists, alignment, hex text and highlight colors, and safe links). The server sanitizes markup before saving and returning it. Visible text is limited to 10,000 characters for description and 255 for venue; submitted markup is limited to 20,000 and 4,000 characters respectively. Render these fields as HTML only from the sanitized API response.

## Lifecycle actions

Review body:

```json
{ "decision": "APPROVE", "comment": "Optional reviewer note." }
```

Decision is `APPROVE` or `REJECT`. Approval changes status to `OPEN`; rejection changes it to `REJECTED`. Only the event creator may revise and resubmit a rejected event, with `events.update` and `events.publish` respectively. Saving revisions keeps the event `REJECTED` until resubmission. The UI requires a comment for rejection; the API accepts an optional comment up to 2,000 characters. Cancellation body is `{ "reason": "Reason for cancellation" }` with 3–2,000 characters. Archive is allowed only after completion or cancellation. Only a draft can be deleted.

Submission flow is resolved server-side from the actor's current role and live assignment. An assigned Dzongkhag Coordinator submits into `PENDING_APPROVAL`; an assigned `CLUSTER_COORDINATOR` for an organization of type `SCHOOL` publishes directly as `OPEN`. An actor with `events.approve` may publish directly. The policy endpoint returns `APPROVAL_REQUIRED` or `DIRECT_PUBLISH` for the current actor. Directly published school events have `approval_status: NOT_SUBMITTED` because no review occurred.

The response has status, approval status/comment, lifecycle timestamps, catalog names, attachment metadata, `registered_count`, and `participated_count`. Registered means an active registration. Participated counts active registrations with attendance marked `PRESENT`. `COMPLETED` is derived when an `OPEN` event's end time has passed; `FULL` is derived when an upcoming open event reaches its capacity. The summary returns separate open and full totals.

## Volunteer feedback

`GET /api/v1/events/my-participation` lists a volunteer's active registrations, event details, attendance status, check-in/out times, and own feedback. It requires `activities.read` and an active `VOLUNTEER` role. Query parameters are `period` (`ALL`, `UPCOMING`, or `COMPLETED`, default `ALL`), `page`, `page_size` (maximum 100), and optional `search` (event title, description, event type, or venue). Cancelled registrations and cancelled or unpublished events are omitted. Upcoming events have a future start time; completed events are marked completed/archived or have passed their scheduled end time. Registered volunteers can use the My Participation page to scan the event's QR codes during event hours.

Volunteers with an active `VOLUNTEER` role and `activities.read` can list their completed events at `GET /my-feedback`. An event is included when the volunteer has an active registration marked `PRESENT`, the event has completed or its scheduled end time has passed, and it was not cancelled. `PUT /{event_id}/feedback/me` accepts `{ "content": "..." }` (1–2,000 characters) exactly once per volunteer/event. A repeat submission returns 409; feedback is immutable after submission and can be read through `GET /my-feedback`, `GET /my-participation`, or the volunteer detail route. `GET /{event_id}/feedback` returns paginated feedback records with the volunteer's display name, response and submission time; it is restricted by the actor's `events.read` permission and event visibility.

## Attendance QR codes

`GET /api/v1/events/{event_id}/attendance-qr` generates separate PNG QR images for `CHECK_IN` and `CHECK_OUT` using Python `qrcode`. Codes are available after publication while the event is `OPEN`, `FULL`, or `COMPLETED`; images are generated on demand, so no QR file is persisted. The response includes each action's JSON `payload` and PNG `image_data_url`. This management route requires `events.read` and event visibility.

`POST /api/v1/events/attendance/scan` accepts `{ "qr_payload": "<contents read from the QR>" }`. It requires `activities.read` and an active `VOLUNTEER` role. The volunteer must have an active registration; scans are accepted only between the scheduled start and end. Check-out requires a previous check-in. Successful scans mark attendance `PRESENT` and return the event, action, and check-in/out timestamps. Invalid QR content returns 422; unregistered volunteers receive 403; scans outside event hours or check-out before check-in return 409. The My Participation page uses the browser camera with native QR detection when available and a JavaScript image decoder otherwise. Text-paste remains available when camera access fails.

`GET /api/v1/events/{event_id}/certificate/me` requires `activities.read` and an active `VOLUNTEER` role. It returns certificate number, volunteer name, event title/type and dates, and issue time only when the volunteer has an active `PRESENT` registration and the event is completed. Otherwise it returns 404. The current client renders a preview and uses the browser print dialog's “Save as PDF” to download; the API response is metadata, not a PDF file.

## Event reports

After a published event's scheduled end time has passed, its status is reported as completed automatically. The organizer can also explicitly mark a published event completed before its scheduled end using `POST /api/v1/events/{event_id}/complete`. This closes new registrations and makes the report available. Only the event owner or an active administrator with `events.update` can do this. Cancelled events cannot be marked completed.

The event organizer can submit or update one report for a completed event. An active administrator can also manage the report. Report fields are `event_summary` and `results_challenges` (each required, with up to 10,000 visible characters). They accept plain text or limited rich text HTML; the server sanitizes markup before saving and returning it. Submitted markup is limited to 100,000 characters per field. Optional evidence uses up to 10 verified PNG/JPEG files, no larger than 5 MB each, uploaded through the private file API with purpose `GENERAL_PRIVATE_IMAGE`.

- `GET /api/v1/events/{event_id}/report` requires `events.read`; returns the report or `null`.
- `PUT /api/v1/events/{event_id}/report` requires `events.update` and event-owner or active-ADMIN access. Body: `{"event_summary":"...","results_challenges":"...","attachment_file_ids":[]}`. Repeated submission updates the existing report.
- `GET /api/v1/events/{event_id}/report/attachments/{file_id}/download-url` requires `events.read` and verifies the file is attached to that event's report.
- `POST /api/v1/events/{event_id}/complete` requires `events.update` and event-owner or active-ADMIN access. It marks a published `OPEN` or `FULL` event completed and records `completed_at`.

The UI exposes the report form after the event's end time and presents existing report contents and downloadable evidence to event viewers.

## Volunteer registration and attendance

`GET /api/v1/events/opportunities` requires `activities.read` and an active `VOLUNTEER` role. It returns published upcoming events with registration still open, or events where the caller is already registered. `audience=ALL` lists national, organization-designated, and Dzongkhag-designated events without an audience restriction. `audience=ORGANIZATION` lists events designated for the caller's active primary organization; the Discover Events **My organizations** tab uses this option. The existing `audience=DESIGNATED` option retains organization-or-Dzongkhag matching for API callers. Optional `search` matches event title, description and event type. Each item includes `audience_matches`, `is_saved`, and `current_user_registered`; the All tab marks out-of-audience events as registration restricted while still allowing details and bookmarks.

`GET /api/v1/events/saved` lists only the caller's saved published, non-cancelled events, including completed and archived events, regardless of current audience membership. `POST /api/v1/events/{event_id}/saved` saves an upcoming published event without an audience requirement; repeating the request is safe. `DELETE /api/v1/events/{event_id}/saved` removes it and is also safe to repeat. Saved events require `activities.read` and an active `VOLUNTEER` role.

`GET /api/v1/events/{event_id}/volunteer-view` returns published, non-cancelled event details to active volunteers, including the caller's own registration, attendance and feedback state and `current_user_audience_matches`. A withdrawn volunteer sees their own `current_user_withdrawn_at` and `current_user_withdrawal_reason`; these fields are null for active or absent registrations. Other volunteers' participation records are not included. `POST /api/v1/events/{event_id}/registrations` requires `registrations.create` and still rechecks participation eligibility, age, gender, audience, schedule, deadline and capacity. For `RESTRICTED` events, audience matching uses the caller's active primary organization or their profile/organization location and its parent Dzongkhags. `ALL_VOLUNTEERS` is national visibility. The venue is free text and does not determine geographic visibility. Event row locking prevents concurrent registrations from exceeding capacity. Repeated registration is idempotent. `DELETE /api/v1/events/{event_id}/registrations/me` requires `registrations.cancel`, a 3–2,000 character reason, and is allowed before the event starts. The reason is stored on the cancelled registration. Re-registering clears the previous withdrawal reason.

`GET /api/v1/events/{event_id}/participants` requires `events.read` and `registrations.read`, plus the existing event record visibility policy. It returns both registered and withdrawn volunteers. It supports `page`, `page_size`, `search`, `registration_status` (`REGISTERED`, `CANCELLED`), and `attendance_status` (`NOT_MARKED`, `PRESENT`, `ABSENT`); an attendance filter applies only to active registrations. Roster data includes volunteer name/contact, registration status and time, withdrawal time and reason when applicable, and recorded check-in/check-out. `PATCH /api/v1/events/{event_id}/participants/{registration_id}/attendance` requires `checkins.record` and event owner or active ADMIN access, and only accepts active registrations. Send `{"action":"CHECK_IN"}`, `{"action":"CHECK_OUT"}`, or an attendance status (`PRESENT`, `ABSENT`, `NOT_MARKED`). Check out requires a check-in. Registered and participated counts still include only active registrations. Re-registering clears the previous withdrawal reason. Existing role grants are not broadened by this feature; administrators can grant the permissions through Roles & Permissions.

## List filters

`GET /api/v1/events` supports `page` (default 1), `page_size` (default 20, maximum 100), `search` (title, venue name, event type, organizer email), `status`, `approval_status`, `sort_by` (`start_at` or `created_at`) and `sort_order` (`asc` or `desc`). Status values: `DRAFT`, `PENDING_APPROVAL`, `OPEN`, `FULL`, `REJECTED`, `COMPLETED`, `CANCELLED`, `ARCHIVED`. Summary returns `total`, `open`, `full`, `awaiting_approval`, `completed`, and `cancelled` counts within the caller's visibility scope. `GET /api/v1/events/opportunities` is paginated with `page` and `page_size`.

`GET /api/v1/events/calendar?range_start=<ISO datetime>&range_end=<ISO datetime>` returns all visible events that overlap the requested interval. Both values must include timezone offsets, `range_end` must follow `range_start`, and the range cannot exceed 366 days. Events are returned ordered by start time with status and participant counts. The same event ownership/reviewer/admin visibility rules as the management list apply. The calendar uses this bounded API for day, week, month, and year views.

## Event visibility and ownership

Having `events.read` grants access to event endpoints but does not grant access to every event record. Users can list and read their own events. Users with `events.approve` can additionally see events in `PENDING_APPROVAL` so they can review them. Users with an active `ADMIN` role can see all events. Other users receive `404` for another user's event, its attachments, and attendance QR route. The list and summary use the same scope. An active `ADMIN` role may manage another user's draft and other permitted lifecycle actions, but only the creator may edit or resubmit a `REJECTED` event. Reviewer permission only enables review of pending events.

## Attachments

Upload attachments through the existing private file API using `GENERAL_PRIVATE_DOCUMENT`. The Events UI accepts PDF files up to 10 MB each and sends verified owned file IDs in `attachment_file_ids` when saving. The API only associates eligible, ready files owned by the actor. Event managers with `events.read` may download attachments within their management scope. Active volunteers with `activities.read` may download attachments from published events available through the volunteer event detail endpoint, including events outside their registration audience. The API verifies that the file is currently attached to that event before creating a short-lived signed URL; arbitrary file IDs return `404`. Treat the returned URL as a bearer secret and do not log or persist it.

Reviewers with `events.approve` see approve and reject actions on a pending event's detail page. Rejection requires a 3-character minimum reason in the UI; the API accepts an optional comment up to 2,000 characters for compatibility with other clients.

## Permissions and setup

Event management uses `events.read`, `events.create`, `events.update`, `events.publish`, `events.approve`, `events.cancel`, `events.archive`, and `events.delete`. Registration and roster actions use the existing `activities.read`, `registrations.create`, `registrations.cancel`, `registrations.read`, and `checkins.record` permissions. Administrators receive all permissions through the RBAC seeder. Existing VOLUNTEER and DZONGKHAG_COORDINATOR defaults include their respective registration/roster permissions; custom roles can receive permissions through the Roles & Permissions API/UI. No organization-wide coordinator grants are added here. Migration `20261014_0036` grants event authoring permissions to `CLUSTER_COORDINATOR` and `DZONGKHAG_COORDINATOR`; live assignments are still required for publication policy. `events.approve` remains a reviewer permission. For bearer login and permission assignment, see the Bruno **auth** and **roles and permissions** folders. Apply migrations from `server/` with `uv run alembic upgrade head`, then seed RBAC if using a fresh database. Event catalog selectors use the existing Event Types, Skills, Focus Areas, SDGs, and GNH Pillars APIs.

Errors: 401 unauthenticated; 403 missing permission or volunteer eligibility; 404 missing/unavailable event, certificate, or catalog record; 409 invalid lifecycle transition, duplicate feedback, or attendance state/time; 422 invalid UUID, QR payload, fields, dates or query filters. The server enforces permissions independently of the UI.

## Scope and data model

The event tables cover event details, required skills, SDG/GNH/Focus Area alignment, files, approval history, registrations and attendance marks. QR images are generated by the management API and scanned through the authenticated volunteer endpoint. Verified service-hour calculation remains outside this scope. The attached ERD informed relationships; field validation and workflow are defined by the running catalog/file APIs and current application conventions.
