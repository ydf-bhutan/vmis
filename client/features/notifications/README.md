# Notifications UI

The dashboard shell mounts one shared shadcn notification bell and authenticated
stream. `/dashboard/notifications` provides the account inbox, cursor pagination,
read/unread/dismiss controls and category channel preferences.

The API client uses the existing bearer session. Query keys include the account ID;
inbox and preferences load on demand. Redis/SSE hints invalidate inbox/count data
without loading preferences, and periodic unread reconciliation recovers missed
hints. The profile and permissions reload only when a hint says the account may
have changed, or within a minute of a reconnect. Refreshes after a notice to many
people are spread out. A changed count also refreshes loaded lists. A stream that is silent
for 35 seconds is reconnected. Reconnect delays are bounded, and logout/unmount aborts the stream.

Bodies render as plain text. Links accept only safe relative application paths.
Linked domain routes remain responsible for their own permissions. Switch labels
identify the channel and category for assistive technology.

Reuse hooks from `hooks/use-notifications.ts` for authenticated account UI. Send
notifications through the shared backend service rather than generating SMTP or
inbox records in frontend code. See [backend setup and reuse](../../../server/docs/notifications.md)
and [API contracts](../../../server/vmis-api-docs/notifications/README.md).

Validation: frontend typecheck, focused lint, production build and fifteen fixture
browser checks at 320/768/1440. The backend live harness independently validates
actual Celery/Redis and authenticated SSE delivery.
