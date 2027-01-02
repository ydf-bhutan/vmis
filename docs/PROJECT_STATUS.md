# Current implementation status

Source review: **4 November 2026**. This is an implementation map, not proof of deployment, passing tests or business acceptance. Check the relevant code before changes; do not infer live grants, configuration or applied migrations from source.

Overall feedback is implemented in source; see the [feedback guide](FEEDBACK.md). The merged migrations and deployment require verification.

Testimonials support owner withdrawal and retained deletion, administrative review,
and a public feed of eligible published stories; see the [workflow guide](../server/docs/testimonials.md). The merged migration graph was checked on disposable PostgreSQL; application deployment remains unverified.

| Area                              | Present in source                                                                                                                                  | Boundary / detail                                                                                                   |
| --------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------- |
| Accounts and authorization        | Authentication, session refresh/logout, invitations/recovery, verification, account administration, roles and permissions                          | Backend scope/ownership/state checks remain authoritative; [security](SECURITY.md)                                  |
| Onboarding and appointments       | Volunteer/coordinator registration, affiliations, guardian consent, proposals and assignments                                                      | Runtime policy and reviewer routing; [membership review](MEMBERSHIP_REVIEW.md)                                      |
| Private profiles and portfolios   | Shared volunteer/coordinator programme profile, owner editing and separate account security settings                                               | Not a public CV or verified-hour ledger; [portfolios](PORTFOLIOS.md)                                                |
| Skills and achievements           | Evidence submissions, configurable categories/limits, review policies, revisions and profile projections                                           | Submitted evidence is distinct from automatic programme award issuance; [feature guide](SKILLS_AND_ACHIEVEMENTS.md) |
| Events                            | Authoring/approval, calendar, audience-scoped registration, roster/bulk attendance, QR check-in/out, attendance review, feedback and event reports | [Current event contract](../server/docs/events-api.md)                                                              |
| Event certificates and exports    | Versioned certificate designs, participation certificate HTML/PDF and report DOCX export                                                           | Chromium runtime requirement; [deployment](DEPLOYMENT.md#event-document-exports)                                    |
| Catalogs, geography and resources | Separate reference/framework catalogs, location hierarchy, aggregate network endpoints, private/public Resource Library                            | Public resources require explicit public visibility and Active status                                               |
| Private files                     | Staging uploads, integrity checks, promotion, scoped downloads and cleanup                                                                         | Production requires ClamAV scanning; provider availability unverified                                              |
| Notifications and email           | SQL-backed messages/jobs, inbox/preferences, SSE, Celery and SMTP integration, grouped review, decision and reminder emails, account security notices, delivery alerts, and an admin page with a test email and failed emails                                                                      | Queued/SMTP accepted does not mean delivered; launch checks are open in the [release plan](NOTIFICATIONS_RELEASE_PLAN.md); [notification guide](../server/docs/notifications.md)                 |
| Audit                             | Worker-backed audit history across all modules, search/detail, permissioned CSV export and retention | Worker-only database grants are opt-in and unverified in production; [audit guide](AUDIT_LOGGING.md) |
| Role-based reports                 | Role-specific dashboards, scoped event-report workflow, attendance insights, search/pagination and PDF/Excel/CSV export                            | No approved periodic schedule or deadline model; [reports guide](../server/docs/reports.md)                         |
| Public site                       | Marketing content, reviewed public coordinator directory and connected network/resource surfaces                                                   | Public profiles require approval and a live coordinator appointment                                                |
| Vimo                              | Private PostgreSQL chat history, per-conversation context with rolling summaries, streamed replies, reviewed platform guidance, personal assistance, event coordination, reporting and owner-confirmed changes | Requires migration `20261218_0171`. Volunteer selection stays on the shortlist pages. Langfuse development tracing is opt-in. [Setup and scope](../client/features/assistant/README.md) |
| Knowledge Base | Administrators upload PDF, Word, Markdown and text files or write articles, check and correct what was read, and publish. They also edit the platform guides. Vimo answers from the published text with its source, or says it could not find the answer | Requires migration `20270101_0184` and the `knowledge-worker` service. Measured only with a small local model; the production AI model, the deployed container and real object storage were not tested. English only. [Guide](KNOWLEDGE_BASE.md) |
| Number cards | Review pages, events, reports, people and the Knowledge Base show up to four numbers that match the filters of their list | [Rules and pages](STAT_CARDS_PLAN.md) |
| CI                                | Client pnpm checks/build, browser tests, and every backend test folder with PostgreSQL and Redis                                                                     | Workflow definitions exist; no hosted CI run was verified in this review                                            |

## Remaining boundaries

Public CV/portfolio publication, broader programme analytics and a GYA application/evaluation module are not established by the current domains. Dashboard/backup placeholders do not establish implemented workflows. See [feature navigation](FEATURES.md) for source links.

Production deployment, real provider delivery, current database revision and acceptance are unverified. Consent/eligibility, retention and future programme policies require approved requirements. Inspect scope, age/date, email-change and audit behavior in the relevant implementation rather than treating older assessment findings as current bugs.

## Verification

This refresh inspected source paths, relevant routers/services, CI definitions and documentation. No application tests/builds, database operations, provider calls or production checks ran. Dated test reports retain their original evidence only; use [testing](TESTING.md) for current execution instructions.

Event-work integration adds attendance-backed service-hour credits, automatic
hour-threshold badges, volunteer progress, and staged event changes. Eligible
event certificates require administrator approval, and badge rules can enable
automatic certificates for newly earned volunteer badges. The reconciliation
worker uses the organization signing key and the configured PDF runtime. See
[certificate signing](../server/docs/certificate-signing.md) and the database guide.
