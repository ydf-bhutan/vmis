# Registration controls

Run `node scripts/verify-registration-onboarding.cjs` against the local Next dev
server to verify signup, automatic OTP, dashboard entry, saved-step recovery and
pending-review messaging at desktop/tablet/mobile widths. All API calls use
synthetic fixtures; no real accounts or email are created. The phone-country
verification script below starts at authenticated dashboard participation setup.

Public registration creates a new account and automatically requests email OTP.
After confirmation, normal sign-in completes and the user goes directly to
`/dashboard`. The public form has no existing-account mode; sign-in uses `/login`.
Coordinator account creation follows the same verification-to-dashboard flow.
Registration accepts no account-mode fields; duplicate accounts remain conflicts.

The dashboard separates participation tasks from pending reviews. Its checklist
links to `/dashboard/participation-setup`, which restores the verified user's
saved data and never registers or signs into an account. Personal details and
location/affiliation changes save with **Save and continue**. Pending organization
requests and memberships are restored on return; consent files are submitted at
the final review. A file selected but not submitted must be selected again after
leaving the page. Admin/coordinator permissions remain independent of setup.

Volunteer/applicant account forms omit username. The server generates a unique
username, editable later in the dashboard profile editor. Registration/login for
an unverified account retains only a password-proven verification credential in
memory; it cannot access private APIs or establish a refresh session. Six-digit
email codes are requested automatically when the verification step opens, with
manual retry if sending fails and a resend button after the cooldown. Codes
support leading zeroes, paste/autofill, expiry, resend cooldown and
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
