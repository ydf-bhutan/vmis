# Backend instructions

Read [root instructions](../AGENTS.md) and the relevant domain before editing. This checkout uses split catalog packages such as `event_types`, `skills`, `qualifications`, `sdgs` and `badge_rules`. `app/modules/resources` is specifically the managed Resource Library; do not treat it as the obsolete consolidated catalog package described by old reports.

## Architecture and requests

- Entry point: `app/main.py`; Settings: `app/core/config.py`; async engine/session: `app/db/session.py`.
- Prefer domain `routers/`, `schemas/`, `services/`, `repositories/`, `models/`. Existing small modules sometimes aggregate these in `__init__.py`; preserve useful patterns.
- Routers validate HTTP contracts and inject actor/session/settings. Services enforce rules and atomic writes; repositories own queries. Do not place storage/SMTP calls in repositories.
- `get_db()` does not auto-commit. Follow the domain's transaction helper; rollback on failure, and preserve locking order and race handling.
- Onboarding writes use `app/modules/onboarding/services/common.py` and atomically record action history, audit and workflow events where implemented.
- Named-catalog and shared catalog factories coexist. Follow the corresponding family rather than inventing a third abstraction.
- Success envelopes and page pagination live in `app/shared/responses.py`. Errors are FastAPI `detail` responses. Preserve intentional 204/no-body deletes and cursor-based notification lists.
- Keep bounded paging, escaped search where used, allowlisted sorts and deterministic tie-breakers. Never execute model-generated SQL.

## Authorization and business rules

- Use `get_current_user`, `require_permission` or the domain's current `WorkflowActor` as appropriate.
- Check permissions and record scope, not just a role label. Seed defaults are not live grants; custom roles and multiple role relations exist.
- Scoped coordinator access needs the active scoped role and a live assignment; ending an assignment removes scope even if the role remains. The legacy COORDINATOR role has different grants; do not apply scoped-role assumptions to every coordinator-labelled account.
- General volunteer scope and managed-user area scope are different implementations. Read their helpers before changing either.
- Owner workflows cannot select arbitrary roles or reviewer/status fields. Preserve valid transitions and required review reasons.
- Organization proposal approval does not appoint a coordinator; coordinator approval atomically grants the appropriate role and assignment.
- User deletion is retained soft deletion with credential invalidation, not erasure. Preserve self/ADMIN/active-assignment restrictions and confirmation requirements.
- Geography deletion checks registered foreign-key dependencies; do not cascade away another domain's history.
- Eligibility is computed from current records/settings. Do not hardcode provisional consent/affiliation policy as an approved YDF rule.
- Keep birthday/timezone semantics explicit; see the documented UTC-versus-business-date discrepancy before changing age validation.

## Database and files

- Add a model to `app/db/models.py` and Alembic metadata imports in `alembic/env.py` when required.
- Inspect the migration graph before generating a revision. Preserve the historical fork/merge and `legacy_*` archives; do not flatten/rewrite applied history.
- `uv run alembic heads` / `history` inspect revision definitions. `current`, `check`, `upgrade`, seeders and verification harnesses need the correct configured target.
- Never run migration downgrade/round trips on an application database. Follow [database guide](../docs/DATABASE.md).
- Use `FileService` and the provider-neutral object-storage integration. The caller commits file promotion with the owning domain record.
- Domain downloads authorize the exact attachment. READY means verified under current policies, not authenticated certificate content or malware-free bytes.
- Malware scanning currently returns `NOT_CONFIGURED`. Maintain private staging/final identity, size/MIME/checksum and multipart checks.
- Do not log tokens, credentials, presigned URLs, guardian data or document contents.

## Notifications and configuration

- Persist outbox/message/job state in PostgreSQL; Redis carries hints and task identifiers, not authoritative programme records or private token bodies.
- Do not hold transactions/row locks while awaiting SMTP. Preserve leases, idempotency fingerprints, quotas and current-state rechecks.
- Queued is not sent, and SMTP acceptance is not guaranteed inbox delivery or exactly-once email.
- Development can use the notification worker supervisor. Production requires `NOTIFICATIONS_WORKER_IN_APP=false` and separately supervised workers/Beat.
- Run from `server/` so Settings resolves the expected working directory. Do not print actual `.env` values.

## Checks

```sh
uv sync --locked
uv run ruff check app alembic tests
uv run ruff format --check app alembic tests
uv run mypy app
```

Tests use `tests/unit/<domain>/` and `tests/integration/<domain>/`; support, concurrency, migration, contract and provider conventions are in [tests/README.md](tests/README.md). Use `uv run pytest tests/unit` for the network-blocked unit suite across domains. Root conftest replaces inherited application settings and disables dotenv loading. DB tests require a guarded local disposable `TEST_DATABASE_URL` and migrations. Mixed suites have been split; reusable fixtures/fakes live in `tests/support/` and are registered through scoped conftests. HTTP smoke tests with mocked persistence can run with `pytest tests/integration -m "not database"`; actual DB races require independent sessions. Provider tests include local SMTP and opt-in storage. See [testing guide](../docs/TESTING.md).

No new service, migration, seed or storage operation is necessary for a documentation-only task. Report unexecuted runtime checks honestly.

## Read next

[Architecture](../docs/ARCHITECTURE.md) · [Business rules](../docs/BUSINESS_RULES.md) · [API](../docs/API.md) · [Security](../docs/SECURITY.md) · [Database](../docs/DATABASE.md) · [Status](../docs/PROJECT_STATUS.md).
