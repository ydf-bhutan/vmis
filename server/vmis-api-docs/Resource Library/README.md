# Resource Library API requests

Base path: `/api/v1/resources`. All operations require an active bearer-authenticated account. Management requires the documented `resources.*` permission; ordinary users see and download only Active records matching Everyone or an effective role.

Run **Get Options** before create requests to capture an active `resource_category_id`. The create request captures `resource_id`; Save Draft captures `draft_resource_id`. For attachment testing, initiate the upload, PUT the exact configured PDF directly to the signed URL without VMIS authorization, complete it, then attach it. Signed downloads authorize the resource and exact attachment.

See [server/docs/resources.md](../../docs/resources.md) for fields, lifecycle, access semantics, storage validation, response envelopes and errors.
