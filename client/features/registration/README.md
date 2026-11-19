# Registration controls

The shared organization picker is a shadcn combobox backed by `GET /api/v1/organizations`. It loads only while open and requests one server page of 20 records at a time. Search is debounced for 250 ms, cancels superseded requests and resets paging only when the trimmed term changes. The popup displays result counts and previous/next controls; choosing an organization keeps its name visible even when another page is searched. Existing location filters remain available to coordinator/participation flows; profile affiliation selection searches without them. New organization requests still collect their own geography. Tests cover page boundaries, empty/error/retry, late responses, keyboard selection and resume.

## Portfolio onboarding update (30 October 2026)

Verified registration now continues through the [combined private profile](../portfolios/README.md). Account signup remains minimal. Portfolio personal/programme editors own details shared by volunteers and coordinators; coordinator applications read the saved personal details and collect appointment-specific information. Volunteer affiliation and consent use the existing wizard at `/dashboard/profile/participation`. The old participation-setup and portfolio routes redirect to My profile; registration-role tabs are public-only. See [contracts and persistence](../../../docs/PORTFOLIOS.md).

Volunteer registration and both coordinator application pages share a compact,
flat layout with ordinary page headings and no large hero banner. A three-choice
shadcn/Base UI tab list switches between these canonical paths:

| Tab                   | URL                               |
| --------------------- | --------------------------------- |
| Volunteer             | `/register/volunteer`             |
| Cluster coordinator   | `/register/cluster-coordinator`   |
| Dzongkhag coordinator | `/register/dzongkhag-coordinator` |

`/join` and `/register` permanently redirect to the volunteer tab. The former
`/apply/cluster-coordinator` and `/apply/dzongkhag-coordinator` URLs redirect to
their matching tabs. Product navigation links use the canonical URLs.

The shared `/register/layout.tsx` keeps the tabs mounted across navigation.
Hover/focus prefetches destinations; transitions and initial session/data checks
show a shadcn form skeleton. Arrow keys move focus and Enter/Space activate a tab;
Back/Forward and direct URLs restore the selected tab. Loading does not add an
artificial delay. Credentials use memory or HttpOnly cookies, never browser storage.

Dashboard participation setup includes the same choices. Verified users following
the volunteer-registration link open their saved participation setup directly;
new registrations still finish verification and open the dashboard.

Run `node scripts/verify-registration-onboarding.cjs` against the local Next dev
server to verify redirects, slow-loading skeletons, keyboard/history navigation,
signup, automatic OTP, dashboard entry, saved-step recovery and
pending-review messaging at desktop/tablet/mobile widths. All API calls use
synthetic fixtures; no real accounts or email are created. The phone-country
verification script below starts at authenticated dashboard participation setup.

Public registration creates a new account and automatically requests email OTP.
After confirmation, the verified session completes and the user goes directly to
`/dashboard` for volunteers. Coordinator signup uses the same short account form,
then opens `/dashboard/my-coordinator-applications/cluster` or
`/dashboard/my-coordinator-applications/dzongkhag`. Existing verified users go
straight to that editor. The public form has no existing-account mode; sign-in
uses `/login`. The login link retains a bounded coordinator intent rather than
accepting an arbitrary redirect URL.
Registration accepts no account-mode fields; duplicate accounts remain conflicts.
Refreshing a registration or login verification screen restores its pending
account and existing challenge through a 15-minute HttpOnly verification cookie.
Restoration sends no extra email and retains the server's expiry/resend times;
the entered code and password are never persisted. Confirmation creates the
normal refresh session atomically and clears the pending cookie, allowing a
restored screen to open the dashboard without re-entering a password. Expired
or invalid credentials offer login recovery on the session error screen. Choosing
**Log in again** there clears the pending cookie first.

