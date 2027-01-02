# API architecture and integration

## Vimo assistant

Saved-turn requests can include `report_context` with a `dataset` (`activity`, `yvia`, `upshift` or `work_plan`), inclusive `date_from` and `date_to`, optional report filter IDs and event status, and an optional work-plan `year`. This sets defaults for the reporting tool. Reporting requires `reports.read` and a live reporting role. Lookups and saved replies are subject to current assignment scope and use the existing SSE and conversation history contracts.

`POST /api/v1/assistant/chat/stream` requires a current bearer token and at least one `assistant.*.use` permission (403 otherwise, before any usage is counted). It accepts a saved-turn request or a bounded list of user/assistant text messages. Saved-turn requests can include `page_path`, a dashboard path of at most 200 characters; the server uses only recognised pages and ignores others. Stateless message lists run without tools. The endpoint streams SSE events `start`, `progress`, `composing`, `delta`, `action`, `done` and sanitized `error`. A `progress` event carries a server-written `label` for the lookup in progress; `composing` means the requested lookups have finished. Model reasoning is never sent. An `action` event carries a pending change offer (`id`, `kind`, `title`, `summary`, `confirm_label`, `details`, `status`, `expires_at` and `result`); nothing has changed when it arrives. Saved turns from `GET /api/v1/assistant/conversations/{id}/turns` include their `actions` with the current status, including the derived `expired` and `interrupted` states. Each turn also has `context_change`: `compacting` while older turns are summarized in the background, `compacted`, `cleared`, or null. A background summary does not hold the chat, use a daily request or delay `done`.

`POST /api/v1/assistant/conversations/{id}/compact` takes a UUID `request_id`, summarizes older turns through the active provider and returns `{"compacted": true, "remaining": false}`. `compacted` is `false`, without using a daily request, when the chat is too short. `remaining` is `true` when only part of the older turns could be summarized; calling again continues from there. Closing the connection cancels the work and keeps finished batches. It can take up to 150 seconds. It needs an `assistant.*.use` permission, counts as one Vimo request and returns 503 with the context unchanged if nothing could be summarized. `POST /api/v1/assistant/conversations/{id}/clear-context` returns 204 and removes earlier turns from model context while keeping the transcript. Both are owner-only (404 otherwise) and return 409 while Vimo is responding.

`POST /api/v1/assistant/actions/{id}/confirm` and `/cancel` require authentication and act only on the caller's own offers; other offers return 404. Confirmation rechecks the change's permissions and `assistant.actions.use`, returns 403 if access changed, claims the offer under a row lock and calls the owning domain service. Repeated requests return the recorded outcome. Domain refusals are recorded on the offer as `failed` with a safe message. Offers expire after 15 minutes. Responses use `Cache-Control: no-store`. Requires migration `20261218_0171`.

`GET` and `PUT /api/v1/admin/assistant-settings` require `assistant.settings.read` and `assistant.settings.update`, respectively. The singleton uses optimistic versioning; updates accept `version`, `provider`, `model`, `enabled`, and an optional write-only `api_key` or `clear_api_key`. `edit_provider` and `edit_model` can save another provider's configuration; `activate` chooses whether to make it active. The response lists saved provider models and credential status, never secrets. Generic custom endpoints remain server environment configuration. See [Vimo setup](../client/features/assistant/README.md). Apply migrations through `20261104_0088`; configured provider availability must be verified separately.

Public account-registration requests create new accounts only and reject unknown
fields, including account-mode flags. Duplicate identifiers return 409; existing
users sign in through `/api/v1/auth/login`. Email confirmation establishes a
verified session and the client opens the combined private profile flow. Account APIs return identity and security fields; programme details use `/api/v1/me/portfolio` and its `/personal` and `/participation` PATCH endpoints. The personal profile includes an optional 2,000-character `bio`, editable by the owner and visible to authorized volunteer/coordinator portfolio readers. Affiliation and consent retain their existing owner endpoints. Staff portfolio reads use the volunteer/coordinator directories and their current authorization. See [the portfolio contracts](PORTFOLIOS.md).

