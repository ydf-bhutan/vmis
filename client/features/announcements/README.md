# Announcements

Routes: `/dashboard/announcements`, `/new`, and `/{announcementId}`. The shared dashboard shell and sidebar are reused. Management controls require backend-provided `announcements.*` permissions; all authenticated users can open the same listing as an audience-filtered feed.

The create form uses a plain optional announcement description, account-scoped TanStack Query keys, Base UI/shadcn controls, Sonner notifications, and the shared private-file upload API. The list's overflow button opens a clean read-only detail page directly; archive is confirmed from that page. The backend remains authoritative for sanitization, targeting, lifecycle transitions, and attachment access.

The create UI supports drafts and immediate publication; scheduling remains available in the API for existing integrations. New attachments are PDF/JPEG/PNG up to 10 MiB, uploaded to signed storage without the VMIS bearer token, completed, then attached in the announcement transaction. Failed saves retain form state.

There is no announcement delete UI or mutation. Archive is the retirement action.
