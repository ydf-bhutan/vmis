# Resource Library

The existing public `/resources` page continues to serve supplied static documents. Authenticated resource management lives at `/dashboard/resources` under Communication and uses `/api/v1/resources`.

The dashboard listing is server-paginated and supports search, category/status filters, sorting, authorized downloads, and permission-gated edit/archive/restore actions. `/new` and `/{resourceId}/edit` share the same API types, options, rich-text editor, date control, access selection, and private upload workflow. Create can save a Draft or create an Active record; Edit preserves existing attachments and can add files, publish a Draft, archive, or restore.

Frontend permission gates only control presentation. The backend independently validates categories, effective roles, lifecycle state, attachment ownership/purpose, and every list/detail/download request.
