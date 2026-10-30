# API architecture and integration

Public account-registration requests create new accounts only and reject unknown
fields, including account-mode flags. Duplicate identifiers return 409; existing
users sign in through `/api/v1/auth/login`. After email verification and normal
login, the client opens the dashboard. Profile, affiliation and consent writes
use authenticated owner endpoints during dashboard participation setup.

## Authoritative definitions

[main.py](../server/app/main.py) mounts domain routers. With a configured running server, `/docs`, `/redoc` and `/openapi.json` expose generated contracts. [API collection guide](../server/vmis-api-docs/README.md) and focused module docs provide executable requests. Do not maintain a second exhaustive copied endpoint catalog here.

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
| Inbox/admin sends/audit                         | [notifications](../server/app/modules/notifications/routers), [onboarding audit](../server/app/modules/onboarding/routers/audit.py); notifications/audit UI |

Paths are principally under `/api/v1`. Owner, admin and coordinator variants have distinct contracts. Event management, registration, attendance and post-completion event-report endpoints are implemented; service-hour endpoints are not. There is no server Vimo endpoint.

## Client transport

Public Volunteer/applicant registration accepts an omitted username; the server
generates one. Own-profile `PATCH /api/v1/me/profile` accepts a validated, unique
`username` change. Normal login returns 403 with
`detail.code=EMAIL_VERIFICATION_REQUIRED` until email is verified and issues no
refresh cookie for that account. Clients can submit the same credentials to
`POST /api/v1/auth/email-verification/session` to obtain a 15-minute
`verification_token`. It is accepted only by email-verification request/confirm,
never by dashboard or other ordinary private APIs. Confirm accepts
`{verification_id, code}` with a six-character numeric string. Code responses
include expiry and resend availability, and never include the OTP. After
confirmation, ordinary login establishes the full session.

[http.ts](../client/lib/api/http.ts) is the JSON transport; [authenticated-request.ts](../client/lib/api/authenticated-request.ts) supplies memory bearer/refresh-once behaviour. `NEXT_PUBLIC_API_BASE_URL` is an origin, embedded at build, never a credential. Origin validation requires HTTPS outside permitted development localhost cases.

Most private requests send browser credentials for the refresh cookie and a bearer access token. Presigned storage PUT deliberately omits API credentials and uses signed headers. SSE deliberately uses a direct bearer streaming fetch with credentials omitted. Registration's owner-aware wrapper verifies the authenticated account when tokens change and reconciles uncertain submitted records.

## Responses, errors and lists

[Response models](../server/app/shared/responses.py) define success, optional message and data. Example structure:

```json
{ "success": true, "message": null, "data": {} }
```

Page lists have `data: []` and `meta` fields page/page_size/total_items/total_pages/has_next/has_previous. Page starts at 1; default 20 and maximum 100, while feature consumers may choose 10/20. Empty lists may have total_pages 0. Notifications use cursor metadata; small public catalogs can return arrays. Do not treat every list as the same contract.

Errors use `detail` strings or validation arrays, not a universal success=false envelope. Common meanings: 401 identity, 403 permission, 404 missing/isolated record, 409 duplicate/state/FK/storage conflict, 422 validation, 429 specific cooldown/lockout, 503 unavailable capability. User deletion intentionally returns 204 without JSON; other deletes may return `ApiResponse[None]`.

Validate search/filter/sort at the schema boundary, parameterize queries and preserve stable ordering. Do not silently map all domain methods to one CRUD convention: existing qualification/type/profile PATCH, named-catalog PUT/status and organization lifecycle actions differ.

Registration phone inputs on volunteer/basic-account registration, own-profile updates, guardian consent and organization proposals use [shared numbering-plan validation](../server/app/shared/phone.py). Valid international numbers normalize to E.164; Bhutan national numbers remain accepted for existing consumers and normalize with `+975`. Invalid digit patterns/lengths, unknown calling codes, extensions and alphabetic input return 422. Optional fields retain their existing omission/null rules. Client [registration controls](../client/features/registration/README.md) additionally match the exact selected phone country, including shared calling codes; that phone selection is independent of residence geography. Number validation does not establish ownership or reachability.

## Authorization and extension

Inject current user/WorkflowActor and enforce the required permission plus ownership/target scope/current state. Hiding a control is insufficient. Generated OpenAPI describes shape; it does not prove a production account has permissions or the applied schema is current.

For an endpoint change, inspect its consumer and tests, update schema/types together, preserve error/204/page behaviour, register the router if new, and update runnable request docs where materially needed. Trace transaction ownership and file/outbox side effects. [Business rules](BUSINESS_RULES.md), [security](SECURITY.md), [testing](TESTING.md).

Known differences such as account-keyed versus older unscoped query families and incomplete audit coverage are documented in [status](PROJECT_STATUS.md). Do not invent API fields to fill UI columns; existing views sometimes explicitly label missing values.

## Permission catalog and editor lookups

Permission responses include `module_name`, `risk` and `capabilities` alongside the existing atomic `code`, name and description. A capability contains `id`, `name`, `description`, `codes` and `risk`; selecting one explicitly selects its atomic codes. Role write payloads still use permission UUIDs. Disabled/retired codes cannot be newly assigned. Both creation and replacement of role grants require `permissions.update` in addition to the corresponding role write right.

`GET /api/v1/lookups/roles` requires `roles.assign` and returns an `ApiResponse` array of active `{id,name,is_active}` choices, restricted to assignable role types for live administrative-area coordinators. It exposes no role permission lists.

`GET /api/v1/events/options` accepts any event read/create/update right and returns `ApiResponse` data with `event_types`, `skills`, `focus_areas`, `sdgs`, `gnh_pillars`: arrays of active `{id,name}` choices. More than 1,000 entries in a family returns 409 rather than incomplete choices. This lookup grants no catalog administration access.

[Permission model, task descriptions and route coverage](PERMISSIONS.md).
