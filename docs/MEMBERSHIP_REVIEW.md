# Membership and guardian-consent review

Implemented in source on 1 November 2026. Deployment requires migration `20261101_0061`; this guide does not establish an application's applied revision or live delivery/storage availability.

## Applicant experience

My organizations retains pending requests, requests needing changes, rejections and active affiliations under **Memberships & requests**. View details shows the latest formatted reason and the retained action history. Rejections are not hidden in past affiliations. Past affiliations contains left/removed records.

Joining an active organization creates PENDING, or ACTIVE when the membership-verification requirement is disabled. Review never grants a role or coordinator appointment. An authorized reviewer can approve, reject with a reason, or request changes with a reason. Revision is appropriate for incomplete personal/programme details or consent evidence: the owner follows links to those editors, then explicitly resubmits the same membership. Changing the requested organization instead requires withdrawing the request and joining the correct organization. Rejected requests remain visible; a subsequent join creates a new record and preserves the rejection history.

PENDING and REVISION_REQUIRED may be withdrawn; ACTIVE may be left or made primary. Existing current-pair and primary uniqueness constraints include revision requests. A revision or rejection is never an active affiliation or participation eligibility grant.

## Reviewer experience and scope

The membership queue supports applicant search, status/organization filters and server pagination. Its detail page shows the applicant's account identity, personal details, programme portfolio, address and eligibility information, plus the relevant guardian consent and action history. This projection excludes credentials, tokens, roles and internal account controls. Access is authorized through the exact membership before loading this profile; it does not broaden the general volunteer directory.

The coordinator route uses an active CLUSTER_COORDINATOR role, a current assignment to the request's active organization, and membership read/review permissions. Coordinators cannot review themselves. Admin membership-management permission provides explicit global oversight. Scope and policy are checked again for every decision, private document URL and notification recipient. A missing eligible organization coordinator sends review notifications to administrators; it does not grant an unrelated coordinator access.

Consent remains a separate decision: membership approval does not verify a guardian document. Membership review includes only a scoped, read-only consent summary: ID, status, guardian name, relationship, submission date and review date. The membership API does not load or return consent action history, review comments, document IDs or consent decision controls. Full evidence and consent history remain on the dedicated consent page. **View consent** opens the dedicated consent page, where Verify / Request changes / Reject controls are available according to permission and current state. Consent may be reviewed while the primary membership is PENDING or REVISION_REQUIRED. Existing owner/private-storage checks still require an owned READY file of purpose GUARDIAN_CONSENT. Current consent status and policy feed eligibility immediately.

Membership review uses the centered 900px catalog layout, with the applicant avatar, name and email in the summary. The full profile is available through a collapsed **View full applicant profile** accordion; the standalone Applicant details heading is omitted. Membership history uses a collapsed accordion on membership review; consent history appears only on consent review. Profile fields and consent summaries use a single section surface, without nested bordered cards. Consent retains its wider document-review workspace. On desktop, the consent form appears on the left in a responsive paper-proportioned viewer. The details on the right grow with their content and use normal page scrolling. One section groups the applicant identity, organization, submission date, status, review controls and guardian information, with separators rather than nested cards. A single profile accordion adds personal/programme details without repeating the name or email from the summary; consent history has its own accordion. Status, organization and submission date each appear once. Smaller screens stack the form and details. UI labels use familiar task-focused wording such as **Consent form** and **Open in new tab**. Membership review contains only membership decisions and a **View consent** link; consent review contains only consent decisions and an authorized **View membership** link. Direct links and refresh remain supported. Back returns to each page's own queue. Consent-only and independent records remain reviewable without fetching membership details. Consent links retain the requested consent record rather than substituting a newer document.

Both reviewer queues use newest-first server pagination: membership creation time and consent submission time. The row's ellipsis control opens the review detail directly rather than showing a single-item menu.

Account deletion removes the applicant's membership and consent submissions from reviewer queues and counts. Their submissions and action history remain in the database for audit purposes. Stale review links, documents and decisions are unavailable through the review API.

Reviewer `document-url?preview=true` requests retain the exact-consent scope check, file READY/expiry/integrity checks, version identity and short presigned lifetime. Only GUARDIAN_CONSENT PDFs, JPEGs and PNGs may receive inline disposition and their verified MIME type; HTML, SVG and other file purposes are refused. Ordinary document URLs remain attachment downloads. The preview uses an account-scoped, memory-only query, validates the signed URL, sends no API bearer to storage and suppresses the referrer. It includes refresh, error/retry and open-document fallbacks. Native browser PDF support and storage reachability are still required.

Both reviewer tables include nullable `avatar_file_id` metadata in their existing bounded queries. Photos load through `GET /api/v1/coordinator/organization-memberships/{membership_id}/avatar-url` and `GET /api/v1/coordinator/volunteer-consents/{consent_id}/avatar-url` (also available under `/admin`). These routes recheck the exact record's read permission and current assignment/policy scope, then use the existing avatar/file service for the current owner's verified, permanent USER_AVATAR. Missing or deleted owners return null; foreign files are refused. The UI scopes avatar queries to the reviewing account, validates signed URLs and uses initials if a photo is missing, invalid or inaccessible. This does not grant general user-directory or file access, and needs no database migration.

The reviewer consent detail includes nullable `related_membership_id`. This is populated only with membership-read permission and the existing membership scope for the exact consent owner and organization. It prefers a current affiliation, then the latest retained historical affiliation; it never selects another user or organization. Null also covers independent consent and unavailable membership access. Loading the linked membership rechecks its own authorization. Review writes keep their separate permissions, version/timestamp checks, histories and transactions; both query families refresh after either decision. No database migration is required for these linked review pages.

