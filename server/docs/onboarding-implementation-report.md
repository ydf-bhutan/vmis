# Backend onboarding implementation report

Follow-up: the email worker/provider integration described here as deferred has now
been implemented. See [email.md](email.md) for current Google SMTP setup and delivery
behavior. This report retains the original onboarding implementation/validation snapshot.

Implementation date: 2026-10-06. Scope: `server/` only. The supplied 17-page
`Flow.pdf` was read as a business reference; the pasted implementation request
defined the authorized implementation scope. Existing user changes and frontend
files were preserved.

## 1. Existing architecture discovered

The backend uses async FastAPI, Pydantic 2, SQLAlchemy 2, PostgreSQL and Alembic,
managed with uv. Existing modules provide accounts/profiles, JWT access auth,
HttpOnly refresh sessions, role-permission enforcement, generic hierarchical
locations and a reusable private Files service. Modules follow
`models/schemas/repositories/services/routers`; successful responses use the shared
ApiResponse/PaginatedApiResponse contracts. There was no durable business audit,
workflow history, notification worker or email provider integration.

## 2. Modules added or changed

Added `organizations`, `volunteers`, `coordinators` and `onboarding`, retaining
the existing layers and one model file per table. Integrated through `app/main.py`,
model registration and Alembic imports. Updated settings, account registration
service, existing profile model, RBAC seeds and Files purpose registry. Added a
small business-date helper and workflow schema/model mixins. Windows timezone
support uses the runtime `tzdata` dependency. No frontend implementation was changed.

## 3. Database tables added

Fifteen tables:

| Module | Tables |
| --- | --- |
| Organizations | organization_types, organizations, organization_registration_requests, organization_registration_request_actions, organization_memberships |
| Volunteers | volunteer_profiles, volunteer_consents, volunteer_consent_actions |
| Coordinators | coordinator_applications, coordinator_application_actions, organization_coordinator_assignments, administrative_area_coordinator_assignments |
| Onboarding integration | audit_logs, workflow_events, email_verifications |

PostgreSQL enforces status/target/date constraints, unique normalized organization
identity and registration number, active proposal/application uniqueness, one
ACTIVE primary affiliation per user and one active primary coordinator per target.
The configurable single-coordinator service rule is serialized through target and
user row locks. UUID FKs reference existing users, files and locations.

## 4. Existing tables changed

`user_profiles` gains optional `location_id` referencing generic `locations` with
RESTRICT deletion. Existing personal fields are reused, not duplicated.
No account-status enum is repurposed as a workflow state. Existing user_roles and
role_permissions are reused without adding another authorization system. Review and
assignment history retains user references with SET NULL on user deletion;
ordinary profile and ephemeral email challenge records follow existing profile/auth
CASCADE conventions. No new hard-delete HTTP API is introduced.

## 5. Alembic migration

`alembic/versions/20261006_0005_onboarding_workflows.py`, revision
`20261006_0005`, follows `20261005_0004`. Upgrade, verified-empty onboarding table
downgrade, re-upgrade and `alembic check` passed on the local disposable validation
database. The configured application database was not migrated.
`scripts/verify_onboarding_migrations.py` refuses populated onboarding tables,
personal-location references, a wrong starting revision or a nonlocal/non-test DB.
The downgrade check ran before organization types were seeded persistently.

## 6. Roles added or reused

Added APPLICANT, CLUSTER_COORDINATOR and DZONGKHAG_COORDINATOR. Reused ADMIN and
VOLUNTEER. Existing legacy COORDINATOR is preserved and receives no implicit
organization/Dzongkhag authority. A person can retain VOLUNTEER and gain a coordinator
role on the same account; a basic applicant can be appointed without Volunteer signup.

## 7. Permissions added

Thirty dot-separated permissions in `app/seeders/onboarding_permissions.py`:

