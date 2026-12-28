# VMIS architecture decisions

## Audit event delivery

**Accepted.** Stage audit evidence in PostgreSQL in the same transaction as the successful business change. Snapshot the event before a source record can change or disappear. Run final insertion and retention in a dedicated Celery worker. The worker inserts by event ID and consumes the outbox row in one transaction. Existing Celery Beat and Redis supply wake-up signals.

This preserves evidence through broker outages, process restarts and rollbacks. Dashboard visibility follows worker processing, so backlog age and failures need monitoring. Keep a temporary compatibility writer for domains awaiting migration. Apply worker-only database grants once those producers have moved.

See the [rollout tracker](../docs/AUDIT_COVERAGE_PLAN.md) and [deployment and recovery steps](../docs/AUDIT_LOGGING.md#data-and-operations).
