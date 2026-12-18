# Project context

## Identity and purpose

VMIS is a web application for the **Bhutan Youth Development Fund (YDF)** and **Young Volunteers in Action (Y-VIA)**. It aims to replace fragmented registration, programme records and coordinator administration with a secure shared system. Volunteers should eventually discover opportunities, record verified participation and develop credible service portfolios; coordinators and administrators need scoped review, monitoring and reporting.

The current repository is VMIS, not an implemented Golden Youth Award/GYA platform. No GYA application/evaluation domain is identified in this checkout.

Evidence: [root overview](../README.md), [application entry point](../server/app/main.py), [model registry](../server/app/db/models.py), [frontend route tree](../client/app), and the dated [AI research](../VMIS_AI_FEATURE_RESEARCH_AND_RECOMMENDATIONS.md). The latter summarizes the supplied CA2 proposal; treat its roadmap as intended behaviour, not code already delivered.

## Users and terminology

| Term                     | Meaning in current code                                                                                         |
| ------------------------ | --------------------------------------------------------------------------------------------------------------- |
| Account / user           | One identity, possibly with multiple role relationships; status and deleted state affect access                 |
| Applicant                | Authenticated account awaiting coordinator appointment; does not obtain a coordinator role merely by signing up |
| Volunteer                | Account with active VOLUNTEER role plus profile, affiliation and consent records where required                 |
| Cluster coordinator      | Scoped coordinator for an active canonical organization; code uses CLUSTER_COORDINATOR                          |
| Dzongkhag coordinator    | Scoped coordinator for an assigned active Bhutan district; administrative-area assignments supply authority     |
| Administrator            | Seeded ADMIN permissions enable administration; actual effective permissions remain database-derived            |
| Canonical organization   | Approved organization, distinct from a pending organization proposal                                            |
| Affiliation / membership | Historical user-to-organization relationship; primary ACTIVE affiliation affects eligibility                    |
| Consent                  | Private guardian submission with human review status; not a generic AI-processing authorization                 |
| Location                 | Generic country/type/parent hierarchy; Bhutan config uses DZONGKHAG, GEWOG, CHIWOG                              |
| Verified file            | Bytes/metadata validated under a Files policy; not proof that a certificate's issuer/content is authentic       |
| Recognition rule         | Configuration of recipients, thresholds, methods and dates; not an issued badge or an award engine              |
| Vimo                     | Configurable general-chat assistant; VMIS record access and agent tools are not yet implemented                |

For actual grant/scope distinctions and provisional settings, read [business rules](BUSINESS_RULES.md).

## Current operational journeys

1. **Volunteer onboarding:** create or use an account, authenticate, verify email, complete personal and volunteer details, establish affiliation, submit required consent, then inspect computed eligibility. The multi-step frontend coordinates separate APIs and private uploads.
2. **Organization onboarding:** propose an organization, review with reasons, revise/resubmit or cancel; approval creates or explicitly resolves a canonical organization.
3. **Coordinator appointment:** apply against an organization/proposal or active Bhutan Dzongkhag; authorized approval creates an assignment and grants the matching role in one transaction. Organization approval alone does not appoint anyone.
4. **Administration:** manage accounts, roles/permissions, organizations, reference catalogs, geography, pending memberships/consents, assignments and audit access.
5. **Private documents:** create a typed upload session, upload to signed staging storage, verify/complete, attach/promote through an owning domain, and request a scoped download URL.
6. **Communication:** commit workflow/outbox or message state, dispatch durable jobs, deliver in-app receipts and configured email, and reconcile inbox state using REST plus SSE hints.

The actors, preconditions, transitions, failure cases and invariants are described in [BUSINESS_RULES.md](BUSINESS_RULES.md); source entry points are in [CODEBASE_MAP.md](CODEBASE_MAP.md).

## Programme journey and boundaries

Event authoring, impact alignment, draft publication approval, volunteer registration, QR/manual attendance and post-completion event reports are implemented in the current Events domain. Verified service-hour ledger, public achievement portfolios, recognition and broader programme reporting remain planned. Event-type/skill catalogs, eligibility calculation and recognition configuration do not implement those follow-on workflows.

## Boundaries and external dependencies

- Responsive web application, not a supplied native mobile application.
- Proposal scope excludes payments/financial processing, peer-to-peer social messaging, offline-first attendance synchronization and institutional identity/admissions integrations in the capstone phase.
- PostgreSQL is required for authenticated persisted workflows. Private S3-compatible storage, Redis/Celery and SMTP are configurable integrations with operator-managed availability.
- GovTech hosting is an intended stakeholder direction in the proposal; no complete production deployment or running environment was verified here.
- Public pages combine supplied marketing content with connected API surfaces. The Resources page exposes only explicitly public Active library records. Do not treat supplied/demo figures as live national programme statistics.
- Vimo uses a configured model provider for platform guidance, personal assistance (events, participation, service hours, certificates, notifications, announcements and resources), event coordination summaries and reporting. It can offer changes such as registering for an event or saving an announcement draft. Each change runs only when the user confirms it, with permissions checked again at that point. Volunteer selection stays on the shortlist pages.

## Product questions still requiring an owner

The current Settings defaults are provisional: consent policy, independent participation, membership verification, multiple coordinators, manual appointments and area review must be confirmed with YDF before production use. Future hours calculation, recognition issuance, retention/erasure, official report templates and AI data-processing decisions need approved requirements. Do not invent deadlines or use sample Vimo figures to answer them.

Private shared volunteer/coordinator portfolios and account/profile separation were implemented on 30 October 2026. See [the current portfolio guide](PORTFOLIOS.md) for scope, migrations and validation.
