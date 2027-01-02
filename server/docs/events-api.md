# Events API

Base path: `/api/v1/events`. All routes require an authenticated active account and the permission listed below. Send `Authorization: Bearer <access_token>`. Success responses use the standard VMIS `{ success, message, data }` envelope; list responses also include `meta`.

## Public landing page

`GET /api/v1/public/events` is anonymous and paginated. It lists upcoming,
published events with an open registration window and the All Volunteers
audience, in start-time order. Cards receive the event ID, title, type,
participation format, schedule, time zone, registration deadline and an optional
short-lived URL for the current event banner.

`GET /api/v1/public/events/{event_id}` lets guests view the public description,
venue, age range, schedule and registration state for a published All Volunteers
event before it ends. It excludes restricted events, private attachments and
meeting links. Banner URLs are signed only for the current image on a publicly
visible event. Guests sign in to check eligibility and register.

## Endpoints and permissions

| Method | Path | Permission | Purpose |
| --- | --- | --- | --- |
| GET | `/summary` | `events.read` | Management dashboard counts |
| GET | `/reports` | `events.read` | Track completed events and their report status |
| GET | `/reports/summary` | `events.read` | Count completed events by report status in the same scope |
| GET | `/` | `events.read` | Searchable, filterable, paginated event list |
| GET | `/calendar` | `events.read` | Return visible events overlapping a requested date range for calendar views |
| GET | `/submission-policy` | `events.create`, `events.update`, or `events.publish` | Read the publisher's current audience options |
| POST | `/schedule-check` | `events.create` for new events or `events.update` with management access for an existing event | Preview timezone-aware `start_at`, `end_at`, optional `sessions` and `event_id`. Returns true or 409 with `SCHEDULE_CONFLICT`. Does not reserve time. |
| GET | `/settings` | `events.settings.read` | Read automatic record finalization settings |
| PUT | `/settings` | `events.settings.update` | Change automatic record finalization settings |
| POST | `/` | `events.create` | Create an event draft |
| GET | `/{event_id}` | `events.read` | Read event details plus registered, withdrawn, present, absent, review-required, and gender totals |
| GET | `/{event_id}/participants` | `registrations.read` + `events.read` | The default roster excludes the waitlist. Use `registration_status=WAITLISTED` without filters for queue order by `waitlisted_at`, then registration ID. |
| POST | `/{event_id}/waitlist/promote` | `checkins.record` + roster access + event management scope, plus `events.update` for expansion | Before the open event starts, submit `count` (1–100), `first_id` (first registration ID) and `expected_total`. A changed head or size returns 409. Returns `promoted_count`, `capacity` and a nullable `next_id` for continuing a larger selection. |
| GET | `/{event_id}/participants/export` | `registrations.read` + `events.read` | Export all matching roster rows as CSV or Excel |
| POST | `/{event_id}/participants/attendance/import` | `checkins.record` | Validate and import per-day Present/Absent attendance from CSV or Excel |
| GET | `/{event_id}/participants/{registration_id}` | `registrations.read` + `events.read` | Read one participant's registration, withdrawal, and attendance details |
| PATCH | `/{event_id}/participants/bulk-attendance` | `checkins.record` | Mark up to 100 selected registered participants present or absent |
| GET | `/{event_id}/sessions/{session_id}/attendance-attachments` | `registrations.read` + event visibility | List files attached to one event day |
| POST | `/{event_id}/sessions/{session_id}/attendance-attachments` | `checkins.record` + event management | Attach a verified private file to an event day |
| DELETE | `/{event_id}/sessions/{session_id}/attendance-attachments/{file_id}` | `checkins.record` + event management | Remove an attendance file from one event day |
| GET | `/{event_id}/sessions/{session_id}/attendance-attachments/{file_id}/download-url` | `registrations.read` + event visibility | Create a short-lived download URL for day-level attendance evidence |
| GET | `/{event_id}/report` | `events.read` | Read the post-completion report, if submitted |
| PUT | `/{event_id}/report` | `events.update` | An authorized creator or co-manager saves a draft or submits a report |
| POST | `/{event_id}/report/revision` | `events.update` | Reopen a submitted report for editing |
| GET | `/{event_id}/report/export` | `events.read` | Export the saved report in the Y-VIA template as DOCX or PDF |
| GET | `/my-feedback` | `activities.read` | List the current volunteer's attended completed events and own feedback |
| GET | `/my-participation` | `activities.read` | List the current volunteer's registered events, attendance, and feedback |
| GET | `/my-participation/summary` | `activities.read` | Count upcoming registrations and past event days awaiting attendance confirmation for the current volunteer |
| PUT | `/{event_id}/feedback/me` | `registrations.create` | Submit one read-only feedback response after attending an event |
| GET | `/{event_id}/feedback` | `events.read` | Paginated feedback for an event the actor can view |
| GET | `/{event_id}/feedback/summary` | `events.read` | Aggregate response counts for configured feedback questions |
| GET | `/{event_id}/feedback/export` | `events.read` | Download all visible event feedback responses as CSV |
| DELETE | `/{event_id}/feedback` | `events.update` | Permanently delete all feedback responses for an event; only the event creator or an `events.manage_all` actor may do this |
| DELETE | `/{event_id}/feedback/{feedback_id}` | `events.update` | Permanently delete one response from the event; only the event creator or an `events.manage_all` actor may do this |
| GET | `/{event_id}/report/attachments/{file_id}/download-url` | `events.read` | Download evidence attached to the event report |
| GET | `/{event_id}/attachments/{file_id}/download-url` | Event manager or active volunteer | Create a short-lived download URL for a file attached to an event they can view |
| GET | `/{event_id}/attendance-qr` | `events.read` | Generate the check-in and check-out QR images for a published event |
| GET | `/{event_id}/attendance/status` | `activities.read` | Read the signed-in volunteer's attendance for the event or selected day |
| POST | `/attendance/scan` | `activities.read` | Record the signed-in volunteer's check-in or check-out from a coordinator QR |
| GET | `/{event_id}/certificate/me` | `activities.read` | Retrieve certificate details after verified attendance |
| GET | `/{event_id}/certificate/me/pdf` | `activities.read` | Download the issued certificate PDF |
| GET | `/certificates/me` | `profile.read` + owner scope | Page through the current account’s downloadable event and badge certificates |
| GET | `/certificates/me/{certificate_id}/pdf` | `profile.read` + owner scope | Preview or download an owned certificate by ID |
| GET | `/certificate-templates/active/preview/pdf` | `events.create`, `events.update`, or `certificate_templates.read` | Preview the currently active event template as a sample PDF while planning an event; no certificate is issued |
| POST | `/certificate-templates/preview`, `/certificate-templates/preview/pdf` | `certificate_templates.create` | Render an unsaved template draft as HTML or a sample PDF |
| GET, POST | `/{event_id}/certificate-requests` | `events.update` + current event management scope | Read status and eligible count, or request certificates with a rationale |
| POST | `/{event_id}/certificate-requests/issue` | `events.update` + `certificates.issue_events` + current event management scope | Authorize issuance directly for a reviewed recipient version |
| GET | `/certificate-requests` | `certificates.review_events` | List requests with optional status and pagination |
| GET | `/certificate-requests/{request_id}` | `certificates.review_events` | Read the current eligible count and the recipient version for review |
| POST | `/certificate-requests/{request_id}/approve` | `certificates.review_events` | Approve the reviewed recipient version and queue generation |
| POST | `/certificate-requests/{request_id}/reject` | `certificates.review_events` | Reject with a reason and retain the decision |
| POST | `/certificate-requests/{request_id}/retry` | `certificates.review_events` | Resume an approved issuance after generation fails |
| GET | `/certificates/badges/{award_id}/pdf` | `profile.read` + certificate ownership | Download an issued badge certificate |
| GET | `/certificates/verify/{code_or_id}` | Public, rate limited | Check a certificate by its readable ID (or an older link's UUID) |
| GET | `/certificates/verify/{code_or_id}/preview` | Public, rate limited | The certificate's HTML drawn from its signed facts, without signature images; valid schema-2 certificates only, otherwise 404 |
| GET | `/certificates` | `certificates.revoke` | List all issued certificates with search, type and status filters |
| GET | `/{event_id}/certificates` | `events.update` + event management scope, or `certificates.revoke` | List an event's issued certificates |
| POST | `/certificates/{certificate_id}/verify-cid` | `events.read` + event management scope | Optionally compare a supplied CID without returning it |
| POST | `/certificates/{certificate_id}/revoke` | `events.update` + event management scope, or `certificates.revoke` for any certificate | Revoke with a reason; audited and the volunteer is notified |
| PUT | `/{event_id}` | `events.update` | Edit a draft, rejected event, or upcoming published event |
| POST | `/{event_id}/publish` | `events.publish` | Publish directly or submit for approval based on coordinator scope |
| POST | `/{event_id}/unpublish` | `events.publish` | Return an upcoming published event without protected history to Draft |
| POST | `/{event_id}/registration/close` | `events.update` | Stop new registrations now for an upcoming published event |
| POST | `/{event_id}/registration/reopen` | `events.update` | Restore the deadline that was in force before registration closed early |
| POST | `/{event_id}/review` | `events.approve` | Approve or reject a pending event |
| POST | `/{event_id}/cancel` | `events.cancel` | Cancel an open or pending event |
| POST | `/{event_id}/archive` | `events.archive` | Finalize a completed event's records (stored as `ARCHIVED`) |
| DELETE | `/{event_id}/registrations/me` | `registrations.cancel` | Withdraw the current volunteer's registration with a reason |
| DELETE | `/{event_id}` | `events.delete` | Permanently delete an eligible event without protected history |

## List and filter events

`GET /api/v1/events` returns a paginated list within the caller's event visibility scope. It accepts `page`, `page_size`, `search`, `status`, `approval_status`, and repeated `event_type_ids`, `focus_area_ids`, `sdg_ids`, and `gnh_pillar_ids`, plus `participation_format`, `start_at_from`, and `start_at_to`. Search matches event title, event type, venue/address, and organiser name or email. Multiple selected values within an event type, focus area, SDG, or GNH filter match any of those values; separate filters are combined. Start date/time bounds are inclusive and must be timezone-aware ISO datetimes. The management UI converts the user's local date/time inputs to ISO timestamps before requesting the list.

`scope=mine` limits the list to events the caller created or co-manages; the default `scope=all` returns the full visibility scope. `GET /summary` accepts the same `scope`. The Manage Events page opens on My events for people with `events.manage_all` or `events.approve`; others see only their own events, so they get no choice. For reviewers without `events.manage_all`, `awaiting_approval` counts every event awaiting review, matching the events they can review in the list.

Drafts are private to their creator and co-managers. `events.manage_all` covers every other status but not someone else's draft: lists, the calendar, summary counts, detail and attachment reads, and every management action return or count nothing for it (404 for direct requests). An event becomes visible to others when it is submitted or published, and returns to private when unpublished to Draft. Reports and programme analytics never include drafts, and a coordinator's portfolio lists no draft as coordinated experience.

Supported status values are `DRAFT`, `PENDING_APPROVAL`, `OPEN`, `FULL`, `REJECTED`, `COMPLETED`, `CANCELLED`, and `ARCHIVED`. `approval_status` accepts `NOT_SUBMITTED`, `PENDING`, `APPROVED`, or `REJECTED`; use it to distinguish approved events from direct-published events that have no review record. `participation_format` accepts `IN_PERSON`, `VIRTUAL`, or `HYBRID`.

## Manage published events

Events may start later the same day. Publishing or submitting for approval needs the start at least 30 minutes ahead, so volunteers can still see and register; approval itself only needs a future start. The editor applies the same rule, but an unchanged start of a live event may stay.

`POST /{event_id}/registration/close` sets the deadline to now and keeps the earlier deadline in `registration_scheduled_closes_at`. Registered volunteers keep their places, and waitlisted volunteers can still be promoted when someone withdraws. `POST /{event_id}/registration/reopen` restores the held-back deadline while it is still in the future and no later than the start; otherwise edit the event to set a new deadline. Editing the deadline clears the held-back one. Both need event management access (creator, co-manager or `events.manage_all`), an upcoming published event, and no pending change request. Closing only narrows access, so it needs no approval. Both actions are audited as `REGISTRATION_CLOSED` / `REGISTRATION_REOPENED`.

Event mutations require the corresponding permission and event management access. Rejected events remain editable and publishable by their creators. Publication and approval require a future start and registration deadline. Unpublishing returns the event to Draft, removes it from volunteer discovery, and retains previous review decisions. Publishing again uses the current publication policy.

For directly published events, coordinators can confirm an increase when promoting the first volunteers in queue order. Include `increase_capacity` with `expected_capacity` and `expected_registered`. The server checks both under the event lock and rejects stale counts, pending changes and increases above 50,000. Each batch uses existing places first, adds only the places needed for eligible registrations, and records the increase in the audit log in the same transaction. Without this option promotion uses only available places. Events published through approval still require a capacity change through Edit event before promotion into additional places.

Delete and unpublish return 409 when registration history exists, including withdrawn registrations, or when an event has feedback, an event report, attendance evidence, service-hour records, or certificates. Management list responses expose `has_protected_history` for action availability. Active review prevents deletion or unpublishing. Use cancellation to call off an event and keep its records.

Upcoming published events can be edited even when full or after registration closes. Once volunteers register, the schedule, location, meeting details, audience, eligibility, allowance, and credited hours are locked, and capacity must cover existing registrations. Events subject to approval keep the existing change-review workflow. The reviewer rechecks current registrations before applying proposed changes.

## Event coordinators

The creator is the lead coordinator. After a published, uncancelled event ends, creator credit requires at least one registered participant confirmed present and resolved attendance for every active registration on every event day. Report status and record locking do not affect eligibility. This also applies to separate coordination hours for the creator on the same event. Daily sessions determine the credited time ranges where configured. Service-hour totals merge overlapping time ranges with verified participation and manually reviewed contributions.

The managed event detail response includes `creator_credit_eligible`, calculated from the same rules as service progress. Other event responses can leave it null.

**Create and run events** grants `events.archive`. Only the creator or a user with `events.manage_all` can use it to finalize completed records after attendance reviews are resolved. Cancellation and deletion stay in the separate **Cancel and delete events** permission.

The event creator or an administrator with `events.coordinators` and `events.update` can add a coordinator to a published event in the Contributions tab. The existing coordinator-contributions POST accepts `manages_event: true` to grant access and `false` to revoke it. The additional coordinator must have an active coordinator role and assignment, and each event action still requires its usual permission. Additional coordinators can edit event details, manage attendance, and work on reports. Audience changes and lifecycle actions require event ownership or administrative access. Coordinator grants require the event creator or an administrator with the coordinator management permission. Additional coordinators submit their own hours through the existing review process.

## Create and update drafts

The editor sends a generated UUID as `draft_id` with its first `POST /api/v1/events`. Repeating the create with the same ID returns the creator's existing record. Subsequent edits use `PUT /{event_id}`. A registration deadline may precede the event start and must be at or before the event end. Publication requires a future start and a future deadline.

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
  "meeting_platform": null,
  "meeting_platform_name": null,
  "meeting_link": null,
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
  "attachment_file_ids": [],
  "banner_file_id": null,
  "timezone_name": "Asia/Thimphu"
}
```

`event_type_id` is required. `venue_name` holds the physical venue or meeting point for in-person and hybrid events. Virtual and hybrid events also accept `meeting_platform` (`GOOGLE_MEET`, `ZOOM`, or `OTHER`) and an HTTPS `meeting_link` of at most 2,048 characters. Set `meeting_platform_name` (at most 100 characters) when choosing `OTHER`. In-person events clear the meeting fields. Dates are nullable while drafting, but supplied datetimes must include a timezone. End must follow start; registration close must be no later than the event end date. Capacity is 1–50,000. Age values are 0–120 and minimum cannot exceed maximum. When `allowance_provided` is true, set a positive `allowance_amount` (Nu., up to two decimal places) and `allowance_payment_basis` (`FIXED_AMOUNT`, `PER_DAY`, or `PER_HOUR`) before submitting. Drafts may omit these until the volunteer requirements step is complete. When allowance is false, both detail fields must be null. Formats: `IN_PERSON`, `VIRTUAL`, `HYBRID`; gender: `ALL`, `FEMALE`, `MALE`, `OTHER`, `PREFER_NOT_TO_SAY`; visibility: `ALL_VOLUNTEERS`, `RESTRICTED`. Each related-ID list is unique and bounded. Inactive or unknown catalog IDs are rejected.

`timezone_name` is an IANA time-zone identifier, defaulting to `Asia/Thimphu`. The submitted start, end, and registration deadline offsets must match that zone at each scheduled date. The registration deadline must be no later than the event start, and a new or changed deadline must be later than now; an unchanged past deadline can stay so other details remain editable. The event response retains the zone; event schedule displays use it regardless of the viewer's device zone. The UI resolves daylight-saving gaps before submission and uses the earlier occurrence for an ambiguous repeated local time.

When the start and end dates differ in the event time zone, the form initially creates one daily session per date. Coordinators can use one shared schedule, adjust individual session dates/times/hours, and add or remove session dates. Each `sessions` item supplies `start_at`, `end_at`, and the volunteer hours credited for that day; dates must be unique and ordered, each session must fit within one local date, and event start/end must match the first/last session. The server ensures credited hours do not exceed each session's duration. Set `single_overnight_session` to `true` only when the activity runs continuously across midnight; in that case the schedule remains one event-wide attendance session. After attendance exists for a daily schedule, changing its dates, times, or credited hours is rejected to preserve attendance history.

For `RESTRICTED` visibility, event managers with `events.manage_all` can set `organization_ids` (active organizations), `dzongkhag_ids` (active Bhutan Dzongkhags), and `audience_user_ids` (active accounts). Matching any target gives access to the event. A restricted event needs at least one target to publish. All three lists must be empty for `ALL_VOLUNTEERS`. Management responses include the corresponding audience summaries. Volunteer responses omit the names and IDs of individually targeted users.

Before publication, the server requires a start/end, registration deadline, a venue name or meeting point for in-person or hybrid events, and a meeting platform and link for virtual or hybrid events. The event editor restricts the registration deadline date to the event dates. Previously saved earlier deadlines remain valid. Registration remains available until the deadline or event end. When allowance is enabled, amount and payment basis are also required. Drafts can be saved while these details are being prepared. Management event reads include the meeting link. The volunteer detail response exposes it only when the current user's registration is active. All event routes carrying a meeting link use `Cache-Control: no-store`.

`description` and `venue_name` accept plain text or limited rich text HTML (paragraphs, headings, emphasis, lists, alignment, hex text and highlight colors, and safe links). The server sanitizes markup before saving and returning it. Visible text is limited to 10,000 words for description and 255 words for venue; submitted markup is limited to 500,000 characters per field. Render these fields as HTML only from the sanitized API response.

## Lifecycle actions

Review body:

```json
{ "decision": "APPROVE", "comment": "Optional reviewer note." }
```

Decision is `APPROVE` or `REJECT`. Approval changes status to `OPEN`; rejection changes it to `REJECTED`. Only the event creator may revise and resubmit a rejected event, with `events.update` and `events.publish` respectively. Saving revisions keeps the event `REJECTED` until resubmission. The UI requires a comment for rejection; the API accepts an optional comment up to 2,000 characters. Cancellation body is `{ "reason": "Reason for cancellation" }` with 3–2,000 characters. Finalizing (the `archive` endpoint) is allowed only for completed events; cancelled events are already locked. Only a draft can be deleted.

Publication requires the appropriate event permission. Actors with `events.manage_all` can publish directly to any supported audience. Cluster coordinators continue to publish directly to active members of their assigned Organizations / Institutions. Dzongkhag coordinators submit events for YDF administrator approval; they can target all volunteers in their assigned Dzongkhags or select active Organizations / Institutions located within those Dzongkhags. `GET /submission-policy` returns the current assigned Dzongkhags and permitted Organizations / Institutions. Approval changes a submitted event to `OPEN`; until then it remains `PENDING_APPROVAL`. Existing published events keep their recorded audiences until edited.

The response has status, approval status/comment, lifecycle timestamps, catalog names, attachment metadata, `registered_count`, and `participated_count`. Registered means an active registration. Participated counts active registrations with attendance marked `PRESENT`. `COMPLETED` is derived when an `OPEN` event's end time has passed; `FULL` is derived when an upcoming open event reaches its capacity. The summary returns separate open and full totals.

## Volunteer feedback

`GET /api/v1/events/my-participation` lists a volunteer's active registrations, event details, attendance status, check-in/out times, and own feedback. It requires `activities.read` and an active `VOLUNTEER` role. Query parameters are `period` (`ALL`, `UPCOMING`, or `COMPLETED`, default `ALL`), `page`, `page_size` (maximum 100), and optional `search` (event title, description, event type, or venue). Cancelled registrations and cancelled or unpublished events are omitted. Upcoming events have a future start time; completed events are marked completed/archived or have passed their scheduled end time. Registered volunteers can use the My Participation page to scan the event's QR codes during event hours.

`GET /api/v1/events/my-participation/summary` returns counts across all of the volunteer's active registrations. `upcoming_events` counts future published, non-cancelled events. `attendance_days_awaiting_confirmation` counts each session whose end time has passed without a final Present or Absent mark; future sessions do not count. Older events without daily sessions contribute at most one day after the event ends. The endpoint is scoped to the signed-in volunteer and requires `activities.read`.

Volunteers with an active `VOLUNTEER` role and `activities.read` can list their completed events at `GET /my-feedback`. An event is included when the volunteer has an active registration marked `PRESENT`, the event has completed or its scheduled end time has passed, and it was not cancelled. `PUT /{event_id}/feedback/me` accepts `custom_answers` keyed by configured question UUID and an optional `content` comment (up to 300 words). Event creators may configure up to nine questions on the event using `feedback_questions`; supported response types are `RATING` (2–10 point scale), `YES_NO`, `SINGLE_CHOICE`, `MULTIPLE_CHOICE`, `SHORT_TEXT` (up to 80 words), and `LONG_TEXT` (up to 300 words). Question prompts are limited to 30 words. Choice questions require 2–8 unique options, each limited to 20 words. Required questions must be answered. Only the event creator or an actor with `events.manage_all` may update questions through `PUT /{event_id}/feedback-questions`; this is permitted for published events until the first feedback response is submitted. After the first response, question configuration is locked and attempts to change it return 409. Responses can be read through `GET /my-feedback`, `GET /my-participation`, or the volunteer detail route. `GET /{event_id}/feedback` returns paginated responses with the volunteer's display name, custom answers, optional comment, and submission time; it is restricted by the actor's `events.read` permission and event visibility. It accepts optional `search` (volunteer name, email, or comment), `rating` (1-10), `has_comment` (boolean), and `sort_by` (`newest`, `oldest`, `lowest_rating`, `highest_rating`) filters. `GET /{event_id}/feedback/summary` returns total responses, each question's answered count and option counts, plus rating averages and distributions. For short and long text questions, the summary includes up to the 100 most recent non-empty answers. `GET /{event_id}/feedback/answers` pages through the answers to one written question. Pass `question_id`, optional `search` against the answer, and `sort_by=newest|oldest`. This view returns only the answer, response ID, and submission time.

`GET /{event_id}/feedback/export` accepts `format=csv|xlsx` and `view=summary|question|individual`. Summary exports per-question counts with an optional question search. Question exports answers to the specified `question_id` and accepts answer search and ordering. Individual exports responses using the same filters as the response list. Without parameters the endpoint continues to return the full event response CSV. Every read and export requires `events.read` and enforces event visibility. `DELETE /{event_id}/feedback` requires `events.update` plus creator or `events.manage_all` ownership scope and permanently removes every response for the event; it returns the number removed. The organizer interface asks for confirmation before issuing this request. Since the question lock is based on stored responses, deleting all responses allows feedback questions to be edited again.

## Attendance QR codes

`GET /api/v1/events/{event_id}/attendance-qr` generates separate PNG and PDF QR codes for `CHECK_IN` and `CHECK_OUT` using Python `qrcode`. Each code opens the volunteer event page with a compact URL-safe token (`?a=`) encoding the event, attendance action, and optional session as UUID bytes. Older `?attendance=` links remain valid. For an event with daily sessions, `sessions` contains a separate pair for every session date; each PDF labels the day and credited hours. The top-level pair remains for compatibility and refers to the first session. Events without daily sessions use the top-level pair. Codes are generated on demand and no QR file is persisted. This management route requires `events.read` and event visibility.

`GET /api/v1/events/{event_id}/attendance/status` returns only the signed-in volunteer's check-in, check-out, and attendance status. Pass `session_id` for a daily-session event. The route requires an active registration; it does not change attendance.

The notification worker queues one QR attendance reminder when a published, non-cancelled event is within 24 hours of starting. It targets volunteers with an active registration and reminds them to scan at arrival and departure. Delivery uses the volunteer's event notification preferences and the normal durable notification/email queues; cancelled registrations and events are excluded.

`POST /api/v1/events/attendance/scan` accepts `{ "qr_payload": "<attendance link or legacy QR JSON>" }`. It requires `activities.read` and an active `VOLUNTEER` role. The volunteer event page sends this request only after the volunteer confirms Check in or Check out. Opening a QR link while signed out returns the volunteer to that event page after sign-in. The volunteer must have an active registration. Volunteer QR check-in opens 30 minutes before the scheduled start. The check-out window opens one hour before the start and requires a recorded check-in. Check-in closes at the scheduled end and check-out closes three hours later. These limits are inclusive and apply separately to each event day. Check-out requires a check-in for the same session. A pending missing check-out can be completed during the grace period and still requires review. Coordinator decisions and finalized records stay locked. Single-session events keep the event-wide scan flow. Scans are idempotent for each volunteer, event day, and action. Invalid QR content returns 422; unregistered volunteers receive 403; scans outside the applicable hours or check-out before check-in return 409. The response includes the session ID and date when applicable. The My Participation page uses the browser camera with native QR detection when available and a JavaScript image decoder otherwise; it opens the event page for confirmation. Text-paste remains available when camera access fails.

Event managers with live coordinator scope and administrators with both `events.update` and `events.manage_all` can submit a `rationale` after a published event ends. A separate authorized reviewer approves the request, including requests started by an administrator. Completed events that were later archived remain eligible when they were never cancelled. The event view shows up to 20 recent requests. The administrator queue retains all requests and decisions. A rejection requires a `reason` and opens the event for another request.

Direct issuance needs `certificates.issue_events`, part of the **Approve and revoke certificates** permission. A holder still needs `events.update` and live event management access. An authorized client receives `direct_issue_recipient_version` and the current eligible count from the event's certificate status. It posts that version and a `rationale` to `/issue`. VMIS locks the event, rejects a changed recipient set or an existing pending request with 409, and records the authorizing actor, rationale, and immutable recipient snapshot before queuing the same signing and PDF generation used by reviewed requests. An approved direct batch can be retried without creating a second batch. Direct authorization is marked `issued_directly` in history and recorded as `direct_issue` in the audit log.

The approval endpoint accepts the `recipient_version` from the review detail. VMIS locks the event, rechecks the registration and verified service-hour records, and returns 409 if recipients or their approved hours changed. Eligible recipients have a registered, present attendance record without an unresolved review and verified service hours. Previously issued registrations, including revoked certificates, remain in history. An approval records the registration IDs and hours before any generation begins. The same approved request is used on retry, with one issued certificate per registration. The review states are `PENDING`, `REJECTED`, `ISSUING`, `ISSUED`, and `FAILED`.

The existing reconciliation worker signs each approved certificate, renders and stores its PDF once, and notifies the recipient when the PDF is ready. The first successful certificate pins the template version for the remaining recipients. Approval and rejection each notify the requester. Repeated approvals return the same issuance. If signing or rendering fails, an administrator can retry the remaining recipients without reopening approval.

For badge rules, `award_certificate_when_earned` defaults to false. The verified service-hours award transaction captures the badge name and certificate entitlement for new awards. The worker retries failed badge certificates automatically. Badge certificates use the active BADGE template. The certificate uses the badge name captured at award time and appears in Volunteer Progress.

The event and badge download routes require certificate ownership and read a signed snapshot. **My profile → My certificates** lists both kinds through the same owner-only, paginated endpoint. The list excludes revoked certificates and PDFs still being prepared, and the profile preview and download route rechecks ownership and readiness on every request. Public verification reports the event title or badge earned, the certificate status, and its signature validity. CID matching remains available for event managers. Downloads return the PDF stored at issuance, whose SHA-256 is recorded. The signature covers the certificate's facts and the printed ID and QR code link to the public check. See [certificate signing](certificate-signing.md#how-a-certificate-is-made-checkable).

Certificate issuance selects the administrator's currently active template under the same transaction lock used for template activation. An event's previously selected template version does not override that choice for new certificates. Each already issued certificate retains its signed snapshot and original design. A correction changes eligibility for future issuance. An issued certificate remains valid until an authorized organizer explicitly revokes it. Signing and PDF storage are separate steps; a certificate is shown to its volunteer only after its PDF is stored, and rendering failures retry with backoff.

Volunteer check-in records arrival. Volunteer check-out records departure and sets `attendance_review_required`. An authorized coordinator must confirm Present before VMIS credits the configured hours. Replaying a recorded scan returns the stored timestamp and current review state, including after the scheduled window. A scan cannot replace a coordinator's decision. The printed QR code can be shared, so coordinators should use their roster and other attendance evidence when reviewing scans.

Present and Absent decisions can be corrected until the event's records are finalized. Staff can mark Present once the event or selected day starts, and Absent once it ends. The same timing and scope rules apply to individual, bulk and imported decisions. A change to Absent removes verified credit for the event or selected day. Scan timestamps remain as evidence and service-hour history records the resulting credit changes. Daily credit is the sum of confirmed Present sessions. Progress counts the hours of checked-in days awaiting review after their scheduled end, including days of a partially credited event. Earned automatic badges persist after a correction and remain unique per volunteer and rule.

## Event reports

The scheduled end closes new registrations and makes the event report available. The periodic notification reconciliation task finalizes eligible events in bounded batches. Staff roster access and certificate issuance can finalize an individual event when the worker is unavailable. Finalization persists the completion time and marks unresolved attendance for review without reopening prior decisions. Completed events can be finalized after the active registrations' reviews are resolved. Cancelled events keep their records and are not finalized.

### Finalizing event records

Finalizing locks a completed event's attendance, attendance files and service hours. The status stays `ARCHIVED` in the API and database; the interface shows it as Finalized. Attendance changes, attendance file changes, service-hour edits and service-hour reviews return 409 afterwards. The event report, feedback, certificate requests and certificate issuance remain available, and verified hours keep counting. Each finalization writes an audit entry (`event` / `FINALIZED`) recording the actor, or no actor with `automatic: true` when the scheduler did it.

`GET /api/v1/events/settings` returns `{ auto_finalize_enabled, auto_finalize_after_days, minimum_gap_minutes, admins_earn_service_hours, version, updated_at }`. Until an administrator saves them, the defaults are on and 14 days, with `version` 0, and administrators do not earn hours. `PUT /api/v1/events/settings` takes `{ auto_finalize_enabled, auto_finalize_after_days, version }` with optional `minimum_gap_minutes` and `admins_earn_service_hours`, which keep their saved values when omitted; days must be 1–90, and a stale `version` returns 409. Changes are audited as `event_settings` / `UPDATED`. Both require `events.settings.*`, granted through the **Change programme settings** permission.

The notifications scheduler tick finalizes, in bounded batches, completed and uncancelled events whose attendance is finalized and whose end is older than the waiting period. Events with unresolved attendance reviews are skipped, never forced. Revision `20261217_0160` adds the `event_settings` table.

The event creator with active reporting scope or an active co-manager can edit reports with `events.update`. Other users with event visibility may read and export the report, but `events.manage_all` does not grant report editing rights. The report is available for a completed event and follows the Y-VIA template: overview, activity partners/outcomes, one initiative, achievements, challenges/risks, opportunities, budget and upcoming plans. `event_summary` and `results_challenges` (shown as Overview and Key achievements) are required. Narrative fields accept up to 10,000 visible words and 500,000 markup characters each; the server sanitizes markup before saving and returning it. Budget values must be nonnegative; balance is calculated as funds raised + funds received − expenditure. Event dates, location, confirmed-present gender totals, registrations, organization/Dzongkhag metadata, preparer and submission date are populated from VMIS. Optional evidence uses up to 10 verified PNG/JPEG files, no larger than 5 MB each, uploaded through the private file API with purpose `GENERAL_PRIVATE_IMAGE`.

- `GET /api/v1/events/{event_id}/report` requires `events.read`; returns the report or `null`.
- `GET /api/v1/events/reports` requires `events.read`. It includes completed published events with no report and orders rows by returned, not submitted, draft and submitted, then newest event first. Search matches event title, type and venue. The `report_status` filter accepts `RETURNED`, `NOT_SUBMITTED`, `DRAFT` and `SUBMITTED` (including legacy approvals). Missing reports have no report ID or submission date. Managers track their own and co-managed events. District reviewers also track Cluster events in their live reporting area. Administrators with `events.manage_all` track all completed events. Only managers can open draft rows from the tracker. Use `can_open`, `can_edit` and `can_return` for row actions.
- `GET /api/v1/events/reports/summary` requires `events.read` and returns totals for the same scope and optional search across all pages. The sidebar counts missing, draft and returned reports without search filters.
- Submission completes an event report. The review stage identifies who can return it. Cluster submissions go to the assigned Dzongkhag reviewer and Dzongkhag submissions go to YDF Admin. The report detail exposes `can_return`. Reviewers use `POST /api/v1/admin/reports/{report_id}/transition` with `RETURN`, a reason of 3?2,000 characters and the displayed `submitted_at` to detect stale revisions. Forwarding and approval are disabled for event reports. Returned reports require corrections and resubmission before inclusion in consolidation. Historical approvals stay locked. Periodic reporting keeps its own review workflow.
- `PUT /api/v1/events/{event_id}/report` requires `events.update` and report editing access. It accepts narrative fields, initiative details, nonnegative `funds_raised`, `funds_received`, and `expenditure`, and up to 10 `attachment_file_ids`. Use `SAVE_DRAFT` or `SUBMIT` only on new, draft or returned reports.
- `POST /api/v1/events/{event_id}/report/revision` accepts the current `submitted_at` and an `action`. The report read response supplies `revision_action`. Use `WITHDRAW` on any submitted report, including previously reviewed submissions. This clears outstanding edit requests, preserves the submitted version and restores a draft with its review destination. Stale or locked transitions return 409. Approved reports stay locked.
- Revision drafts cannot be deleted. VMIS stores the previous submission and attachment references before editing, audits saves and transitions, and sends in-app notifications to active reviewers for withdrawals and resubmissions. Reads include `last_edited_at`, `resubmitted_at`, `is_revision` and chronological `activity` entries with an action, timestamp, profile name and account email when available. The timeline includes only `submit`, `return` and `resubmit`. The submitter, event creator, active co-managers, event administrators and assigned reviewers can see the return `reason` and resubmission `changes` with field names, previous values and updated values. Comparisons use consecutive submissions and include attachment names only. A null comparison means details are unavailable. An empty list means no tracked field changed. Full snapshots remain private. The timeline is stored in `event_report_actions`, separately from audit logs and their retention. Migration `20261228_0175` copies prior activity from audit records. It cannot restore earlier overwritten content.
- `GET /api/v1/events/{event_id}/report/export` requires `events.read` and a saved report. It returns the filled Y-VIA template as DOCX; `format=pdf` is rejected with 422. Open the file in Word or Google Docs to save a PDF.
- `GET /api/v1/events/{event_id}/report/attachments/{file_id}/download-url` requires `events.read` and verifies the file is attached to that event's report.

The UI exposes the report form after the event's end time and presents existing report contents and downloadable evidence to event viewers.

## Scheduling commitments

Revision `20261227_0173` adds `minimum_gap_minutes` to Event Settings (default 60, whole minutes 0–1440). Zero permits adjacent events. Overlaps are always blocked. Compare each session separately, using Asia/Thimphu for the calendar date of the earlier end and later start. Different dates require no extra gap.

Creators, assigned event managers and registered volunteers share a schedule. Pending publication reserves time. Drafts, rejected or cancelled events, withdrawn registrations and waitlists do not. Publication, approval, schedule changes, manager assignment, registration and waitlist promotion check conflicts under a transaction-scoped per-person lock. A pending edit retains the published schedule until approval, when the proposal is checked again. Existing registrations lock schedule edits. Settings changes apply to new commitments without cancelling existing ones.

Conflicts return HTTP 409. Registration errors use `SCHEDULE_CONFLICT`. When a place opens, conflicting waitlist entries are cancelled and notified in-app. Automatic promotion continues in join order. Manual promotion respects the selected prefix and increases capacity only for actual promotions.

## Volunteer registration and attendance

`GET /api/v1/events/opportunities` requires `activities.read`, including for new applicants. It returns upcoming published events within the caller's audience while registration is open or the caller has an active registration. `audience=ALL` includes national and matching targeted events. `audience=ORGANIZATION` matches any active organization membership. `audience=DESIGNATED` includes matching organization, Dzongkhag and individual targets. Optional `search` matches event title, description and event type. The optional `participation_format` filter accepts `IN_PERSON`, `VIRTUAL`, or `HYBRID` and applies before pagination on both opportunities and saved events. Each item includes `audience_matches`, `is_saved`, `current_user_registered`, and `current_user_waitlisted`.

`GET /api/v1/events/saved` lists only the caller's saved published, non-cancelled events, including completed and archived events, regardless of current audience membership. `POST /api/v1/events/{event_id}/saved` saves an upcoming published event without an audience requirement; repeating the request is safe. `DELETE /api/v1/events/{event_id}/saved` removes it and is also safe to repeat. Saved events require `activities.read` and an active `VOLUNTEER` role.

`GET /api/v1/events/{event_id}/volunteer-view` returns published, non-cancelled event details when the caller matches the audience or already has a registration record. The response includes the caller's own registration, attendance and feedback state, withdrawal date and reason where applicable, and `current_user_audience_matches`. For Dzongkhag targeting, the server uses the caller's current address or an active organization membership's location and includes parent locations. The event venue does not affect the audience. Bookmarks and event attachments also enforce audience access.

`POST /api/v1/events/{event_id}/registrations` requires `registrations.create`. The server checks the audience, volunteer profile completion, verified email, required verified consent under the onboarding policy, and any other applicable participation and event requirements. Event row locking prevents concurrent registrations from exceeding capacity. Repeated registration is idempotent. When full, eligible volunteers can use `POST /api/v1/events/{event_id}/registrations/waitlist` to join the FIFO waitlist. `DELETE /api/v1/events/{event_id}/registrations/me` requires `registrations.cancel` and is allowed before the event starts. Confirmed registrants provide a 3–2,000 character reason; waitlisted volunteers can leave without one. Withdrawing from a confirmed place promotes the first currently eligible waitlisted volunteer in the same transaction and sends them a notification. Waitlisted volunteers do not count toward capacity or attendance. Re-registering clears the previous withdrawal reason.

`GET /api/v1/events/{event_id}/participants` requires `events.read` and `registrations.read`, plus the existing event record visibility policy. It returns registered and withdrawn volunteers; waitlisted volunteers are not exposed in the participation roster. `GET /api/v1/events/{event_id}/participants/{registration_id}` uses the same permissions and visibility policy and returns the same participant fields for one registration; the detail view includes `session_attendance` for daily-session events. The list supports `page`, `page_size`, `search`, `registration_status` (`REGISTERED`, `CANCELLED`), `attendance_status` (`NOT_MARKED`, `PRESENT`, `ABSENT`, `REVIEW_REQUIRED`), and optional `session_id`. When `session_id` is supplied, attendance filtering is scoped to that event session; without it, the attendance filter uses the event-wide summary. `GET /api/v1/events/{event_id}/participants/attendance-summary?session_id=<session UUID>` returns registered, present, absent, not-marked, and review-required counts for that one session, using an aggregate query rather than loading the roster. When an event with daily sessions is completed, each day without a resolved `PRESENT` or `ABSENT` decision is flagged for coordinator review. Coordinators can mark a day present or absent if scans were missed; absent can be recorded only after that day ends. For a daily-session event, send `{"action":"PRESENT","session_id":"<session UUID>"}`, `{"action":"ABSENT","session_id":"<session UUID>"}`, or `{"action":"NOT_MARKED","session_id":"<session UUID>"}` to `PATCH /api/v1/events/{event_id}/participants/{registration_id}/attendance`. Per-day credited hours are assigned while creating the event and are summed only for days marked present; scan timestamps do not calculate credited hours. `PATCH /api/v1/events/{event_id}/participants/bulk-attendance` accepts a `session_id` for daily-session events and applies the selected `PRESENT` or `ABSENT` decision only to that day. For a single-session event, the existing event-wide attendance actions remain available. Finalizing is blocked until all attendance reviews are resolved. Registered and participated counts still include only active registrations. Re-registering clears the previous withdrawal reason. Existing role grants are not broadened by this feature; administrators can grant the permissions through Roles & Permissions.

The participant roster includes validated, short-lived private avatar download URLs for the current page only.

`GET /api/v1/events/{event_id}/participants/export` accepts the roster's search, attendance, registration-status, and optional session filters with `format=csv|xlsx`. It exports all matching records, not just the visible page. Daily-session exports use one row per volunteer per day and include Registration ID for matching. `POST /api/v1/events/{event_id}/participants/attendance/import` accepts a multipart `file` and requires `session_id` for daily-session events. The file must contain `Registration ID` and `Attendance status` columns, and may contain `Coordinator note`. Present and Absent are the only import decisions. The server validates every row against active registrations for that event and applies the whole import atomically. Files are limited to 5 MB and 5,000 rows. Attendance evidence is linked to the selected event day, supports up to 10 verified private PDF/PNG/JPEG files of up to 10 MB each, and can be downloaded by users allowed to view the event. An event manager can remove a file from that day; removal detaches the file from the day.

## List filters

`GET /api/v1/events` supports `page` (default 1), `page_size` (default 20, maximum 100), `search` (title, venue name, event type, organizer email), `status`, `approval_status`, `sort_by` (`start_at` or `created_at`) and `sort_order` (`asc` or `desc`). Status values: `DRAFT`, `PENDING_APPROVAL`, `OPEN`, `FULL`, `REJECTED`, `COMPLETED`, `CANCELLED`, `ARCHIVED`. The summary returns `total`, `open`, `full`, `awaiting_approval`, `completed`, `cancelled`, and `attendance_to_review`. Coordinators see all-time counts for events they created; users with `events.manage_all` see counts across all coordinators. `total` includes archived events; `FULL` and `COMPLETED` are derived consistently with the list filters. `GET /api/v1/events/opportunities` is paginated with `page` and `page_size`.

`GET /api/v1/events/calendar?range_start=<ISO datetime>&range_end=<ISO datetime>` returns all visible events that overlap the requested interval. Both values must include timezone offsets, `range_end` must follow `range_start`, and the range cannot exceed 366 days. Events are returned ordered by start time with status and participant counts. The same event ownership/reviewer/admin visibility rules as the management list apply. The calendar uses this bounded API for day, week, month, and year views.

## Event visibility and ownership

Having `events.read` grants access to event endpoints but does not grant access to every event record. Users can list and read their own events. Users with `events.approve` can additionally see events awaiting publication review or with a pending change request in the event list. Users with `events.manage_all` can see all events; the ADMIN seeder grants this permission. Other users receive `404` for another user's event, its attachments, and attendance QR route. The summary is scoped to the creator's events for coordinators and to all events for users with `events.manage_all`, so coordinator KPIs do not include other coordinators' review queues. A user with `events.manage_all` may manage another user's draft and other permitted lifecycle actions, but only the creator may edit or resubmit a `REJECTED` event. Reviewer permission only enables review of pending events.

## Attachments

Upload attachments through the existing private file API using `GENERAL_PRIVATE_DOCUMENT`. The Events UI accepts PDF files up to 10 MB each and sends verified owned file IDs in `attachment_file_ids` when saving. The API only associates eligible, ready files owned by the actor. Event managers with `events.read` may download attachments within their management scope. Active volunteers with `activities.read` may download attachments from published events available through the volunteer event detail endpoint, including events outside their registration audience. The API verifies that the file is currently attached to that event before creating a short-lived signed URL; arbitrary file IDs return `404`. Treat the returned URL as a bearer secret and do not log or persist it.

An optional event banner uses the same private file upload flow with purpose `GENERAL_PRIVATE_IMAGE`. Upload a PNG or JPEG up to 5 MB, then submit its verified file ID as `banner_file_id`; set it to `null` to remove the current banner. Event responses include `banner_image` metadata. Retrieve its display URL through the event attachment download URL endpoint, which applies the same event visibility checks and returns a short-lived signed URL. The volunteer event detail page's Share action shares its signed-in dashboard URL; recipients must sign in and satisfy normal permission and audience checks.


Certificate designs are managed through `GET/POST /api/v1/events/certificate-templates`, `POST /api/v1/events/certificate-templates/{template_id}/activate`, and `DELETE /api/v1/events/certificate-templates/{template_id}`. Templates come in two kinds, EVENT and BADGE, each with one active version. Layout, logos, colours and fonts are fixed in code (`certificate_designs.py`); a version stores the design (CLASSIC, MODERN or FRETWORK), a title of up to 60 characters, a statement of up to 200 (`{{ }}` merge fields are rejected), the details to show and up to two signatories with optional PNG/JPEG signature images. Signature images are trimmed to their ink and their near-white background is made transparent before rendering, so a small signature on a large canvas fills the signature box; the verified digest remains that of the uploaded file. Versions saved before revision 0157 are listed read-only and cannot be activated. Each issued certificate snapshots its selected immutable template; later edits do not change prior output.

The event form can preview the current active version through `GET /api/v1/events/certificate-templates/active/preview/pdf`. It renders a non-cacheable sample PDF with placeholder volunteer and event details, without issuing a certificate. Event creators and editors may use this endpoint without access to the admin template library. The design may change if an administrator activates another version before issuance.




Reviewers with `events.approve` see approve and reject actions on a pending event's detail page. Rejection requires a 3-character minimum reason in the UI; the API accepts an optional comment up to 2,000 characters for compatibility with other clients.

## Permissions and setup

Event management uses `events.read`, `events.create`, `events.update`, `events.publish`, `events.approve`, `events.cancel`, `events.archive` (finalize records), `events.delete`, and `events.settings.read`/`events.settings.update`. Registration and roster actions use the existing `activities.read`, `registrations.create`, `registrations.cancel`, `registrations.read`, and `checkins.record` permissions. Administrators receive all permissions through the RBAC seeder. Existing VOLUNTEER and DZONGKHAG_COORDINATOR defaults include their respective registration/roster permissions; custom roles can receive permissions through the Roles & Permissions API/UI. No organization-wide coordinator grants are added here. Migration `20261014_0036` grants event authoring permissions to `CLUSTER_COORDINATOR` and `DZONGKHAG_COORDINATOR`; live assignments are still required for publication policy. `events.approve` remains a reviewer permission. For bearer login and permission assignment, see the Bruno **auth** and **roles and permissions** folders. Apply migrations from `server/` with `uv run alembic upgrade head`, then seed RBAC if using a fresh database. Event catalog selectors use the existing Event Types, Skills, Focus Areas, SDGs, and GNH Pillars APIs.

Errors: 401 unauthenticated; 403 missing permission or volunteer eligibility; 404 missing/unavailable event, certificate, or catalog record; 409 invalid lifecycle transition, duplicate feedback, or attendance state/time; 422 invalid UUID, QR payload, fields, dates or query filters. The server enforces permissions independently of the UI.

## Scope and data model

The event tables cover event details, daily sessions, required skills, SDG/GNH/Focus Area alignment, files, approval history, registrations and per-session attendance. QR images are generated by the management API and scanned through the authenticated volunteer endpoint. Daily credited hours come from each session's configured volunteer hours and attendance decision, not from scan duration. The attached ERD informed relationships; field validation and workflow are defined by the running catalog/file APIs and current application conventions.

## Coordinator service hours

In a published event's **Contributions** tab, an authorized event manager can designate the active coordinators who worked on the event by entering their VMIS account email. Designating someone leaves their account role and event registration intact. After the event ends, designated contributors can use **Volunteer Progress → Coordinator contributions** to describe their work and submit up to 20 non-overlapping time ranges, including preparation. An event owner with attendance-review permission or a platform event manager with that permission can verify, request changes, or reject another person's hours. Reviewers must provide feedback when requesting changes or rejecting. If the event owner is the contributor, a different platform event manager with review permission can review it.

| Method and path under `/api/v1` | Access and behavior |
| --- | --- |
| `GET /events/{event_id}/coordinator-contributions` | Event management scope and `events.update` or `hours.verify`. Lists contributors, submissions and decision history. |
| `POST /events/{event_id}/coordinator-contributions` | Event management scope and `events.update`. Assign an active coordinator by email. Repeating an assignment returns the existing contribution. |
| `GET /me/service-hours/contributions` | `hours.read`. Lists the caller's own designations, submissions and review feedback. |
| `PUT /me/service-hours/contributions/{event_id}` | `hours.read` and own designation. Submit or revise the specified version after the event ends. |
| `PATCH /events/{event_id}/coordinator-contributions/{user_id}` | Event management scope and `hours.verify`. Record a decision on another person's pending version. |

List endpoints accept `offset` and return up to 20 records with `has_next`. Stale writes return 409. Identical retries by the same actor return the current result while the contribution is still at the version produced by that write. History preserves the submitted ranges, description, reviewer, decision and feedback for every version.

**Service hours** includes verified volunteer participation, verified coordination and a combined total. Combined hours count the union of credited time ranges. Daily attendance uses session starts and credited session durations. Other attendance uses the scheduled event start for configured credit and check-in for elapsed-time credit, with the recorded start as a fallback. Legacy credits without an identifiable start retain their duration. Event certificates continue to use their existing attendance records. The recognition rule `VERIFIED_VOLUNTEER_HOURS` (labelled Verified Service Hours) measures the combined total, so volunteers and coordinators progress toward the same hour badges. Hour rules therefore apply to every recipient and are saved as `BOTH`. Awards are checked when attendance credit changes, when a reviewer verifies a coordinator contribution, and when the owner reads progress, which also picks up creator credit once the event ends and attendance requirements are met. Earned badges stay on the badge journey after their rule is deactivated, expires or is replaced.

## Development integration and integrity

The event updates are appended as revisions `20261102_0070` through `20261102_0082` after the profile/resource head `20261102_0069`. Their original branch revision IDs overlapped unrelated portfolio migrations; use the integrated chain on development. Existing application migrations are retained.

Revision `0082` normalizes private certificate image references into `event_certificate_template_assets`, enforces feedback-to-registration foreign keys and attendance time order, and adds indexes for event scope, referenced catalogs, certificate versions and pending attendance reviews. Redundant event-ID indexes covered by unique indexes are removed. The complete model registry is shared by the API and Alembic. Certificate version allocation and activation serialize through a PostgreSQL transaction advisory lock; file promotion and asset references commit together.

Certificate PDF rendering requires Playwright Chromium on the API host. Generated pages use validated inline assets and cannot make external requests. Report export uses the supplied Y-VIA Word template and returns DOCX only. See [deployment requirements](../../docs/DEPLOYMENT.md#event-document-exports).
