# Announcements

The `app.modules.announcements` domain owns announcement content, status, normalized role/location/organization targets, and attachment references. Routes are mounted at `/api/v1/announcements`; the runnable request catalog and complete field/error contracts are in [`vmis-api-docs/announcements`](../vmis-api-docs/announcements/README.md).

Audience categories use intersection semantics and selections within a category use union semantics. Backend detail/list/download checks use effective roles, profile location ancestry, live area assignments, active organization memberships, and live organization coordinator assignments. Management access is based on current permission grants, not role labels.

The list summary includes a 240-character plain-text excerpt and attachment count. Management readers also receive the audience label and criteria for their table/detail; audience-filtered users receive no audience labels or criteria. The frontend presents management summaries in a table and ordinary user summaries in a feed. The feed is not a read-receipt or notification-delivery system.

The shared Files domain owns upload verification and signed downloads. Announcement records store only an immutable file reference and copied display metadata. The `ANNOUNCEMENT_ATTACHMENT` policy accepts private PDF/JPEG/PNG files up to 10 MiB or the lower global configuration limit.

Scheduled publication is reconciled from PostgreSQL by the existing `vmis.notifications.tick` Celery Beat task. Each tick locks a bounded due batch using `SKIP LOCKED`; only `SCHEDULED` rows are changed, making retries safe. Production must run the existing Celery worker and Beat described in [notifications](notifications.md). Development can use the in-app notification worker. If notification workers are intentionally disabled, scheduled publication reconciliation is also disabled.

Migration `20261011_0024` creates the five announcement tables and grants the initial announcement permissions to ADMIN. Migration `20261012_0027` removes the superseded `announcements.delete` permission. Announcements do not expose permanent deletion. Only drafts can be edited; published announcements are read-only.