Overall product feedback is separate from event feedback. Authenticated users
read the current dynamic form, submit version-bound answers and retrieve their
own submissions. Deleting an owned submission additionally requires the
independently configurable `feedback.delete_own` permission. Administrators
have permission-controlled
analytics, submission review/deletion, view-specific export and versioned
settings endpoints. See [overall feedback](FEEDBACK.md) for the complete route,
validation and consistency contract.

Profile completion uses freely selectable Personal details → Organization → Review tabs. `GET /api/v1/me/portfolio/draft` returns an owned draft or null. `PUT` saves bounded partial `data.personal`/`data.organization`, `step`, the current `version` (0 for a new draft), and optional owned organization-request/file references. It returns the next version. `DELETE` accepts `{version}` and returns 204. `POST /api/v1/me/portfolio/draft/finish` accepts `{version}`, validates core personal and organization fields, and atomically applies the submitted details and deletes the draft. Reads require `profile.read`; mutations additionally require `profile.update`. Stale versions return 409. Drafts reject extra fields, credentials and privilege inputs; new registration certificates must be READY, owned and of purpose ORGANIZATION_REGISTRATION_CERTIFICATE; legacy supporting documents remain retained. A draft save sends no organization proposal, membership or reviewer notification.

Finish reuses the existing affiliation/proposal policy without assigning roles or appointments. Required core fields are first name, past date of birth, gender and a valid phone number. An active/pending primary affiliation or owned pending organization proposal satisfies organization information; omission follows the independent-volunteer policy. `GET /api/v1/me/portfolio` returns server-derived `organization_setup` flags. Skills and programme-record existence do not determine completion. Existing `PUT /api/v1/me/portfolio` (required personal, optional participation), `PUT /api/v1/me/portfolio/organization` (`{organization_id, application_message_html?}`) and per-section PATCH contracts remain available. The optional rich-text message is sanitized and capped at 2,000 visible characters; it is shown to the reviewer and on the owner's membership detail. Omitted participation leaves programme data untouched. Repeated affiliation writes reuse current records, including active secondary affiliations.

## Knowledge Base

Routes under `/api/v1/knowledge` need `knowledge.read`; every change needs `knowledge.manage`. Creating a document or adding a version returns at once and a background job reads it, so clients read the document again until its status is no longer `PROCESSING`. A version must be published before Vimo uses it, and the published one stays in use until a newer one is published. Failures and warnings are returned as codes, which the client explains. `POST /knowledge/search` returns what Vimo would find for a question, without calling the AI model. [How it works](KNOWLEDGE_BASE.md)

`GET /knowledge/documents/{document_id}/versions/{version_id}/text` returns the text of an article or a file as Markdown, for editing. `POST` on the same path corrects the text of a file: send `content` and `expected_version_id`, the newest version the client knows. It creates a version with `corrected: true` and answers `409` when a newer one exists. Articles are changed through the document itself. Downloading a corrected version returns the original file.

## Authoritative definitions

`GET /api/v1/organizations` returns active organizations with active types and the shared pagination envelope. `page` starts at 1; `page_size` is 1–100 (default 20). Metadata includes the filtered `total_items`, `total_pages`, `has_next` and `has_previous`. Search trims surrounding spaces, matches case-insensitively and treats SQL wildcard characters literally. Exact-name matches precede prefix matches, then other substring matches; normalized name and UUID provide deterministic tie-breaking. Counting and page retrieval use the same filters. Profile selectors request 20 items per page rather than downloading the directory.

Profile organization selection uses the paginated approved directory without location filters. Top-level `country`, `countryCode`, `dzongkhag`, `gewog` and `chiwog` remain rejected in `data.organization`. When `mode` is `request`, optional `requestLocation` stores partial values for those fields. Other modes reject a non-null request location, and the database permits the persisted key only in request mode. Finish requires a Dzongkhag, validates the chosen location and submits the request geography independently of `data.personal`. Migration `0058` adds this request-only constraint. Organization administration and coordinator application contracts retain geography.

[main.py](../server/app/main.py) mounts domain routers. With a configured running server, `/docs`, `/redoc` and `/openapi.json` expose generated contracts, except when `APP_ENV=production`, where all three return 404. [API collection guide](../server/vmis-api-docs/README.md) and focused module docs provide executable requests. Do not maintain a second exhaustive copied endpoint catalog here.

## Organization / Institution profile fields

