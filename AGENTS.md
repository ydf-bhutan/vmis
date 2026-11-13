# VMIS coding-agent instructions

VMIS serves YDF / Young Volunteers in Action (Y-VIA). For implemented features and remaining boundaries, use [current status](docs/PROJECT_STATUS.md); code is authoritative.

## Read only what the task needs

- Frontend: [client instructions](client/AGENTS.md), relevant feature README and API consumer.
- Backend: [server instructions](server/AGENTS.md), relevant router/schema/service/repository/model.
- Find code: [codebase map](docs/CODEBASE_MAP.md). Product orientation: [project context](docs/PROJECT_CONTEXT.md).
- Permissions/deletion: [business rules](docs/BUSINESS_RULES.md), [security](docs/SECURITY.md). Schema: [database](docs/DATABASE.md).
- Setup, API, tests or deployment: choose the relevant guide in [docs/README.md](docs/README.md).

Do not preload the knowledge base, historical test reports, AI research, generated output, dependency trees or temporary tools. Read linked documents only as needed; do not copy entire files into context when a targeted search suffices.

## Work and safety

1. Check branch, `git status` and relevant diff; preserve unrelated work. Commit/push only when authorized.
2. Inspect executable code, follow scoped instructions and reuse the nearest domain pattern. Keep routes thin; do not create parallel transports, permission engines, upload services or queues.
3. Keep client types, API schemas, authorization and persistence aligned. Backend permissions, ownership, live assignment scope and state checks are mandatory; UI gates only control presentation.
4. Preserve transactions/locking, foreign keys, idempotency, audit/outbox and failure recovery. Validate authoritative data server-side.
5. Keep access tokens in memory and refresh cookies HttpOnly. Never log secrets, tokens, presigned URLs or private document content; avoid inspecting real `.env` values.
6. Keep database/storage tests isolated. Migrations, seeds and cleanup mutate data: follow the target guards in the database/testing guides. Never use `Base.metadata.create_all()` for setup or alter applied migration history.
7. Run relevant checks; review the final diff and report exactly what was verified. Update existing docs for material contract/architecture/workflow changes, not trivial edits. Decisions belong in [decisions/](decisions/README.md).

## Shared conventions

- Use **pnpm** in `client/`, **uv** in `server/`; respect lockfiles. Commands live in scoped instructions.
- Frontend UI must use standard shadcn/Base UI components; install missing components with `pnpm exec shadcn add <component>` from `client/`.
- User-facing copy must say **Organization / Institution** or **Organizations / Institutions**, including compound phrases. Keep normal sentence capitalization; do not rename internal/API/database identifiers.
- Preserve supplied assets, design tokens, responsive behavior and accessibility. Never invent metrics, records or verified achievements.
- Catalogs are separate backend domains; `app/modules/resources` is the Resource Library. Transfer only task-specific paths from older branches, never replace newer code wholesale.
