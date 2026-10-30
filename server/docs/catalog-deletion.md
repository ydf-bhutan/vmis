# Catalog deletion

Qualifications and Organization/Institution Types support permanent deletion of unused entries through authenticated admin APIs:

| Method and route | Permission |
| --- | --- |
| `DELETE /api/v1/admin/qualifications/{identifier}` | `qualifications.delete` |
| `DELETE /api/v1/admin/organization-types/{type_id}` | `organizations.types.delete` |

Success is HTTP 200 with the standard VMIS envelope and `data: null`. Errors use `detail`: 401 unauthenticated, 403 missing deletion permission, 404 missing record, 409 constraint/reference conflict, 422 invalid UUID. Update/status/manage permissions do not substitute for deletion permission.

The services lock the current catalog row, delete/flush it, and emit `DELETED` audit and workflow-outbox records in the same transaction. A reference or audit/outbox failure rolls back the deletion. Qualifications referenced by user profiles and organization types referenced by canonical organizations or registration proposals cannot be deleted, including historical/inactive references. Existing RESTRICT foreign keys remain authoritative and protect concurrent writes; no cascading cleanup was introduced.

The frontend exposes Delete in row and bulk menus with confirmation, and preserves failed records for review/retry. Editors keep deletion outside the form. Bulk actions call the same per-record APIs and can partially succeed.

Revision `20261028_0048` installs the two permission codes and grants them only to ADMIN. Fresh RBAC seeding includes the same permissions. Apply the normal migration procedure to the intended development/deployment target before expecting these grants in a current account; source changes and fixture tests do not establish live database migration or grants.

Verification from `server/` (synthetic actors/persistence, no database):

```sh
uv run pytest tests/unit/catalogs/test_catalog_deletion.py tests/unit/catalogs/test_qualification_service.py tests/integration/catalogs/test_catalog_delete_http.py tests/migrations/test_catalog_delete_permissions.py tests/migrations/test_framework_merge_migrations.py -q
```