Organization create/request/update APIs support optional year of establishment,
acronym, HTTP(S) website, vision and mission. New creates require an explicit
`registration_status`: `REGISTERED` requires a private
`registration_certificate_file_id`; `EXEMPT` requires an explanation and no
certificate; `NOT_REGISTERED` accepts neither. The declaration remains subject to
review. Historical unknown statuses and supporting documents are retained.
Public responses exclude certificate IDs and exemption explanations. See the
[profile and evidence contract](../server/docs/organization-profiles.md) for limits,
PATCH consistency, draft recovery and protected download routes.

## Managed Resource Library

Managed resources accept PDF, DOCX, XLSX and PPTX documents through the private Files service, or an HTTPS YouTube link in `youtube_url`. The server validates supported YouTube URL forms and stores/returns only `youtube_video_id`. Lists support document counts, thumbnails, bounded pagination, escaped search, category/material filters and allowlisted sorting. The authenticated `/api/v1/resources/categories` endpoint returns paginated categories represented in resources visible to the caller. Material filters support `DOCUMENTS`, `VIDEOS`, and `ANY` (either type).

The website uses the anonymous `/api/v1/public/resources` list, `/categories`, `/{id}` detail and `/{id}/attachments/{attachment_id}` download routes. Only Active resources explicitly marked `is_public: true` are public. Everyone in VMIS (`access_all`) alone still requires sign-in; public resources require `access_all: true`. Existing records remain private after revision `20261102_0083`. Public responses exclude management/role data and file IDs. All resource responses are no-store, and every document URL is issued only after current visibility and exact attachment checks. Public and dashboard detail pages use YouTube's privacy-enhanced host. See the [Resource Library contract](../server/docs/resources.md).

## Endpoint families and consumers

| Family                                          | Implementation / frontend consumer                                                                                                                          |
| ----------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Auth/accounts/profiles                          | [auth routers](../server/app/modules/auth/routers), [user routers](../server/app/modules/users/routers); client auth/users/account/registration             |
| Roles/permissions                               | [roles](../server/app/modules/roles/routers), [permissions](../server/app/modules/permissions/routers); permissions UI                                      |
| Public/onboarding policy and verification       | [onboarding routes](../server/app/modules/onboarding/routers); owner-aware registration                                                                     |
| Organizations/proposals/memberships             | [organization routes](../server/app/modules/organizations/routers); organizations/types/requests/membership features                                        |
| Coordinator applications/assignments            | [coordinator routes](../server/app/modules/coordinators/routers); application/assignment review                                                             |
| Volunteer directory/profile/consent/eligibility | [volunteer routes](../server/app/modules/volunteers/routers); volunteers/consent/account/registration                                                       |
| Geography                                       | [location routes](../server/app/modules/locations/routers); admin tree and public selectors                                                                 |
| Event management                                | [Events API](../server/app/modules/events/routers); create/edit drafts, submission/review, list/detail and lifecycle actions                                |
| Catalogs / recognition rules                    | Split domain routers and [catalog public reads](../server/app/modules/catalogs/routers); named/opportunity/qualification/badge features                     |
| Files                                           | [file routes](../server/app/modules/files/routers); registration/avatar/artwork and domain document controls                                                |
| Inbox/admin sends/audit                         | [notifications](../server/app/modules/notifications/routers), [audit](../server/app/modules/audit/routers/audit_logs.py); notifications/audit UI |

Shortlist candidate queries accept `location_id` for current addresses;
location matches include descendants. Volunteer shortlists also accept
`organization_id`, matching active memberships. Scoped volunteer readers may
filter only Organizations / Institutions in their managed scope. These filters
are applied before pagination and do not expand the caller's candidate scope.
`qualification_id` matches the highest qualification recorded in the profile;
`min_age` and `max_age` are inclusive ages on the current Bhutan business date.
Profiles without a date of birth or qualification do not match those filters.
The admin and coordinator volunteer directories accept the same qualification,
age, approved-skill and verified-participation-hours filters. The directory
permission is enough for every filter, and directory scope is applied before
pagination. They also accept `missing=ADDRESS` or `missing=ORGANIZATION`, and
`account_status=INACTIVE` for every account that is not active.
Automatic selection is available for an empty, active volunteer shortlist.
`POST /{id}/selection/preview` accepts the shortlist `version`, structured
`criteria`, `method` (`all` or `draw`), and `capacity` for a draw. Include a
`rationale` for age or geography criteria. The preview returns counts, criteria
labels and a digest binding the criteria to the eligible pool. If an hours
criterion applies, volunteers without verified hours records are excluded.
The preview counts volunteers in scope who lack evidence for at least one
applicable criterion separately.
`POST /{id}/selection/apply` also takes the digest as `preview_digest` and a
client-generated UUID `run_id`. Retry with the same body after a transport
failure. If the policy or pool changed, preview again. The server saves the
selection atomically and locks manual membership changes after the first run.
To revise a saved selection, preview and confirm with the current shortlist
version and `previous_run_id` set to its latest run. Confirmation replaces the
current membership while preserving previous runs and their waitlist order.
Each run supports up to 5,000
eligible people. Waitlist order is recorded for review and does not advance
automatically.