- organizations.read/create/update/activate/suspend/archive and organizations.types.manage.
- organizations.requests.read_all/read_scoped/review/approve/reject/request_revision.
- organizations.memberships.read_scoped/review/manage.
- volunteers.read_scoped/read_all.
- volunteers.consents.read_scoped/read_all/verify/request_revision/reject/admin_override.
- coordinators.applications.read_all/approve/request_revision/reject.
- coordinators.assignments.read/manage.

The slash notation above expands to separate full permission codes; it is not a
wildcard permission stored in SQL. Their descriptions and exact codes are in the
seeder source and existing permission catalog API.

## 8. Role-permission assignments

| Role | New-domain capabilities |
| --- | --- |
| ADMIN | All 30 permissions, plus existing backend capabilities. |
| APPLICANT | Existing profile.read/update and own Files upload/read/delete; own application/proposal actions use authenticated ownership checks. |
| CLUSTER_COORDINATOR | Scoped Volunteer read, scoped consent read/verify/revision/reject, scoped affiliation read/review; own profile and Files. |
| DZONGKHAG_COORDINATOR | Scoped Volunteer read, scoped consent permissions and scoped organization proposal read/approve/reject/revision; policy flags separately enable delegation/fallback. |
| VOLUNTEER | Existing role capabilities retained; own Volunteer APIs enforce role and ownership. |
| Legacy COORDINATOR | Existing grants retained; no scoped onboarding authority is inferred from its name. |

Permissions never substitute for an effective assignment when scope is required.

## 9. Public APIs added

GET `/organization-types`, `/organizations`, `/organizations/{organization_id}`.
Discovery exposes ACTIVE canonical organizations, without reviewer/applicant data.
POST `/auth/register` creates an APPLICANT account; existing
`/volunteers/register` remains available and preserves its response contract.
Login/refresh/logout reuse existing auth.

## 10. Volunteer and account-owner APIs added

GET/PATCH `/me/profile` and `/me/volunteer-profile`;
POST/GET/PATCH `/me/volunteer-consent`, resubmit and private document URL;
GET `/me/volunteer-eligibility` and `/me/onboarding-status`;
own affiliation list/create/make-primary/leave;
own proposal/application list/detail/revision editing/resubmit/cancel;
authenticated email verification request/confirm. Applicants use their existing
account for proposal/application workflows, without an unnecessary Volunteer role.

## 11. Cluster Coordinator APIs added

Scoped consent list/detail/verify/request-revision/reject/document URL;
scoped pending/current affiliation lists and approve/reject actions;
scoped Volunteer directory list/detail. Consent summaries omit guardian contacts.
Direct out-of-scope detail/review/download returns 403.

## 12. Dzongkhag Coordinator APIs added

The same scoped Volunteer directory supports active assigned area subtrees.
Consent fallback uses the coordinator consent endpoints only when
ONBOARDING_CONSENT_FALLBACK=ADMIN_AND_AREA and no eligible Cluster Coordinator exists.
Organization proposal review uses the shared review endpoints only when
ONBOARDING_AREA_CAN_REVIEW_ORGANIZATIONS=true, within the assigned subtree.
These business defaults remain disabled/restricted to Admin.

## 13. Admin APIs added

Organization type catalog/create/update/activate/deactivate;
organization list/create/detail/update/activate/suspend/archive;
proposal list/detail/approve/request-revision/reject;
consent review aliases with explicit permissions/override;
coordinator application list/detail/approve/request-revision/reject;
coordinator list/detail, paginated organization/area assignments, deactivation and
disabled-by-default manual assignment. Existing geographic APIs supply targets.
There are **85 new HTTP operations**, documented in OpenAPI and the collection.
Administrative lists use bounded pagination and filtered SQL; detail histories are
loaded separately without per-row history queries on administrative lists.

## 14. Scope authorization implemented