Coordinator intent is signed into the verification credential, so refreshing OTP
also preserves the intended application. My coordinator applications offers one
Apply action followed by a coordinator-role choice. Applying requires the profile's
first name, date of birth, gender and phone, and verified email when the onboarding
policy requires it. Direct editor links show the same profile requirement; existing
drafts remain available. The server validates these requirements on submission.
The private editor collects application details, supporting documents and the
appointment selection on one page for direct submission. A Cluster Coordinator selects a listed
Organization / Institution without entering their address again; requesting a
new one requires that Organization / Institution's address. A Dzongkhag
Coordinator selects the Dzongkhag they want to coordinate, independently of
their profile address. The editor prefills the account profile and allows
incomplete entries to be saved with **Save and close**.
Cluster applicants may optionally indicate that they are staff or part of the
selected Organization / Institution. This self-reported answer is shown to
reviewers and does not create or verify membership.
An expression of interest / appointment letter and a PSEA test certificate are
required to submit, while incomplete drafts can be saved without them.
Applicants and reviewers can preview submitted documents in the coordinator
application details using the authorized private-document preview.
My coordinator applications presents drafts and submitted applications in one
table, with drafts on the first page. Submitted application details show the
target, statement, documents, reviewer feedback and available actions. Applicants
can filter by status and coordinator type; submitted application filters are
applied by the server before pagination. My coordinator applications lists
drafts with **Continue application** and a confirmed **Discard draft** action;
the dashboard homepage has no applications card.

Private drafts are stored in `coordinator_application_drafts`, one per owner and
coordinator type. Its bounded form values exclude email, username and passwords.
Updates and deletion require the current version; stale saves return 409 and
retain local entries. Draft uploads are owned, READY files promoted with the
draft reference and restored by ID/name after refresh or another login. Saving
a draft creates no reviewer notification or appointment. Final submission uses
the existing validation/approval workflow and consumes the matching owned draft
in the same transaction. Separate organization proposals remain separate reviews.

Run `node scripts/verify-coordinator-onboarding.cjs` against the local Next server
for synthetic coordinator signup, OTP refresh, profile prefill, draft/step
recovery, private document reuse and submission at 1440, 768 and 320 pixels.

The dashboard separates participation tasks from pending reviews. Its checklist
links to `/dashboard/participation-setup`, which restores the verified user's
saved data and never registers or signs into an account. Personal details and
location/affiliation changes save with **Save and continue**. Pending organization
requests and memberships are restored on return; consent files are submitted at
the final review. A file selected but not submitted must be selected again after
leaving the page. Admin/coordinator permissions remain independent of setup.

Volunteer/applicant account forms omit username. The server generates a unique
username, editable later in the dashboard profile editor. Registration/login for
an unverified account uses only a password-proven verification credential in
memory and an HttpOnly resume cookie; it cannot access private APIs or establish
a full refresh session. Six-digit
email codes are requested automatically when the verification step opens, with
manual retry if sending fails and a resend button after the cooldown. Verification
uses a standard shadcn text input with numeric keyboard, paste/autofill,
and Enter submission. The field and primary action match the registration form's
width, with centered resend and login actions below. Its flat layout keeps the
email, code and recovery actions together without an outer card. Codes support leading zeroes,
expiry, resend cooldown and
retry after a successful confirmation followed by a failed sign-in. Full login
and private onboarding requests begin only after verification.

Country and Bhutan district selectors are searchable. Changing a parent clears
dependent selections; optional Gewog/Chiwog choices can be cleared explicitly.
Organization search starts in a selected district and can expand to the country,
keeps a visible selected-name summary across result pages/searches, disables stale
results while a new search loads, and offers an organization request when no
approved result exists. Country/location/error/retry rules remain server-owned.

`PhoneInput` is the shared phone-number control used by registration fields. It uses the installed shadcn/Base UI combobox and the fixed calling-code dataset from `libphonenumber-js`; calling-code choices do not come from the managed location-country API.

The country-code popup keeps search and its result count outside a bounded, natively scrollable list. It renders 20 matching countries initially, appends 20 near the scroll boundary, and offers a shadcn **Load more** button for keyboard and assistive-technology access. Keyboard highlighting across the last visible option also reveals the next page. Wheel/touch scrolling is isolated from Lenis page scrolling. Search matches country names, ISO codes and calling codes across the complete local dataset, ignores accents/case, and resets pagination and scroll position. Reopening starts at page one with the current country first. Selecting a country retains the national phone digits and returns focus to the phone field.

Local incremental pagination suits this small static dataset: it keeps the popup compact without adding network requests for each page or requiring numbered controls. Managed residence/location-country data remains a separate API catalog.

Phone validation uses the full `libphonenumber-js/max` metadata to check number length and country-specific digit patterns. Personal, guardian and organization contacts each retain an independent phone country in the draft, including countries sharing a calling code. Validation runs after blur and at step/submission checks; errors identify the selected country and calling code. A pasted international number updates the phone country, and clearing the number keeps the current selection. Existing profiles infer their phone country from the saved international number. Phone country is independent of residence/organization geography and is not added to API payloads.