`GET /{id}/selection/report` downloads a private PDF with the run ID, criteria,
counts, roster and waitlist order, and UTC selection and report generation
timestamps. It rechecks current owner access, criterion permissions and live
volunteer scope. Candidate names reflect the records visible at export time.
Pass `run_id` to reports and results to read a specific saved run.
`GET /{id}/selection/results?group=selected` and `group=waitlist` return
paginated rosters. The rosters use the same access checks as the PDF and
preserve the saved draw positions.
Shortlist deletion also removes its stored selection snapshot.

Owners with shortlist access can permanently delete an active or archived
shortlist using `DELETE /api/v1/volunteer-shortlists/{id}` with its current
`version` and optional `kind`. Deletion removes its saved memberships in the
same transaction, records an audit event, and leaves volunteer accounts intact.

Paths are principally under `/api/v1`. Owner, admin and coordinator variants have distinct contracts. Event management, registration, attendance and post-completion event-report endpoints are implemented; service-hour endpoints are not. Vimo's chat capabilities are described above.

## Client transport

Coordinator signup shares the minimal account/OTP flow with volunteer signup.
The verification-session request accepts only `volunteer`, `cluster` or
`dzongkhag` as `registration_intent`; resume returns the signed intent. Clients
map these to fixed local destinations, never arbitrary redirects. Coordinator
application editing continues inside the dashboard after verification.

Authenticated owner draft endpoints use `/api/v1/me/coordinator-application-drafts`:

- `GET` lists the owner's at most two private drafts.
- `POST /{kind}` starts or resumes one `cluster`/`dzongkhag` draft.
- `PUT /{draft_id}` saves `version`, `step`, bounded `data` form values,
  `request_organization`, optional owned `organization_request_id` and owned
  READY document references. `data` uses the registration form's camelCase field
  names and forbids credential/account/workflow fields; these are incomplete
  draft values, validated authoritatively again on final submission.
- `DELETE /{draft_id}?version=N` discards only that owner's current draft.

Stale versions return 409. Draft saves record metadata-only audit events without
reviewer notifications or roles. The normal application submission accepts an
optional paired `draft_id`/`draft_version`, verifies owner/type/version and
consumes that draft atomically with the submitted application and review outbox.
Existing clients can still submit complete applications without draft fields.

Public Volunteer/applicant registration accepts an omitted username; the server
generates one. Own-profile `PATCH /api/v1/me/profile` accepts a validated, unique
`username` change. Normal login returns 403 with
`detail.code=EMAIL_VERIFICATION_REQUIRED` until email is verified and issues no
refresh cookie for that account. Clients can submit the same credentials to
`POST /api/v1/auth/email-verification/session` to obtain a 15-minute
`verification_token` and an HttpOnly, auth-verification-path-scoped resume cookie.
`POST /api/v1/auth/email-verification/resume` returns the pending identity and
latest challenge's expiry/cooldown without sending another code or extending
the credential's lifetime; no pending cookie returns `data: null`. Invalid or
expired proof returns 401 and clears the cookie. `DELETE` on the session URL
clears pending verification for login recovery. Cookie endpoints validate Origin
and return `Cache-Control: no-store`.
The credential is accepted only by email-verification request/confirm,
never by dashboard or other ordinary private APIs. Confirm accepts
`{verification_id, code}` with a six-character numeric string. Code responses
include expiry and resend availability, and never include the OTP. Confirmation
atomically consumes the code, rotates credential versions, revokes older sessions
and creates a new verified session. It sets the normal refresh cookie and clears
the pending cookie; `/auth/refresh` obtains the memory-only access token. Password
login remains available. No schema migration is needed for resume cookies.

