# Project status snapshot

## Overall feedback update - 4 November 2026

Dynamic product-level feedback is implemented independently of event feedback.
The source includes authenticated submissions, owner-isolated history,
immutable form versions, Unicode-aware written-answer validation, transactional
spam throttling, administrator analytics and exports, settings publication,
permission coverage, integration tests and migrations through `20261104_0087`.
The new security migration has not yet been applied to or validated against a
deployed database. See the [overall feedback guide](FEEDBACK.md).

## Development integration update - 2 November 2026

Local development combines the current fix-issues base, selected Home/About Us updates, and the updated event feature. Event calendar/report pages, roster detail and bulk attendance, attendance review, configurable feedback, private event banners, versioned certificate design and participation certificate PDF rendering are implemented. Events use the shared user/profile/catalog/file models. Revisions `0070`-`0082` append the event schema without overwriting portfolio migrations. Automated database, API, frontend and build results are reported with the integration change; older assessment statements above remain historical. Verified service-hour accounting and programme award issuance remain separate planned features.

**1 November 2026 implementation update:** Organization membership decisions now retain rejection/revision reasons and history, expose request-scoped applicant/guardian review, and support versioned resubmission. Admin runtime settings control coordinator/admin routing and membership/consent requirements. See [workflow, migration and validation boundaries](MEMBERSHIP_REVIEW.md). Source migration `20261101_0061` was validated on a disposable database; this is not evidence of application migration or live delivery.

**30 October 2026 implementation update:** Private shared volunteer/coordinator portfolios, a combined owner profile/portfolio with separate sign-in/security settings, narrow account administration contracts, portfolio-based onboarding and migration `0054` are implemented. See [current scope and validation](PORTFOLIOS.md). This does not implement a public CV, achievements, service-hour ledger or award issuance; the dated assessment below remains historical.

**Assessment:** 10 October 2026, Asia/Thimphu. **Development base:** `b6f8316a57afe42aa52b0bdd420533bbd10217d7`. The Events commit `2aa57e8` is staged without a new commit on `integrate-events`; it is not yet part of `development`. Reassess after material code changes; this file is not a live status dashboard.

## Meaning of status

Implemented below means identifiable backend/client integration and relevant contract/test code are present. It does not mean all tests were run in this review, deployment succeeded or business acceptance was obtained. Partial means an identifiable missing implementation boundary; prototype means mock/scripted behaviour; planned means supported by proposal/documentation without operational implementation; unknown means no sufficient evidence. No subsystem was confidently classified as deprecated, although some roles/helpers are explicitly legacy.

| Area                                                                                     | Classification                                     | Evidence / boundary                                                                                                |
| ---------------------------------------------------------------------------------------- | -------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------ |
| Auth, accounts, role/permission management                                               | Implemented in source                              | Auth/users/RBAC routes, client consumers; auth/account/role/permission tests exist                                 |
| Volunteer/applicant registration, email verification, profiles, affiliations and consent | Implemented in source                              | Registration UI and owner APIs, policies/status calculation; registration/onboarding integration/concurrency tests |
| Canonical organizations, proposals, coordinator applications/assignments                 | Implemented in source                              | Domain services/locking/actions/outbox plus review UI; scope/policy tests                                          |
| Geography and reference/framework catalogs                                               | Implemented in source                              | Models/migrations/routes and real API consumers; catalog/geography test families                                   |
| Event authoring, registration, attendance and event reports                             | Implemented in staged integration                  | Event management, audience-scoped volunteer sign-up, persisted attendance, post-completion reports and private evidence; migrations `20261014_0037`–`0038` |
| Own avatar and recognition artwork                                                       | Implemented in source                              | Files purpose validators + domain FKs/routes/client consumers; avatar/badge tests                                  |
| Recognition/award feature                                                                | Partially implemented                              | Configuration exists; automatic issuance, user award records, hours computation and certificates do not            |
| Storage/upload/download                                                                  | Implemented integration; live availability unknown | S3 adapter/private lifecycle and stub/integration tests; provider not contacted in this review                     |
| Notifications/email                                                                      | Implemented integration; live delivery unknown     | Durable SQL/Celery/SSE/SMTP paths/tests; broker/worker/mailbox not verified here                                   |
| Audit                                                                                    | Partially implemented coverage                     | Real audit model/service/UI; some older administrative mutations lack consistent audit                             |
| Dashboard overview/portfolio/backups                                                    | Prototype/scaffolding                              | Overview placeholder and several `href="#"` menu items; portfolio and backup domains remain absent                 |
| Public national/district statistics                                                      | Prototype/demo                                     | Explicit map mock numbers, local GeoJSON; no programme statistics API                                              |
| Vimo                                                                                     | Prototype/demo                                     | Local timers/sample records/metadata-only attachments; no AI service or actual tool execution                      |
| Verified hours, portfolios, issued recognition and programme reporting                | Planned                                            | Event reports exist; verified-hour accounting, portfolio/recognition issuance and broader programme reporting are absent               |
| GYA platform                                                                             | Unknown / not found in this repository             | No application/evaluation module or programme-specific schema identified                                           |
| Production deployment, operator configuration and acceptance                             | Unknown                                            | Only local Redis compose; no running production environment or complete app deployment verified                    |
| Backend CI                                                                               | Not implemented                                    | Workflow file is empty                                                                                             |
| Client CI                                                                                | Partially configured / inconsistent                | npm/package-lock assumptions and `develop` trigger conflict with pnpm/current `development` convention             |

