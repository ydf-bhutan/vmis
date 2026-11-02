# Announcements

Routes: `/dashboard/announcements`, `/new`, and `/{announcementId}`. The shared dashboard shell and sidebar are reused. Users with `announcements.read` get the management table with status/audience filters. Other users get a paginated feed with a plain-text preview, publish date and attachment count; list and detail responses omit audience labels and criteria, while the reader presentation hides workflow status. The backend returns only published announcements visible to the current user's effective role, location and Organization / Institution memberships/assignments. This is an in-app feed; announcement-specific read receipts and push/email delivery are not implemented.

The create form uses a required-to-publish title and an optional plain-text description, account-scoped TanStack Query keys, Base UI/shadcn controls, Sonner notifications, and the shared private-file upload API. A draft requires at least a title or visible description; publishing requires a valid title. The list's overflow button opens the detail page directly. The backend remains authoritative for sanitization, targeting, lifecycle transitions, and attachment access.

The create UI supports drafts and immediate publication; scheduling remains available in the API for existing integrations. The detail page edits, saves, and publishes drafts. Published and scheduled announcements are read-only. Feed previews are generated from sanitized announcement content as plain text and truncated to 240 characters. New attachments are PDF/JPEG/PNG up to 10 MiB, uploaded to signed storage without the VMIS bearer token, completed, then attached in the announcement transaction. Failed saves retain form state.

There is no announcement delete UI or mutation. Archive is the retirement action.
