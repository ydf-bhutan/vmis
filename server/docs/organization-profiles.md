# Organization / Institution profiles and registration evidence

Migration `20261101_0063` adds these fields to official organizations and proposed
organization requests. Apply it with the matching backend and client; no reset or
seed is needed. Existing values and historical supporting documents are retained.
The migration does not infer registration status from a type, name or old file.

| API field | Validation |
| --- | --- |
| `year_of_establishment` | Optional integer, 1000 through the current UTC year; database range 1000–9999 |
| `acronym` | Optional trimmed text, at most 50 characters |
| `website_url` | Optional full HTTP(S) URL, at most 2048 characters, without credentials; links are never fetched by the backend |
| `vision`, `mission` | Optional plain text, at most 10,000 characters each |
| `registration_status` | Required for new official records and requests: `REGISTERED`, `NOT_REGISTERED`, or `EXEMPT` |
| `registration_exemption_reason` | Required only for `EXEMPT`, at most 1000 characters |
| `registration_certificate_file_id` | Required only for `REGISTERED`; owned, verified private PDF up to 10 MiB |

Registration status is separate from the organization's lifecycle/review status.
`EXEMPT` means registration is declared not applicable, for example for a government
entity or public institution. The applicant explains the basis and staff review it;
the system does not infer legal exemption from editable catalog names. An exemption
declaration does not bypass proposal review or grant coordinator permissions.

Registered records may include an optional `registration_number`. Other declared
statuses must have no registration number or certificate. Only exempt records may
have an exemption reason. Database CHECK constraints enforce these combinations,
including NULL handling. PATCH validates the complete locked record, so clearing
only the certificate of a registered record fails. Change the declaration and its
dependent fields together. Existing records retain NULL status (“Not provided”)
until updated; unknown-status proposals must be corrected before approval/resubmit.

Certificate uploads use `ORGANIZATION_REGISTRATION_CERTIFICATE` through the existing
file service. Ownership, READY status, purpose, detected PDF MIME, size, private
promotion and domain writes are enforced server-side. Approval copies profile
fields and the certificate to a newly created official record. Resolving a duplicate
against an existing official record preserves the existing record's data.

Private downloads:

- `GET /api/v1/organization-registration-requests/{request_id}/registration-certificate-url`:
  owner with `profile.read`, or reviewer with current permission/scope.
- `GET /api/v1/organizations/{organization_id}/registration-certificate-url`:
  `organizations.read`.

Public directory listings include short metadata and registration status; the public
detail endpoint also includes vision and mission. Both exclude certificate IDs and
exemption explanations. Directory and request
search also match acronyms. Website links open with `noopener noreferrer` in the UI.

Profile and coordinator drafts retain bounded partial form values and report saved
file purposes. New certificate uploads use the dedicated purpose; legacy supporting
documents are retained as historical evidence and are not silently reclassified.
The request's legacy `supporting_file_id` remains read-only, with its original
authorized download route. New writes use `registration_certificate_file_id`.
Internal draft evidence field names remain compatible with existing draft storage.

Deploy after a verified backup using `uv run alembic upgrade head` from `server/`
against the intended deployment database. Downgrade refuses to discard retained
profile or certificate data; rollback requires restoring the verified backup.

Private profile/coordinator drafts are bounded to 128 KiB to accommodate the new
Unicode vision/mission values; oversize drafts receive a readable 422 response.


## Validation errors

Create, request and patch inputs validate profile bounds, establishment year, safe
HTTP(S) website links and country-aware phone numbers. Admin contact phone numbers
use the same E.164 normalization as owner requests. Services revalidate registration
evidence against the locked record after partial updates. Conditional evidence
errors identify `registration_certificate_file_id`, `registration_exemption_reason`
or `registration_status` in the 422 detail location. Certificate type/size errors
also identify their field. Profile-draft finalization prefixes Pydantic locations
with the personal, organization or consent section; incomplete draft saves remain
permissive. Responses omit rejected input and exception context when converting
internal validation failures.
