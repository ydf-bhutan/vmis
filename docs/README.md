# Documentation index

Read only the guide relevant to the task. [Current implementation status](PROJECT_STATUS.md) distinguishes source functionality from planned work and unverified deployment.

| Task                              | Start here                                                                                                                                               |
| --------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Product orientation               | [Project context](PROJECT_CONTEXT.md)                                                                                                                    |
| Find a feature or entry point     | [Codebase map](CODEBASE_MAP.md), [feature navigation](FEATURES.md)                                                                                       |
| Frontend / backend edits          | [Client instructions](../client/AGENTS.md) / [server instructions](../server/AGENTS.md), then the nearest feature README/domain                          |
| Architecture                      | [Architecture](ARCHITECTURE.md)                                                                                                                          |
| Permissions, review or deletion   | [Business rules](BUSINESS_RULES.md), [security](SECURITY.md), [permission model](PERMISSIONS.md)                                                         |
| Audit logging and retention        | [Audit history and operations](AUDIT_LOGGING.md), [module rollout tracker](AUDIT_COVERAGE_PLAN.md)                                                       |
| Accounts, profiles and portfolios | [Portfolio boundaries](PORTFOLIOS.md)                                                                                                                    |
| Memberships and guardian evidence | [Membership review](MEMBERSHIP_REVIEW.md)                                                                                                                |
| Skills and achievements           | [Evidence/review guide](SKILLS_AND_ACHIEVEMENTS.md)                                                                                                      |
| Setup / debugging                 | [Development](DEVELOPMENT_GUIDE.md), [client](../client/README.md), [server](../server/README.md)                                                        |
| Schema / migrations               | [Database](DATABASE.md)                                                                                                                                  |
| API contracts                     | [API conventions](API.md), relevant domain guide and [runnable collection](../server/vmis-api-docs/README.md); mounted routers/OpenAPI are authoritative |
| Tests                             | [Testing](TESTING.md), scoped test READMEs                                                                                                               |
| Deployment / workers / exports    | [Deployment](DEPLOYMENT.md)                                                                                                                              |
| New architectural decision        | [Decision records](../decisions/README.md)                                                                                                               |
| AI planning only                  | [Dated research summary](../VMIS_AI_FEATURE_RESEARCH_AND_RECOMMENDATIONS.md)                                                                             |

Domain guides in [server/docs](../server/docs) explain setup and invariants; frontend feature READMEs explain their consumers. Use focused searches rather than loading the directory. Test reports are historical evidence, not execution instructions or current pass/fail status.

Root/scoped `AGENTS.md` files hold working rules. Adjacent `CLAUDE.md` files import them with `@AGENTS.md`; ordinary documentation links do not expand the whole knowledge base. Keep architectural/contract details in their existing guides and avoid duplicate status histories or completed implementation reports.