WorkflowActor uses existing JWT/current-user/permission services and current roles.
Consent writes combine permission, live role, live assignment, ACTIVE organization
and the Volunteer's current ACTIVE primary affiliation. Area scope uses a bounded
recursive query over existing active locations. Consent fallback checks organization
or personal location and absence of eligible Cluster review. Read-all authority is
separate from national write override. Role expiry, assignment deactivation and
future start dates remove scope. Organization delegation checks permission plus
configured policy and current area scope. Domain file URLs authorize through the
same business record before using the Files service.

## 15. Workflows and transitions implemented

Proposal/application: PENDING → APPROVED, REVISION_REQUIRED, REJECTED or CANCELLED;
REVISION_REQUIRED → owner edit/resubmit to PENDING or cancel. Consent: PENDING →
VERIFIED, REVISION_REQUIRED or REJECTED; revision-only editing/resubmission; rejected
record preserved and new submission permitted. Affiliation: PENDING → ACTIVE/REMOVED,
owner leave → LEFT, active-primary switching. Organization lifecycle: ACTIVE,
SUSPENDED, ARCHIVED; ARCHIVED is terminal. Assignment deactivation retains history.

Organization and coordinator approval are separate. Linked coordinator approval
before organization approval fails with 409. Coordinator status/role/assignment/
history/audit/outbox commit together. Repeated/concurrent approval creates one
appointment. Status/reviewer/target fields cannot be arbitrarily patched.

## 16. Notifications integrated

Transactional `workflow_events` stores applicant outcome, review-required and email
verification events. Payloads contain IDs/states, not document contents, tokens or
signed URLs. There was no existing delivery infrastructure to call. The
VerificationEmailTransport Protocol and purpose-specific token derivation provide
an integration boundary. **QUEUED means recorded, not delivered.** The external
worker/provider, reviewer recipient resolution, retries and delivery handling remain
explicit TODOs in [onboarding.md](onboarding.md), as allowed by the task request.

## 17. Audit logging integrated

Durable audit_logs and separate proposal/coordinator/consent action histories are
created in the mutation transaction. They retain actor/action/time, review reasons
in private action records, state/identity metadata and historical document references.
Generic audit/outbox JSON excludes guardian data and private document contents.
Injected failure tests prove rollback of approval side effects and file promotion.
Existing Files infrastructure logging continues to serve storage events; it is not
claimed as a replacement for durable business audit.

## 18. Seeders added or extended

RBAC seed adds the new roles and 30 permissions idempotently, retaining existing
roles and grants. Organization type seed adds SCHOOL, COLLEGE_UNIVERSITY,
YOUTH_GROUP, CSO_NGO, COMMUNITY_GROUP and OTHER without rewriting existing choices.
The actual type command ran twice: **6 created**, then **0 created**. The RBAC
command ran twice in the temporary TCP verifier. Integration tests also check type
idempotency and account/role preservation. No speculative Gewog/village seed added.

## 19. Tests added

`tests/test_onboarding_policies.py`: age/birthday boundaries, consent policy,
application target shapes, immutable workflow fields, null handling and production
debug-token prevention.

`tests/test_onboarding_integration.py`: real PostgreSQL/API flows for separate
organization/coordinator approval, revisions, duplicate resolution, ownership,
role coexistence, affiliation verification/primary/leave, private document access,
cross-organization denial, fallback/delegation, role/assignment lifecycle, rollback,
email verification, policy gates, manual/multiple appointments and timezone filters.
Each workflow test rolls back its fixture transaction; storage uses an injected fake.

`tests/test_onboarding_concurrency.py`: independent PostgreSQL sessions verify one
approval, role relation, assignment, history action and approval audit.

`tests/test_onboarding_collections.py`: all 85 operations covered, 102 request files,
empty secret variables, native Bruno conversion/schema validation and Postman script
syntax; 18 collection request/script replays against the real API cover approvals,
consent, eligibility and negative transitions/permissions.

## 20. Verification results