Registration, own-profile, guardian-consent and organization-proposal write schemas also validate with the backend `phonenumbers` library and normalize accepted numbers to E.164. Existing Bhutan national-number API inputs remain accepted and are normalized with `+975`; other countries use their explicit international prefix. Invalid numbering plans, prefixes, lengths, extensions and alphabetic input receive 422 errors. Validation checks numbering rules, not whether a number is assigned or owned by the applicant. Optional contacts retain their existing omission/null behavior.

To verify the dropdown in Chrome with synthetic API fixtures, start `pnpm dev` from `client/`, then run in another terminal:

```sh
node scripts/verify-registration-countries.cjs
```

The script imports the project's Playwright dependency and uses installed Chrome by default. Set `PLAYWRIGHT_CHANNEL` for another installed Chromium channel, or `REGISTRATION_TEST_WEB` for a different local frontend URL. It intercepts every API request and fails on unexpected endpoints; no backend is required. Checks cover native wheel scrolling, incremental/manual/keyboard pagination, all countries without duplicates, off-page and accent/code searches, empty results, preserved phone digits, reopening, focus and viewport bounds. It also verifies invalid Bhutan patterns, US/Canada shared-code validation, blocking invalid step progression, correcting country selections, international paste and retaining the selected country after clearing. Screenshots go to ignored `test-results/registration-countries/`. This is a browser integration fixture, not a live registration E2E journey.

Run `pnpm test:unit features/registration/lib/phone.unit.test.ts` for phone and wizard-validation unit cases. From `server/`, `uv run pytest tests/unit/onboarding/test_registration_phones.py` checks schema boundaries; `uv run pytest tests/integration/onboarding/test_registration_phones.py` additionally requires a migrated disposable `TEST_DATABASE_URL` as described in [testing](../../../docs/TESTING.md). The database tests exercise invalid registration requests and authenticated profile updates with normalized persistence; server CI runs them alongside auth integration.

Organization requests use their selected country and deepest location as **Organization address**, with no separate address textarea. Optional logos use the shared private upload service under `ORGANIZATION_LOGO`: static JPEG/PNG only, at most 2 MiB and 2048 × 2048 pixels, no SVG/GIF/animation. The server fully decodes the image, verifies ownership/READY/purpose and promotes it in the same transaction as the draft or domain reference. Profile and coordinator drafts restore logo references. Request approval carries the logo to a new organization; private logo URL endpoints authorize the exact organization/request. Administration can replace/remove the logo. Migration `0059` adds logo foreign keys, explicitly names organization address columns and preserves old free-text notes as legacy data. Existing-organization selection still requires only name selection; its request flow retains the structured address fields.

Organization / Institution requests include optional establishment year, acronym,
website, vision and mission. Registration status is explicit: Registered reveals a
required private PDF Registration certificate; Registration not required reveals a
required explanation (for example a government/public institution); Not registered
requires no attachment. Only relevant evidence fields are sent. Profile/coordinator
drafts restore these values and only reuse files with the dedicated
`ORGANIZATION_REGISTRATION_CERTIFICATE` purpose. New profile metadata and certificates
appear on owner, reviewer and official detail pages. See the
[backend profile contract](../../../server/docs/organization-profiles.md).

Private profile/coordinator drafts are bounded to 128 KiB to accommodate the new
Unicode vision/mission values; oversize drafts receive a readable 422 response.

### Organization / Institution form validation

Organization / Institution create/edit, request, resubmission and onboarding fields use
shared Zod rules in `features/organizations/schemas/organization-details-schema.ts`
and `organization-schema.ts`, with existing controlled React state and resumable drafts.
`RegistrationField` and shared selector controls show shadcn field errors after blur,
then revalidate on edits. Submit checks all active fields, focuses an invalid control,
and preserves values. Native browser validation is disabled on final-submit forms so
messages stay consistent. Incomplete draft saves remain allowed.

Required controls display `*` and `aria-required`; optional fields are labeled.
Name, type, registration status and request geography are required. Certificate and
exemption reason become required only for Registered and Registration not required,
respectively. Contact information, year, acronym, website, vision, mission and
registration number are optional; supplied values must satisfy the schema.

The API transport retains only validation locations and messages, allowing forms to
place backend 422 errors beside their inputs without retaining rejected values or
Pydantic error context. Profile completion errors include their personal,
organization or consent section so similarly named fields are not confused.
