# VMIS backend conventions

Follow [root instructions](../AGENTS.md). Inspect the relevant domain before editing; catalogs remain split packages and `resources` is the Resource Library.

## Architecture

- Entry point `app/main.py`; settings `app/core/config.py`; sessions `app/db/session.py`.
- Routers validate HTTP/inject dependencies; services enforce rules/atomic writes; repositories query. Preserve existing small-module and catalog-factory patterns. Keep storage/SMTP out of repositories.
- `get_db()` does not auto-commit. Use domain transaction helpers, rollback on failure and preserve lock ordering. Onboarding uses `app/modules/onboarding/services/common.py` for transactional history/audit/workflow writes.
- Use shared success/pagination envelopes in `app/shared/responses.py`, FastAPI `detail` errors, intentional 204 deletes and cursor-based inbox lists. Bound pages, escape search, allowlist sorts and use deterministic ties. Never execute model-generated SQL.

## Authorization and persistence

- Reuse `get_current_user`, `require_permission` and current `WorkflowActor` helpers. Enforce permissions plus record scope, not role names or seed defaults.
- Scoped coordinators need active roles and live assignments; legacy COORDINATOR grants differ. General volunteer and managed-user area scopes are distinct: inspect their helpers.
- Owners cannot choose reviewer/status/role fields. Preserve transitions/reasons. Organization proposal approval does not appoint a coordinator; coordinator approval grants role/assignment atomically.
- User deletion retains records and invalidates credentials; preserve self/ADMIN/active-assignment restrictions. Geography deletion checks foreign-key dependencies rather than cascading history.
- Compute eligibility from current records/settings. Confirm age/business-date and consent/affiliation policy before changing rules.
- Register new models in `app/db/models.py` and Alembic metadata in `alembic/env.py` as required. Inspect the revision graph; preserve applied forks/merges and `legacy_*` archives. Only `alembic heads`/`history` are target-free inspections; other commands require database-guide precautions.

## Files and delivery

- Reuse `FileService` and provider-neutral storage. Owning domains commit promotion and authorize exact attachments. Preserve private staging/final identity, size/MIME/checksum and multipart checks. Production storage requires ClamAV. Legacy files without a clean verdict must pass a scan before authorized reads.
- PostgreSQL holds durable outbox/message/job state; Redis carries hints/task identifiers. Preserve leases, idempotency, quotas and current-state checks. Do not hold transactions/locks during SMTP; queued is not sent, and SMTP acceptance is not inbox delivery or exactly-once delivery.
- Production uses `NOTIFICATIONS_WORKER_IN_APP=false` and separately supervised workers/Beat. Run commands from `server/` for correct settings resolution.

## Commands and checks (server/)

Use `uv sync --locked`, `uv run ruff check app alembic tests`, `uv run ruff format --check app alembic tests`, and `uv run mypy app` as appropriate.

Tests: `uv run pytest tests/unit` for network-blocked units; `uv run pytest tests/integration -m "not database"` for mocked-persistence HTTP checks. Read [test conventions](tests/README.md) and [testing](../docs/TESTING.md) for scoped fixtures, disposable migrated `TEST_DATABASE_URL`, independent-session concurrency and opt-in providers. Never run migration round trips on application data. See [database](../docs/DATABASE.md) and [deployment](../docs/DEPLOYMENT.md) for target/runtime requirements.
