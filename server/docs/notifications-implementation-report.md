# Notifications implementation and validation

Implemented shared transactional messages, per-account receipts and preferences,
own-inbox APIs with cursor pagination, authorized sending/statistics, authenticated
SSE hints, Celery delivery/reconciliation and local persistent Docker Redis.
Callers choose email, in-app, or both, with optional separate email copy.

Existing invitations, recovery, verification and workflow email callers retain
their interfaces and specialized validation. Notifications owns orchestration;
the email package remains the compatible SMTP/job adapter. Branded HTML and
plain-text templates escape supplied content. Broker messages contain IDs and
publication tokens rather than message bodies or private account tokens.

Database migration 0021 adds notification tables and publication/fanout state.
Migration 0022 adds retention indexes. Both were applied to the local development
database after disposable-database checks; all six existing email jobs and their
statuses were preserved. No application credentials were changed.

Validation completed:

- 78 backend checks across notification payloads/APIs, transactions, preferences,
  retention, paged workflow delivery, leases, quotas, SMTP and existing account flows.
- Mypy passed for 20 notification/Celery source files; focused Ruff passed.
- Disposable migration downgrade 0022 to 0020 and upgrade to 0022 preserved legacy
  PENDING and SENT fixtures. Production history is protected from accidental downgrade.
- Real Docker Redis, Celery, PostgreSQL and HTTP produced five captured emails and
  three initial inbox updates, deduplicated repeated requests, and preserved the
  account recovery, verification and workflow templates.
- Authenticated SSE received live Redis hints. Starting only the development API
  started a managed Celery child and automatically delivered an inbox signal.
- Frontend typecheck, focused ESLint and production build passed. Fifteen browser
  checks covered 320/768/1440 layouts, bell/preferences, pagination, read/dismiss,
  safe text, failure recovery and empty state.

Email validation used synthetic recipients and a capture transport/local TLS SMTP;
no real email was sent. Production throughput, provider inbox placement and Linux
deployment were not benchmarked. Windows solo workers are a local development
convenience; production uses separately supervised Linux workers and one Beat.

See [setup and reuse](notifications.md), [API contracts](../vmis-api-docs/notifications/README.md)
and the [preimplementation plan](notification-migration-plan.md).
