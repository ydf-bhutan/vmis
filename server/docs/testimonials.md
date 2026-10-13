# Testimonials

Testimonials are authenticated records submitted by Volunteers, Cluster Coordinators
and Dzongkhag Coordinators about their Y-VIA experiences and lessons learned.

## Data and status

`testimonials` stores the submitter from the bearer identity, title, optional related
activity, experience description, lessons learned, current status and moderation
metadata. New submissions are always `PENDING`.

`testimonial_status_events` retains status changes for review history. Supported
statuses are `PENDING`, `PUBLISHED`, `REJECTED` and `UNPUBLISHED`.

## Dashboard

Volunteers, Cluster Coordinators and Dzongkhag Coordinators can open **My
Testimonials** from the sidebar at `/dashboard/testimonials/mine`.
The page contains the submission form and their own submissions with status,
search, status filters, pagination and detail links. The participant detail view
does not show moderation actions. The existing Admin review page remains at
`/dashboard/testimonials`.

The sidebar requires `testimonials.read_own`, and submission additionally requires
`testimonials.create_own`. Migration `20261012_0029` grants these permissions to
the three participant roles. Sign in again after applying it to refresh access.

Browser verification uses `node scripts/verify-testimonials.cjs` from `client/`
against a running frontend. It uses isolated API fixtures, local Chrome and
Playwright from the ignored `server/tmp/testimonials-browser/node_modules/`
directory (or `PLAYWRIGHT_MODULE`). It verifies participant submissions, failure
recovery, filtering, details, mobile layout, permission denial and Admin actions;
it does not verify live database persistence. Screenshots are saved in the same
ignored test directory.

## API

Participant endpoints:

- `GET /api/v1/testimonials`
- `POST /api/v1/testimonials`
- `GET /api/v1/testimonials/{testimonial_id}`

Admin endpoints:

- `GET /api/v1/admin/testimonials`
- `GET /api/v1/admin/testimonials/{testimonial_id}`
- `POST /api/v1/admin/testimonials/{testimonial_id}/publish`
- `POST /api/v1/admin/testimonials/{testimonial_id}/reject`
- `POST /api/v1/admin/testimonials/{testimonial_id}/unpublish`

The submitter ID is never accepted from request bodies. Admin moderation requires
the matching `testimonials.*` permission seeded only to `ADMIN` by default.