## Scoped coordinator management

Cluster coordinators can edit their assigned active Organization / Institution; Dzongkhag coordinators can edit active Organizations / Institutions located within their assigned area. Coordinators can open **Manage members** from the Organization / Institution page, inspect active memberships and remove another member with a reason. Removal is version-checked and retains history; self-removal through this control is forbidden. Pending requests remain subject to the review routing policy. Access is rechecked against the live assignment on the server.

## Administration settings

**Administration → Onboarding Settings** (`/dashboard/onboarding-settings`) controls:

- Review destination: organization coordinator, with admin fallback, or admin only. Admin oversight remains available in either mode.
- Whether new affiliations require approval or activate immediately.
- Independent volunteering, email verification for coordinator applications, and manual coordinator assignments.
- Dzongkhag coordinator access to Organization / Institution requests and guardian consent fallback when no eligible cluster coordinator is available.
- Guardian-consent requirement: everyone, below an age threshold, or nobody; the threshold is bounded to 1–100 years.

Read/update require `onboarding.settings.read` / `onboarding.settings.update`; the migration grants these to ADMIN. Settings are server-authoritative and versioned. Environment defaults apply until the corresponding policy is saved. Existing saved policies retain administrator-only consent fallback until an administrator chooses another option. Existing requests are routed according to current policy; changing the approval requirement does not bulk-approve pending requests. Consent/eligibility requirements change on the next read or authoritative eligibility calculation, including event registration checks. Settings edits are audited without logging private applicant or guardian information.

## API and validation contracts

Mounted routes and generated OpenAPI remain authoritative. Key additions:

- `GET /api/v1/coordinator/organization-memberships/{id}`: scoped applicant, consent and membership history.
- `GET /api/v1/me/organization-memberships/{id}`: owner feedback/history.
- `POST /api/v1/coordinator/organization-memberships/{id}/approve|reject|request-revision`: required membership `version`; rejection/revision additionally require `comment`.
- `POST /api/v1/me/organization-memberships/{id}/resubmit`: required `version`, REVISION_REQUIRED only.
- `GET|PUT /api/v1/admin/onboarding-settings`: PUT requires the read `version` (0 before first save).

Membership and settings writes lock authoritative rows and reject stale versions with 409. Consent review accepts an optional timezone-aware `expected_updated_at`; the new UI captures it when opening the decision dialog, so changing/replacing evidence invalidates an older decision. Legacy callers may omit it. All review dialogs preserve the reason on a failed write.

Membership and consent reasons use the existing rich-text editor and server HTML sanitizer. Rejection and revision require meaningful nonblank text; approval notes are optional. Limits are 2,000 normalized text code points, 12,000 HTML characters and 32 nested formatting levels. Unsafe tags/attributes/links are removed. Both sanitized HTML and plain text are retained, and history renders through the client sanitizer. This rich-reason contract does not change other workflows' plain-comment contracts.

Decisions, history, audit records and workflow outbox events commit together. Existing workers deliver notifications/email; queues are not proof of delivery. Reviewer notifications link directly to the request, and owner notifications link to their workspace. Names and organization labels are fetched in bounded batches for queue pages.

## Migration and verification

`20261101_0061` follows `20261031_0060`. It adds membership versions, rich feedback/history, the singleton review policy, guardian feedback HTML and settings permissions; expands membership states/current-pair constraints; maps never-joined legacy REMOVED decisions to REJECTED; and imports retained prior review feedback as legacy history. Previously discarded reasons cannot be recovered. Downgrade refuses to discard retained new workflow data.

Apply the migration and matching backend/client/worker release using the normal verified-backup procedure. Do not reset, seed or use `create_all()` on the application database. Retain environment defaults until an administrator reviews and saves the runtime settings.

Focused checks are in `server/tests/integration/onboarding/test_membership_review_workflow.py` and `server/tests/concurrency/onboarding/test_membership_review_concurrency.py`. They require a migrated disposable TEST_DATABASE_URL. `node scripts/verify-membership-review.cjs`, run from client, checks synthetic reviewer/owner/consent/settings screens at 320, 768 and 1440 pixels, including validation, retry and stale-settings behavior. Synthetic browser fixtures do not verify real SMTP delivery or object storage.

Linked-page regressions are covered by `client/tests/integration/users/membership-consent-review.integration.test.tsx`: page-specific decisions, links in both directions, read-only consent previews, consent-only access, exact consent identity, stale reasons, permission loss, retry, required missing consent and self-review. The browser script follows both cross-links at all three viewport widths. The backend workflow suite checks permission/scope-filtered membership context, retained rejection history and user/organization isolation. These page changes require no application-database changes.

Validation on 1 November 2026: the full migration graph applied to an empty disposable PostgreSQL database; 68 combined workflow/onboarding/owner/account integration and concurrency cases passed; 135 selected onboarding/email/notification units and 24 membership/settings authorization cases passed. Frontend checks passed 9 owner/management integration cases, 23 navigation/access units, 60 management contract assertions and 33 synthetic responsive browser checks. Frontend typecheck, focused backend typecheck, ESLint, Ruff and formatting passed. Full server mypy still reports 32 errors in unrelated SDG, generic catalog, events and announcement files; the broader old organization-proposal unit fixtures also fail required logo/profile inputs. Full permission-inventory snapshot has unrelated route drift. No production build, application migration, live SMTP delivery or real storage integration was verified by this change.
