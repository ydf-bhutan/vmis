# Documentation

Guides for building, operating and understanding VMIS. New contributors should start with the [repository overview](../README.md), then the [development guide](DEVELOPMENT_GUIDE.md). The code and the generated API reference take precedence if a guide disagrees with them.

## Product

| Guide | Covers |
| --- | --- |
| [Project context](PROJECT_CONTEXT.md) | Purpose, users and terminology |
| [Features](FEATURES.md) | Feature inventory with source locations |
| [Current status](PROJECT_STATUS.md) | What is implemented and known limits |
| [Business rules](BUSINESS_RULES.md) | Workflows, approvals and deletion rules |

## Engineering

| Guide | Covers |
| --- | --- |
| [Development](DEVELOPMENT_GUIDE.md) | Daily commands, extending features and debugging |
| [Architecture](ARCHITECTURE.md) | System design and request flows |
| [Codebase map](CODEBASE_MAP.md) | Where to find each feature and domain |
| [API conventions](API.md) | Contracts, errors and pagination |
| [Database](DATABASE.md) | Schema changes, migrations and seeding |
| [Schema reference](DATABASE_SCHEMA_REFERENCE.md) | Tables and columns |
| [Testing](TESTING.md) | Suites, prerequisites and safe environments |
| [Architecture decisions](../decisions/README.md) | Significant decisions and their reasons |

## Security and operations

| Guide | Covers |
| --- | --- |
| [Security](SECURITY.md) | Authentication, authorization and data protection |
| [Permissions](PERMISSIONS.md) | Permission catalog and role editor |
| [Permissions review plan](PERMISSIONS_REVIEW_PLAN.md) | Tracker for simplifying and testing permissions |
| [Audit logging](AUDIT_LOGGING.md) | Audit history, retention and recovery |
| [Audit coverage](AUDIT_COVERAGE_PLAN.md) | Audited events and verification by module |
| [Notifications release plan](NOTIFICATIONS_RELEASE_PLAN.md) | Tracker for notification, email and release work |
| [Deployment](DEPLOYMENT.md) | Vercel and Coolify deployment and operation |
| [Deployment files](../deploy/README.md) | Production environment template and images |
| [Linux server proposal](PRODUCTION_DEPLOYMENT_PLAN.md) | Proposed single-server hosting design |

## Feature guides

| Guide | Covers |
| --- | --- |
| [Portfolios](PORTFOLIOS.md) | Profiles and programme information |
| [Skills and achievements](SKILLS_AND_ACHIEVEMENTS.md) | Evidence submission and review |
| [Membership review](MEMBERSHIP_REVIEW.md) | Memberships and guardian consent |
| [Feedback](FEEDBACK.md) | Overall feedback |
| [Bhutan only plan](BHUTAN_ONLY_PLAN.md) | Removing other countries from the database, API and screens |
| [Stat cards plan](STAT_CARDS_PLAN.md) | Which pages show number cards, the rules and the steps |
| [Client features](../client/README.md#feature-guides) | Guides for frontend features |
| [Server domains](../server/docs/README.md) | Guides for backend domains |
| [API collection](../server/vmis-api-docs/README.md) | Runnable Bruno requests |

## Vimo assistant

| Guide | Covers |
| --- | --- |
| [Setup and scope](../client/features/assistant/README.md) | Configuration, tools and limits |
| [Knowledge Base for staff](KNOWLEDGE_BASE_STAFF_GUIDE.md) | One page on adding, checking and publishing documents |
| [Knowledge Base](KNOWLEDGE_BASE.md) | How it works, operation and recovery |
| [Knowledge Base plan](KNOWLEDGE_BASE_PLAN.md) | Research, decisions and measured results |
| [Better answers plan](KNOWLEDGE_BASE_ANSWERS_PLAN.md) | Why replies were messy or incomplete, the fixes and the measurements |
| [Document reading plan](KNOWLEDGE_BASE_READING_PLAN.md) | How other products read documents, and how VMIS reads any PDF layout |
| [Presentation guide](VIMO_PRESENTATION.md) | How Vimo works, for a general audience |
| [Latest evaluation (v4)](VIMO_EVALUATION_V4.md) | Current measured results |
| Earlier evaluations | [v1](VIMO_EVALUATION.md) · [v2, with metric definitions](VIMO_EVALUATION_V2.md) · [v3](VIMO_EVALUATION_V3.md) |

## Maintaining documentation

- Update the existing guide when a contract, workflow or setup step changes.
- Keep each fact in one guide and link to it from others.
- Record significant technical decisions in [decisions](../decisions/README.md).
- `AGENTS.md` files hold working conventions for contributors and coding agents. The `CLAUDE.md` files import them.