| Check | Outcome |
| --- | --- |
| Full backend pytest | **194 passed, 1 skipped**, with two existing dependency deprecation warnings. Includes 60 new onboarding test cases. The skipped case is live RustFS. |
| Mypy | 187 application files passed. |
| Focused Ruff lint/format | New/changed implementation, migration, helpers and tests pass. |
| Broad Ruff | Nine pre-existing findings remain in untouched permission/role/user catalogs and shared response generic syntax; broad lint is not claimed as passing. |
| Alembic | Disposable upgrade, guarded empty downgrade/re-upgrade and metadata check passed. |
| Seed commands | Organization types 6 then 0; RBAC executed twice; generated QA Admin removed. |
| TCP startup | Started/stopped temporary Uvicorn; liveness/readiness, OpenAPI, organization types, own onboarding status, Admin application list, auth/cookies and anonymous denials passed. |
| Route inventory | 140 total method/path registrations; no duplicates. OpenAPI contains 122 paths and unique operation IDs. |
| Native client assets | 102 onboarding requests accepted by native Bruno converter/schema; all Bruno/Postman scripts compile; 18 requests replayed against API. Original 47 Files requests remain and their existing replay tests pass. |
| Infrastructure boundaries | Application DB unchanged; live RustFS test skipped; no production IAM/CORS, mail delivery or GUI execution claimed. |

Validation commands and guarded scripts run from `server/`. Tests set
DATABASE_URL/TEST_DATABASE_URL to the disposable database and BRUNO_NODE_MODULES to
locally available validator packages. Source credentials, JWTs and signed URLs were
not printed or added to collection environments. Existing dependency deprecation
warnings remain separate from test failures.

## 21. Collection paths

Existing Postman collection extended:
`server/postman/VMIS_Files.postman_collection.json`, root folder **Onboarding**.
Existing environment extended: `VMIS_Files.postman_environment.json`.
The existing Locations Postman collection/environment remain preserved.

Native Bruno: `server/vmis-api-docs/onboarding/`, **onboarding local** environment.
All requests include scalar Markdown Docs, parameters/body constraints, response
shape, permissions/scope, workflow prerequisites, errors and capture/tests.
No duplicate onboarding collection was created. Generator:
`scripts/build_onboarding_collections.py`; Files regeneration now retains Onboarding.

## 22. Assumptions made

Consent applies to all Volunteers by default; age threshold 18 is provisional when
UNDER_AGE is chosen. Primary affiliation requires verification. Independent
Volunteers are disabled. Consent fallback is Admin-only. Proposal review is
Admin-only. One active coordinator per target is the staffing default; supporting
documents are optional; email verification is required for applicants. No automatic
Coordinator privilege follows from Volunteer signup, proposal approval or role name.
Profile completeness uses first/last name and date of birth. The exact business
policy decisions are documented rather than presented as settled YDF policy.

## 23. Rules intentionally configurable

Consent policy/age, independent affiliation, membership verification, area consent
fallback, area proposal delegation, coordinator multiplicity, supporting-document
requirement, email gate and manual appointment. Token expiry/debug delivery are
operational settings; debug is development-only. The defaults and all environment
names appear in `.env.example` and [onboarding.md](onboarding.md).

## 24. Flow.pdf scope not implemented

Event management, attendance, service hours, achievement portfolios, rewards,
certificates and analytics/reporting remain future modules because the pasted task
explicitly excluded them. Frontend screens and dashboards were excluded by the user's
backend-only instruction. Actual email/notification delivery is deferred because no
provider/worker infrastructure exists; its transactional boundary/TODO is implemented.
Exact policy rules not specified as final remain settings. Live object-store
deployment validation remains an operational prerequisite.

## 25. Recommended next backend task

Implement the approved email/notification delivery worker against workflow_events:
idempotent delivery keyed by event UUID, scoped reviewer recipients, retry/backoff,
expired/replaced challenge suppression and successful-delivery marking. Confirm the
business defaults, then migrate/seed the application database and exercise the
private upload/consent flow against the deployed object store before production use.
After onboarding policy is settled, future activity APIs can consume the computed
eligibility service without duplicating its rules.