[http.ts](../client/lib/api/http.ts) is the JSON transport; [authenticated-request.ts](../client/lib/api/authenticated-request.ts) supplies memory bearer/refresh-once behaviour. `NEXT_PUBLIC_API_BASE_URL` is an origin, embedded at build, never a credential. Origin validation requires HTTPS outside permitted development localhost cases.

Most private requests send browser credentials for the refresh cookie and a bearer access token. Presigned storage PUT deliberately omits API credentials and uses signed headers. SSE deliberately uses a direct bearer streaming fetch with credentials omitted. Registration's owner-aware wrapper verifies the authenticated account when tokens change and reconciles uncertain submitted records.

## Responses, errors and lists

[Response models](../server/app/shared/responses.py) define success, optional message and data. Example structure:

```json
{ "success": true, "message": null, "data": {} }
```

Page lists have `data: []` and `meta` fields page/page_size/total_items/total_pages/has_next/has_previous. Page starts at 1; default 20 and maximum 100, while feature consumers may choose 10/20. Empty lists may have total_pages 0. Notifications use cursor metadata; small public catalogs can return arrays. Do not treat every list as the same contract.

Most lists with number cards have a `GET …/summary` beside them; User Accounts counts the accounts it already loaded. It needs the same permission, covers the same records and ignores search and other filters. Its `data` maps a name to a number:

| List | Names |
| --- | --- |
| `/coordinator/organization-memberships` (optional `organization_id`) | `PENDING`, `REVISION_REQUIRED`, `ACTIVE`, `REJECTED` |
| `/admin/organization-registration-requests`, `/admin/coordinator-applications`, `/portfolio-records` (with `kind`) | `PENDING`, `REVISION_REQUIRED`, `APPROVED`, `REJECTED` |
| `/admin/volunteer-applications` | `PENDING`, `APPROVED`, `REJECTED` |
| `/admin/volunteer-consents`, `/coordinator/volunteer-consents` | `PENDING`, `REVISION_REQUIRED`, `VERIFIED`, `REJECTED` |
| `/events/certificate-requests` | `PENDING`, `FAILED`, `ISSUED`, `REJECTED` |
| `/admin/testimonials` | `PENDING`, `PUBLISHED`, `UNPUBLISHED`, `REJECTED` |
| `/admin/organizations` | `ACTIVE`, `SUSPENDED`, `ARCHIVED` |
| `/admin/coordinators` (optional `active`) | `INACTIVE` accounts, `ORGANIZATION` and `ADMINISTRATIVE_AREA` assignments; one person can count twice |
| `/admin/volunteers`, `/coordinator/volunteers` | `NO_ADDRESS`, `NO_ORGANIZATION`, `INACTIVE`, `ACTIVE`; one person can count more than once |
| `/knowledge/documents` | `NEEDS_ATTENTION`, `READY_TO_REVIEW`, `REVIEW_DUE`, `PUBLISHED`; one document can count twice |

Each name is also a value of a filter on that list. A new summary must start from the same conditions as its list, and a test must compare the two; see `test_review_counts.py`.

Errors use `detail` strings or validation arrays, not a universal success=false envelope. Common meanings: 401 identity, 403 permission, 404 missing/isolated record, 409 duplicate/state/FK/storage conflict, 422 validation, 429 specific cooldown/lockout, 503 unavailable capability. User deletion intentionally returns 204 without JSON; other deletes may return `ApiResponse[None]`.

Validate search/filter/sort at the schema boundary, parameterize queries and preserve stable ordering. Do not silently map all domain methods to one CRUD convention: existing qualification/type/profile PATCH, named-catalog PUT/status and organization lifecycle actions differ.

Registration phone inputs on volunteer/basic-account registration, own-profile updates, guardian consent and organization proposals use [shared numbering-plan validation](../server/app/shared/phone.py). Valid international numbers normalize to E.164; Bhutan national numbers remain accepted for existing consumers and normalize with `+975`. Invalid digit patterns/lengths, unknown calling codes, extensions and alphabetic input return 422. Optional fields retain their existing omission/null rules. Client [registration controls](../client/features/registration/README.md) additionally match the exact selected phone country, including shared calling codes; that phone selection is independent of residence geography. Number validation does not establish ownership or reachability.

