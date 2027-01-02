# Registration frontend/backend integration

The existing `/register`, `/apply/cluster-coordinator` and
`/apply/dzongkhag-coordinator` pages now submit to FastAPI. Changes are limited to
registration components/services, the registration-specific API/schema additions,
their migration, documentation and validation helpers. Other frontend pages,
login/dashboard functionality and review permissions were not changed.

## Setup

From `server/`:

```powershell
uv sync
uv run alembic upgrade head
uv run python -m app.seeders.seed_bhutan_locations
uv run python -m app.seeders.seed_rbac
uv run python -m app.seeders.seed_organization_types
uv run uvicorn app.main:app --reload
```

Migration `20261006_0007_registration_form_fields.py` adds nullable personal
marital-status/qualification/address fields and a separate PSEA
certificate reference. It follows the existing email migration. The migration was
applied only to the disposable validation DB during implementation; run the command
above against your configured application DB before using these fields.

Set `NEXT_PUBLIC_API_BASE_URL=http://localhost:8000` in the client's local environment
and run `pnpm dev` from `client/`. Use an origin only, without `/api/v1`. The existing
HTTP client keeps authenticated requests credentialed and no-store. For local HTTP,
set REFRESH_COOKIE_SECURE=false; production requires HTTPS and secure cookies. The
API CORS/trusted-origin list must contain the frontend origin. See [email.md](email.md)
for SMTP configuration and in-app/separate worker settings; live email verification
requires a configured sender. Uploads require the existing private object store,
browser PUT CORS/required headers and exposed ETag for multipart completion.

## Implemented flows

**Volunteer:** personal details → live organization/Dzongkhag selection (or a missing
organization request) → Motivation and guardian consent → account and
review. A new account uses `/auth/register`; an existing account signs in and
enrolls in volunteer participation through the current-account endpoint if needed. Email is
verified before completing registration. Profiles, primary membership and private
consent are saved through their existing endpoints. Success shows the actual
membership/consent states; it does not claim participation eligibility while required
review is pending. Independent affiliation is offered only when the server policy
enables it. A requested organization remains pending until approval; affiliation
to its canonical record can be completed afterward.

**Cluster Coordinator:** create a basic User account or sign in to the existing account;
verify email when required; complete personal/designation details; select an approved
organization or request one, then submit the reason and supporting letter.
Approval reserves the appointment. Submit the PSEA certificate through My
coordinator applications for review. Applicants can view assigned records while they wait. Management actions unlock only when a reviewer approves the certificate. Changes requested allow the applicant to upload a revised certificate. Rejection closes the certificate review.
Reports, account administration and coordinator assistant tools require clearance.
A missing-organization application references the owned proposal.
Organization and coordinator approval remain separate. Existing Volunteers retain
their account/role. New applicants gain no coordinator role or assignment on submission.

**Dzongkhag Coordinator:** the same account/verification steps followed by selection
of an active Bhutan DZONGKHAG UUID. Submission sends ADMINISTRATIVE_AREA with only
its area target, plus application details/documents. Approval still grants privileges.

The forms retain shadcn controls, responsive layouts and review steps. Mock district/
organization records and fake six-digit verification are removed. UUID-backed select
options display the live names. The real emailed verification token is confirmed
through the authenticated API. First/last name and username inputs match the account
contract. Guardian contacts are collected explicitly instead of invented from the
uploaded document. Optional organization preview fields without a backend contract
(short name, establishment year, website and free-text Gewog) are no longer collected;
every displayed field has a persisted destination.

## Security and recovery

Access JWTs stay in the existing in-memory store; refresh uses HttpOnly cookies.
Passwords are cleared after successful authentication and are not persisted to
browser storage. Registration rejects an unexpected account change after token
refresh. Authenticated API calls retry once on 401, preserving the current owner.
Upload requests use only returned signed-URL headers, omit credentials/bearer tokens,
and disallow redirects. PDFs are validated by the existing file service and promoted
only when attached to the owning registration record. Both single and multipart
upload protocols are supported. The backend keeps purpose/ownership/READY checks.

