# VMIS knowledge base

This is the navigation layer for developers and coding agents. The application was assessed on **10 October 2026**, at source revision **3581dd7**. Detailed status is a dated snapshot; current code, configuration, migrations and tests must be checked before changing behaviour.

## Choose a reading path

Accounts, private portfolios and the current onboarding boundary: [portfolio guide](PORTFOLIOS.md).

Organization join decisions, guardian evidence and runtime admin routing: [membership review](MEMBERSHIP_REVIEW.md).

| Task                                  | Read first                                   | Then inspect                                                                    |
| ------------------------------------- | -------------------------------------------- | ------------------------------------------------------------------------------- |
| First session / product understanding | [Project context](PROJECT_CONTEXT.md)        | [Feature inventory](FEATURES.md), [status](PROJECT_STATUS.md)                   |
| Find code                             | [Codebase map](CODEBASE_MAP.md)              | The nearest feature/domain and its existing README                              |
| Frontend feature                      | [client instructions](../client/AGENTS.md)   | [Architecture](ARCHITECTURE.md), actual API consumer and shared UI              |
| Backend feature                       | [server instructions](../server/AGENTS.md)   | [API](API.md), [business rules](BUSINESS_RULES.md), domain tests                |
| Authentication / permission change    | [Security](SECURITY.md)                      | [Permission model](PERMISSIONS.md), actor/scope helpers, integration/concurrency tests             |
| Schema / migration                    | [Database](DATABASE.md)                      | Model registry, Alembic graph and actual constraints                            |
| Setup / debugging                     | [Development guide](DEVELOPMENT_GUIDE.md)    | Existing [client](../client/README.md) and [server](../server/README.md) guides |
| Tests                                 | [Testing](TESTING.md)                        | Fixture guards and the selected test/script implementation                      |
| Deployment / workers                  | [Deployment](DEPLOYMENT.md)                  | Settings, notification runtime, private storage policies                        |
| New architectural decision            | [Decision record guide](decisions/README.md) | Evidence, alternatives and approval status                                      |

Do not read every document for a small change. [Root AGENTS.md](../AGENTS.md) contains shared working rules; scoped instructions add relevant constraints.

## Existing detailed references

- [Verified skills and achievements](SKILLS_AND_ACHIEVEMENTS.md): evidence submissions, scope, category limits and profile visibility.

- [Certificate, PDF, and QR tool report](TOOL_REPORT.md).
- Backend: [onboarding](../server/docs/onboarding.md), [registration relationships](../server/docs/registration-catalogs.md), [private storage](../server/docs/storage.md), [notifications](../server/docs/notifications.md), [email](../server/docs/email.md), [locations](../server/docs/locations.md), [user deletion](../server/docs/user-deletion.md), [framework catalogs](../server/docs/gnh-sdg-api.md).
- Frontend: [management](../client/features/management/README.md), [locations](../client/features/locations/README.md), [account](../client/features/account/README.md), [notifications](../client/features/notifications/README.md), [catalogs](../client/features/catalog-management/README.md), [badge rules](../client/features/badges/README.md), [Vimo](../client/features/assistant/README.md).
- API requests: [collection guide](../server/vmis-api-docs/README.md), [admin API](../server/vmis-api-docs/ADMIN_API.md). Running FastAPI exposes `/docs`, `/redoc`, `/openapi.json`.
- [AI feature research](../VMIS_AI_FEATURE_RESEARCH_AND_RECOMMENDATIONS.md) is a dated design/research proposal. It is not evidence of an implemented agent, and its historical module references must be checked against this checkout.

## Evidence and maintenance

Use code/configuration for implemented behaviour, tests for expected assertions, migrations for schema, and authoritative requirements for intended behaviour. Document discrepancies rather than silently replacing a requirement with an implementation accident. Dated implementation reports retain their original validation claims; this review does not rerun them.

Change the relevant guide when a meaningful contract, workflow, schema, setup or status changes. Record date/revision on status assessments. Avoid duplicating entire endpoint catalogs or source files.

## Agent compatibility

Codex discovers instruction files from repository root to its working directory; root instructions explicitly direct agents to read scoped files before subsystem edits. Claude bridges at root, `client/` and `server/` each import the adjacent `AGENTS.md` with `@AGENTS.md`. They do not import one another, and AGENTS files link to documentation rather than expanding all of it automatically.

Detected locally during this review: **codex-cli 0.145.0**, **Claude Code 2.1.207**. Claude's [version-specific compatibility guidance](https://code.claude.com/docs/en/memory#when-agentsmd-support-is-unavailable) places direct AGENTS support at v2.1.277 and later, so this installation needs the CLAUDE imports. No model session was launched to test instruction loading. Validate it in a future Claude session with `/context`; ask Codex to list the instruction sources it loaded.

The structure was checked against [official Codex discovery guidance](https://learn.chatgpt.com/docs/agent-configuration/agents-md) and [Claude's shared-file import guidance](https://code.claude.com/docs/en/memory#share-one-file-with-other-coding-tools). Windows uses text imports, not symlinks. Keep essential instructions short; linked documents are read as relevant, not presumed automatically loaded.