## Authorization and extension

Owner organization management uses the existing membership and organization-request APIs. `GET /api/v1/me/organization-memberships` accepts optional `current=true|false`, a membership `status`, organization name/acronym `search`, and bounded `page`/`page_size`; filters are applied before pagination and the query remains scoped to the authenticated owner. It returns organization names plus nullable `reviewed_at`/`review_comment`. Omitting `current` retains the all-owned-records contract. Reads require `profile.read`; owner leave/make-primary actions additionally require `profile.update`. Pending withdrawal uses the leave endpoint and retains a LEFT record; the UI identifies it as withdrawn when it has no join time. Reviews persist feedback in the same transaction as the status/audit update (migration `20261031_0060`). Existing `PUT /me/portfolio/organization` handles owner joins without granting roles. `POST /me/organization-memberships` also accepts optional sanitized `application_message_html`. Both detailed owner and reviewer responses expose the message; paginated lists omit it. Request detail, PATCH, resubmit and cancel remain owner-isolated; request approval lists the organization and does not silently join the applicant.

Inject current user/WorkflowActor and enforce the required permission plus ownership/target scope/current state. Hiding a control is insufficient. Generated OpenAPI describes shape; it does not prove a production account has permissions or the applied schema is current.

Owner organization-request lists and detail require `profile.read`; submission, correction, resubmission and cancellation also require `profile.update`, with ownership and allowed states rechecked in the service transaction. The paginated owner request list accepts optional `search` (organization / institution name or acronym, up to 255 characters) and `status` (`PENDING`, `APPROVED`, `REJECTED`, `REVISION_REQUIRED` or `CANCELLED`) filters. Results remain restricted to the authenticated applicant and sort newest first.

For an endpoint change, inspect its consumer and tests, update schema/types together, preserve error/204/page behaviour, register the router if new, and update runnable request docs where materially needed. Trace transaction ownership and file/outbox side effects. [Business rules](BUSINESS_RULES.md), [security](SECURITY.md), [testing](TESTING.md).

Known differences such as account-keyed versus older unscoped query families and incomplete audit coverage are documented in [status](PROJECT_STATUS.md). Do not invent API fields to fill UI columns; existing views sometimes explicitly label missing values.

## Permission catalog and editor lookups

Permission responses include `module_name`, `risk`, `sort_order` (display order) and `capabilities` alongside the existing atomic `code`, name and description. A capability contains `id`, `name`, `description`, `codes` and `risk`; selecting one explicitly selects its atomic codes. Role write payloads still use permission UUIDs. Disabled/retired codes cannot be newly assigned. Both creation and replacement of role grants require `permissions.update` in addition to the corresponding role write right.

`GET /api/v1/lookups/roles` requires `roles.assign` and returns an `ApiResponse` array of active `{id,name,is_active}` choices, limited to roles the person may assign. It exposes no role permission lists.

`GET /api/v1/lookups/users?for=<purpose>` returns a page of `{id,name,avatar_file_id}`. Purposes are `audit-logs`, `coordinator-applications`, `appoint-coordinator` and `event-coordinators` (which also needs `event_id`); each requires its own page's permission. `GET /api/v1/lookups/skills` returns active `{id,name}` skills to any signed-in person.

`POST /api/v1/events/{event_id}/coordinator-contributions` takes `{user_id,manages_event}`.

`GET /api/v1/events/options` accepts any event read/create/update right and returns `ApiResponse` data with `event_types`, `skills`, `focus_areas`, `sdgs`, `gnh_pillars`: arrays of active `{id,name}` choices. More than 1,000 entries in a family returns 409 rather than incomplete choices. This lookup grants no catalog administration access.

[Permission model, task descriptions and route coverage](PERMISSIONS.md).


Organization create/update and proposal contracts accept optional `logo_file_id` and a location address reference; `address_text` is rejected. Responses return the logo ID and the location reference, not a second address string. `GET /organizations/{id}/logo-url` requires authenticated profile or organization read access to an active listed organization; organization administrators can read other statuses. `GET /organization-registration-requests/{id}/logo-url` requires ownership or the existing reviewer scope. Private presigned URLs remain short-lived and are absent from list responses.