Buttons prevent double submission. Local account and proposal checkpoints prevent
duplicate account creation on later failures; completed file uploads are reused for
the same owner/purpose. Lost-response recovery reconciles only matching owned pending
records. Changed application/proposal content is not silently substituted with an old
submission. An upload failure leaves a retryable application screen. Existing consent
can be reused explicitly; its review state cannot be overwritten by this form.
Draft credentials/documents are not saved across a page reload; use the existing-account
path after returning rather than creating another account.

Personal, guardian and organization phone fields use a shared searchable country-code
picker, defaulting to Bhutan (+975). Search accepts country names, abbreviations and
calling codes. Pasted international numbers update the displayed calling code;
submission includes a normalized international number. Existing local Bhutan numbers
are normalized when sent, without changing their subscriber digits. The picker supports
keyboard selection and a compact mobile layout.

## Registration API additions

| Method/path | Purpose |
| --- | --- |
| GET /api/v1/onboarding/options | Public policy flags only; no SMTP credentials or internal reviewer settings. |
| POST /api/v1/me/volunteer-registration | Idempotently add VOLUNTEER to the authenticated ACTIVE account. Cannot grant coordinator privileges or revive an expired Volunteer role. |
| PATCH /api/v1/me/profile | Existing endpoint extended with nullable marital_status, qualification, address_text. |
| PATCH /api/v1/me/volunteer-profile | Saves programme details. |
| Coordinator application create/edit/read | Create and edit accept the supporting letter. Reads return a nullable PSEA attachment and preserve historical certificates. |
| GET /api/v1/me/coordinator-applications | Paginated applicant table summaries. Supports status and application type filters. Returns the ID, type, status, submission date, whether a PSEA certificate exists, and its review status. |
| GET /api/v1/me/coordinator-applications/{id} | Full application and action history for the authenticated owner. A missing or non-owned application returns 404. |
| PUT /api/v1/me/coordinator-applications/{id}/psea-certificate | The applicant can submit an owned private PDF for review or replace it after changes are requested. |
| POST /api/v1/admin/coordinator-applications/{id}/psea-certificate/{action} | Authorized reviewers can approve, request revision, or reject the current certificate version. A reason is required for revisions and rejection. |
| GET /api/v1/coordinator-applications/{id}/supporting-document-url?document_kind=psea | Existing download endpoint extended; current applicant or authorized Admin only. Default remains supporting letter. |

No review/approval workflow or global role assignment API is changed. Existing
onboarding contracts are reused. Native Bruno/Postman collection documentation is
extended for the new fields and two registration endpoints.

## Validation

The results below are from the original release. Its browser driver has been removed; the
[end-to-end tests](../../client/tests/e2e/README.md) cover registration now.

The Node Playwright driver ran against the
explicitly opt-in `scripts.registration_validation_api` helper, which refuses a
nonlocal/non-test DB and requires live SMTP/storage to be disabled. It used actual
FastAPI authentication, policies, registration and PostgreSQL persistence with an
injected object-storage Protocol fake. The browser's API traffic went to this
isolated server; it never registered QA users in the configured application DB.

Five browser scenarios passed: Volunteer registration/private consent, existing
Volunteer application on the same account, new Cluster application with one failed
upload and retry, new Dzongkhag application, and linked missing-organization request.
The browser also exercises single and multipart uploads, one 401/access-token
refresh per context, verifies that
storage requests carry no VMIS Authorization header, and checks no overflow at
360px. Database assertions confirm saved optional fields, retained roles, PENDING
states and two distinct supporting/PSEA file references. No uncaught browser errors.
Screenshots/results are kept under gitignored `server/tmp/registration-browser/`.

Backend tests cover idempotent existing-account Volunteer signup, expired-role denial,
field persistence/protected status, public-option secrecy and PSEA ownership/private
download. Final verification: **221 backend tests passed, 1 live RustFS test skipped**;
209 application files passed mypy; focused Ruff lint/format passed. Client typecheck,
registration ESLint/Prettier and the production build passed. The guarded registration
migration downgrade/re-upgrade and metadata check passed on the disposable DB. Browser
QA records were removed and the isolated server stopped. Real SMTP, deployed
RustFS/browser CORS and production deployment are not claimed as validated.