Detailed source navigation: [FEATURES.md](FEATURES.md), [CODEBASE_MAP.md](CODEBASE_MAP.md). Test inventory: [TESTING.md](TESTING.md).

## Confirmed discrepancies and investigation items

| ID    | Finding                                                                                                                                                     | Evidence / disposition                                                                                                                                                              |
| ----- | ----------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| DOC-1 | Root/client READMEs described an earlier auth-only/unconnected dashboard                                                                                    | Updated in this pass using current consumers/modules                                                                                                                                |
| DOC-2 | Server README formerly referred to an obsolete consolidated resources package, unimplemented verification/avatar and standalone worker runtime              | Updated; the new `resources` package is specifically the managed Resource Library, while catalogs remain split domains                                                              |
| DOC-3 | Storage guide mixes historical initial-module boundaries with later avatar/SVG/audit/queue integrations                                                     | Added current-reading note and preserved useful historical lifecycle detail                                                                                                         |
| DOC-4 | Account README linked outside repository                                                                                                                    | Relative API link corrected                                                                                                                                                         |
| DOC-5 | Older implementation reports/research refer to older module layout or prior test failures                                                                   | Kept as dated history; do not use as current pass/fail proof                                                                                                                        |
| DOC-6 | Server README claimed direct SMTP rollback, fully random invitation tokens, required last name, a nonexistent startup message and available Postman exports | Corrected to current durable enqueue/HMAC token/DTO/lifespan behaviour; collection, onboarding and storage guides now identify absent historical exports and current Bruno requests |
| ENG-1 | Client CI lockfile/package-manager and branch trigger drift; server workflow empty                                                                          | Source-confirmed; no workflow changes authorized in this docs task                                                                                                                  |
| ENG-2 | Older private query families lack consistent account keys; logout removes only users family                                                                 | Source-confirmed difference; possible cross-account stale cache exposure needs focused validation, not an asserted live exploit                                                     |
| ENG-3 | Scoped directory and managed-user district scope differ, including future-end handling                                                                      | Source-confirmed; document before consolidating rules                                                                                                                               |
| ENG-4 | Frontend volunteer age bound differs from public account DTO; UTC and business-day checks coexist                                                           | Source-confirmed; approved programme rule needs clarification                                                                                                                       |
| ENG-5 | Managed email update does not explicitly reset verification/credential state                                                                                | Source-visible observation requiring intended-rule tests/investigation                                                                                                              |
| ENG-6 | Audit coverage and security headers are not universal; shared global rate limiter absent                                                                    | Preserve truthful bounds; assess per intended deployment risk                                                                                                                       |
| ENG-7 | Malware scanning is NOT_CONFIGURED; health readiness omits Redis/Celery/SMTP                                                                                | Implemented extension/readiness limits, not proof integrations are healthy                                                                                                          |
| ENG-8 | Historical merge-validation harness expects revision 0012                                                                                                   | Not turnkey at current 0025 source head; inspect before use                                                                                                                         |
| ENG-9 | Some UI columns deliberately show unavailable/fixed projection values                                                                                       | Check DTO before inventing activation/user-role/school/audit fields                                                                                                                 |

No meaningful frontend TODO/FIXME markers were found during the targeted scan; that is not evidence that the product is complete. Old hydration/build errors recorded in prior reports are not confirmed current bugs. A dev server can need restart after branch changes; verify route definitions/runtime before blaming missing code.

## Validation boundaries for this assessment

Performed: source/config/docs review; read-only subsystem analyses; AST model/migration/test inventories; authoritative agent-loading guidance and local CLI version checks; generated guidance/link/import/format/source-preservation checks recorded in the final task report.

Not performed: application build/test suites, live database/OpenAPI calls, migrations/seeders, SMTP/broker/storage tests, production access, intrusive security tests or business acceptance. Existing dated reports and test functions show expectations/evidence locations, not fresh execution success.

Known migration head is a source graph fact; applied DB revision is unknown. Config defaults are not actual `.env` values. Keep these distinctions when updating this snapshot.

## Next priorities supported by evidence

1. Validate and reconcile CI package manager/branch settings and implement backend CI under a separate authorized task.
2. Establish reproducible disposable DB/browser harness setup and document portability requirements.
3. Resolve owner-approved scope, age/date, email-change and retention rules before broad refactors.
4. Deliver event registration, attendance, ledger and portfolio foundations before representing Vimo as a real agent.
5. Keep this snapshot, contracts and focused module docs aligned with material changes; avoid arbitrary deadlines.


## Skills and achievements (2 November 2026)

Evidence-backed catalog skills and categorized achievements now have owner submissions, coordinator/admin review, revisions/rejection/withdrawal, retained history and profile views with explicit verification labels. Coordinator owners require national review. Category limits are administrator-managed. Deployment requires migration `20261102_0064`; see [workflow and verification details](SKILLS_AND_ACHIEVEMENTS.md). Issued programme awards and automatic recognition remain separate from submitted certificates.


Administrator-controlled skills and achievement verification settings are implemented in migration `20261102_0065`: independent requirements, scoped reviewer routing, policy snapshots, publication without review and optimistic concurrent saves. See [verification policies](SKILLS_AND_ACHIEVEMENTS.md#administrator-verification-settings).