Logos upload through `/files/uploads` with purpose `ORGANIZATION_LOGO`, JPEG/PNG extension and MIME, at most 2 MiB; multipart is disabled. Completion fully decodes a static image with dimensions no greater than 2048 × 2048. Existing object identity, size, MIME, integrity and configured scanning checks still apply. Unsupported type/dimensions/content return 422, oversize returns 413. Domain attachment requires an owned READY validated logo; a file ID alone grants no access. Profile/coordinator draft saves carry `organization_logo_file_id` matching `organizationLogoFileId` in allowlisted draft data. New organization request approval retains the proposal's logo reference.

Membership review now uses explicit REJECTED/REVISION_REQUIRED states, mandatory decision/resubmit versions, request-scoped applicant details and bounded sanitized rich reasons. Owner `current=true` includes pending/revision/rejected/active records; past contains left/removed affiliations. Runtime admin settings use `GET|PUT /api/v1/admin/onboarding-settings` with optimistic versions. Consent decisions accept optional `expected_updated_at`, supplied by the new UI. See [membership and consent contracts](MEMBERSHIP_REVIEW.md).


Reviewer membership/consent summaries and applicant projections include nullable `avatar_file_id`. The matching `GET /coordinator/organization-memberships/{membership_id}/avatar-url` and `GET /coordinator/volunteer-consents/{consent_id}/avatar-url` (also `/admin/volunteer-consents/{consent_id}/avatar-url`) return an authorized current avatar download or null. Existing record permissions/scope are rechecked before the user/avatar/file lookup; these routes do not grant general user read access. See [reviewer avatar access](MEMBERSHIP_REVIEW.md).


Skills and achievements owner/staff routes and category administration are described in [the verified records guide](SKILLS_AND_ACHIEVEMENTS.md). These authenticated endpoints require migration `20261102_0064`; `/openapi.json` exposes their schemas.


Administrator verification policies use `GET/PUT /api/v1/admin/portfolio-review-settings`; owner forms read effective rules from `GET /api/v1/me/portfolio-records/policy`. Migration `20261102_0065` adds saved policy snapshots and explicit publication without verification. See [policy contracts and behavior](SKILLS_AND_ACHIEVEMENTS.md#administrator-verification-settings).

## Username availability and allocation

`POST /api/v1/me/account/username-availability` requires an active authenticated account and `profile.update`. Body: `{ "username": "pema.dorji" }`; response data: `{ "username": "pema.dorji", "available": true }`. The bounded, normalized input uses the same format as account editing. The server excludes the current account and retained deleted accounts, returns no identity information, and sends `Cache-Control: no-store`. The lookup uses `SELECT EXISTS` against the existing partial unique `lower(username)` index, with no table-wide counts or name-prefix scans. Availability is advisory; saving still claims the name under the unique index and returns 409 with `detail.code = USERNAME_TAKEN` on a conflict, including concurrent saves. Usernames are sent in the request body rather than query URLs.

Public volunteer/applicant registration without an explicit username creates a normalized name prefix plus a random 12-character hexadecimal suffix, for example `pema.dorji.a4b519f62c30`. Names without ASCII letters/numbers use `volunteer` as the prefix. Generation performs no prefix search or population count, and length remains within the 100-character contract. A database username collision rolls back and retries with a new suffix, up to five attempts; the password hash is computed once. Duplicate email or explicitly chosen username conflicts remain 409. Existing usernames are retained. No schema migration is required.

### Authenticator apps

When an account has an enrolled authenticator, `POST /api/v1/auth/login`
returns `data.challenge_token` after password verification. Submit that token
and a TOTP or recovery code to `POST /api/v1/auth/mfa/login` to obtain the
usual access token and refresh cookie. The challenge expires after five minutes
and can be completed once.

Authenticated users manage their own factor through `GET /api/v1/auth/mfa`
and `POST /api/v1/auth/mfa/{setup,confirm,disable}`. Setup requires the
current password and returns the private QR and manual setup key. Confirmation
requires an authenticator code and returns one-time recovery codes plus a
replacement session. Disabling requires the current password and an
authenticator or recovery code and signs the user out.
