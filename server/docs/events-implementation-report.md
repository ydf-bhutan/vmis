# Events implementation report

## Delivered

- Added an Events domain with draft, schedule, audience, volunteer requirement, impact-alignment, file-association, and approval-history models.
- Added the event API, permission definitions, and migration `20261009_0024_events`.
- Added the five-step create/edit wizard and management table using the existing shadcn/ui controls and TanStack Query.
- Connected event type, skill, Focus Area, SDG, GNH Pillar, and private PDF upload APIs.
- Added management detail, approval/rejection, cancellation, archive, and draft-delete interfaces.
- Wired `/dashboard/events`, `/new`, `/{eventId}`, and `/{eventId}/edit` routes, navigation, and event permission labels.
- Added Bruno API docs and the API contract in `server/docs/events-api.md`.

## Verification

- Ruff passed for the event modules and related backend registration/configuration files.
- Importing `app.main` succeeded after registering ORM models before event eager-load options are constructed.
- No database migration was applied and no end-to-end API or browser workflow was run in this implementation session.

## Boundaries

`capacity` is an event field and does not represent actual registered volunteers. Verified service hours and public event discovery remain outside the current Events workflow.

## Follow-up: registration and attendance

Migration `20261012_0028_event_participation` adds persisted volunteer registrations and attendance timestamps/status. Volunteer opportunities are paginated and limited to published upcoming events matching the volunteer's active organization or profile/organization Dzongkhag, or events open to all volunteers. Registration reuses volunteer eligibility checks and locks the event row while checking capacity. The volunteer page supports registration and cancellation. Authorized event managers can view a paginated participant roster and record attendance; Manage Events and event detail responses show registered and participated counts. `FULL` is derived when an upcoming event reaches its capacity.

The existing generated check-in/check-out QR images remain identifiers only; scanning them does not authenticate a participant or record attendance. Attendance can currently be marked through the protected roster API/UI. No broad coordinator permission grants were added; event data remains subject to assigned permissions and the event visibility rules.

Static validation: Ruff passed for changed event backend files, and ESLint passed for changed client files. TypeScript checking is still blocked by a stale generated `.next/types/validator.ts` reference to the missing `client/app/dashboard/users/[userId]/edit/page.tsx`; no database migration or runtime workflow was executed.

## Follow-up: post-completion event reports

Migration `20261012_0029_event_reports` stores one editable report per event with an event summary, results/challenges, submission metadata, and private PNG/JPEG evidence attachments. The event owner or an active administrator can submit or update a report after the published event's end time; cancelled events are excluded. Event viewers can read the report and request authorized attachment download URLs. The event detail page exposes the shadcn report form after completion and uses the existing private-file upload flow.
