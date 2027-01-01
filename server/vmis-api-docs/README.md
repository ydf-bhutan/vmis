# VMIS API documentation for Bruno

## Announcements

The **Announcements** folder covers draft creation and editing, immediate/scheduled publication, rescheduling, cancellation, archiving, audience-filtered reads, and private attachment upload/download. See the [Announcement API contract](announcements/README.md). Run through migration `20261012_0027`, use an account with the relevant `announcements.*` permissions for management requests, and keep signed storage transfers free of VMIS bearer credentials.

## Resource Library

The **Resource Library** folder covers management and role-filtered listing, detail, Draft/Active creation, update, private attachment upload/download, archive, restore, and an unauthenticated rejection check. See the [Resource Library contract](../docs/resources.md). Apply migration `20261011_0025`; no permanent-delete request exists.

## Notifications and Celery

[Notifications API](notifications/README.md) contains own-inbox/read/dismiss/preferences/SSE and authorized admin sending for in-app only, email only or both, with separate email copy when needed. Existing **Emails** admin requests remain compatible. See [Celery/Redis setup and architecture](../docs/notifications.md) for managed API startup, standalone workers/Beat, templates, retention and migration prerequisites.

## Account settings

The **Account Settings** folder documents the authenticated own-account summary, personal/volunteer profile updates and private avatar upload/display/removal used by `/dashboard/settings`. The **auth / Change Password** request documents current-password verification, lockout, atomic audit and credential revocation used by the Security tab. **auth / Me** includes split/full names and nullable avatar_file_id for account navigation. See [Account settings API](account%20settings/README.md) for the endpoint map, permissions and avatar migration/deployment prerequisites.

Open this directory as a collection in Bruno. The collection uses native
OpenCollection YAML, matching the existing requests. Every request has Markdown documentation
in its **Docs** tab: purpose, permissions, prerequisites, all supported parameters,
JSON fields, examples, response shape and errors.

The existing `auth` and `users` folders are present. Older implementation notes
refer to Postman exports, but `server/postman/` is absent in this checkout;
the checked-in runnable collection is Bruno/OpenCollection YAML.

## GNH, SDG, and Focus Areas

The **GNH Pillars**, **SDGs**, and **Focus Areas** folders contain authenticated
catalog CRUD requests. Lists support search, active-state filtering, pagination,
and catalog ordering; these APIs do not expose internal codes or SDG goal numbers. See the [shared API contract](../docs/gnh-sdg-api.md)
for fields, permissions, payloads, lifecycle, errors and migration setup.
Each folder documents the Login/Me workflow and points to **auth** and **roles and permissions** for granting the required catalog permission codes. The `Focus
Areas` API backs the existing Focus Areas screen; the ERD does not define a
separate focus-area-type lookup.

## Events

The **Events** folder contains Bruno requests for creating a draft, listing and
retrieving events, submitting for approval, and reviewing a pending event. The
API also supports draft updates, cancellation, archive, and draft deletion. See
[Events API](events/README.md) and the complete contract in
[server/docs/events-api.md](../docs/events-api.md). Registration, attendance,
and volunteer-hour tracking are outside this management API.

## Files setup

The **Files** folder adds 47 documented requests for private single/multipart
uploads, direct binary transfers, verification, downloads, authorization failures,
abort, logical deletion and administrative purge. See the local
[Files API reference](files/README.md) for the endpoint catalog, permissions,
response contracts and request links. The Files folder Docs display that same guide;
see [storage.md](../docs/storage.md) for IAM, CORS and backend configuration.

1. Configure storage in the backend `.env`, migrate and run the RBAC seeder as
   described in storage.md. Use dedicated bucket-scoped credentials.
2. From `server/`, run `uv run python scripts/prepare_file_upload_samples.py`.
   This creates a valid 608-byte PDF, a 9 MiB PDF and 8 MiB/1 MiB part slices in
   gitignored `tmp/files-samples/`.
3. Open this collection and select **files local**. Set `admin_email` and the
   secret `admin_password`. The complete demonstration uses ADMIN for purge/health;
   ordinary seeded users can exercise their own-file operations.
4. Check binary file paths in the environment/Body tab. Defaults are relative to
   this collection directory; choose the generated absolute paths if your client
   resolves them differently. Match sample sizes and part size to the running server.
5. Run **01 Authentication and Health**, **02 Single Upload**, **03 Multipart Upload**
   and **04 Abort** in order. Single PUT sends every returned required header;
   multipart PUTs capture ETags. These transfers go directly to RustFS without VMIS
   bearer auth. Refresh the access token with the cookie-jar helper when necessary.
6. Run **05 Validation and Access** before cleanup if you want the failure examples.
   Its other-user cases require a valid secret `other_access_token` from a different
   account without `files.view_all`/`files.manage`. Skip those two when unavailable;
   a missing/expired token does not demonstrate ownership denial.
7. Run **06 Cleanup** after validation. If you skipped the whole Validation folder,
   also skip its pending-file delete/purge requests because `pending_file_id` was
   never created. Logical deletion retains bytes; purge needs `files.manage`, and
   staging cleanup waits for signatures to expire plus grace.

**99 Manual Expiration** is deliberately outside the normal run. Create a separate
single session, wait beyond its `session_expires_at`, set `expired_upload_session_id`
and send that request. It asserts an actual expiry message, not just a missing-object 409. Select the intended folders in the runner instead of running the whole collection.
Signed URLs, tokens and captured IDs remain runtime variables; do not export them.

The historical `../postman/VMIS_Files.postman_collection.json` export and environment
are not included in this checkout. Use the Bruno Files requests and select the
prepared binary files; multipart slices are not JSON/form uploads.

## Locations

The **Locations** folder covers the public hierarchy and map reads, the location
types, parent rules and locations that administrators manage, expected errors and
cleanup. Its Docs tab has the setup, run order and variables; see also
[the location documentation](../docs/locations.md).

## Onboarding requests

Select **onboarding local** and open **Onboarding** for the API reference and
scenarios Aâ€“G. Set account credentials locally; login requests capture separate
Volunteer, applicant, Admin and Cluster Coordinator bearer variables. Select
organization type/location UUIDs from public discovery and upload documents through
the existing Files requests with the required domain purpose. Details and policy
defaults are in [onboarding.md](../docs/onboarding.md).

## Email delivery

The **Emails** folder has Admin queue statistics, job inspection, failed-job retry
and queued-job cancellation. Use **onboarding local** and its Admin login. Configure
Google SMTP and choose API-managed or separate delivery using [email.md](../docs/email.md).

## Badge and Milestone Rules

[Badge Rules API](<badge rules/README.md>) documents recognition definitions/rules, measurement and recipient constraints, dates, status permissions, and private PNG/SVG artwork. The native Bruno folder contains eight management requests and two optional artwork-upload requests. Apply migration `20261008_0020` and install the updated server dependencies. This module configures rules; it does not issue awards or certificates automatically.

## Event Type, Skill, and Occupation Management

Authenticated catalog APIs are documented in [Event Types](<event types/README.md>) and [Skills](skills/README.md), with six runnable Bruno requests per catalog: list, create, get, update, status, and delete. Apply migration `20261008_0018` before using these endpoints. Each action has a separate permission; existing ADMIN roles receive the grants in the migration.

[Occupations](occupations/README.md) provides the same six operations with its own read/create/update/deactivate/delete permissions. Migration `20261008_0019` adds the occupation catalog and grants those permissions to the existing ADMIN role. The folder contains full contracts and runnable Bruno requests using the shared bearer token.
