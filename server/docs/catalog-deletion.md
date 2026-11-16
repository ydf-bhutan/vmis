# Catalog deletion

Qualifications, Organization / Institution types, and Organizations / Institutions support permanent deletion of unused records through authenticated admin APIs:

| Method and route | Permission |
| --- | --- |
| `DELETE /api/v1/admin/qualifications/{identifier}` | `qualifications.delete` |
| `DELETE /api/v1/admin/organization-types/{type_id}` | `organizations.types.delete` |
| `DELETE /api/v1/admin/organizations/{organization_id}` | `organizations.delete` |

Success is HTTP 200 with the standard VMIS envelope and `data: null`. Errors use `detail`: 401 unauthenticated, 403 missing deletion permission, 404 missing record, 409 constraint/reference conflict, 422 invalid UUID. Update/status/manage permissions do not substitute for deletion permission.

The services lock the current catalog row, delete/flush it, and emit `DELETED` audit and workflow-outbox records in the same transaction. A reference or audit/outbox failure rolls back the deletion. Qualifications referenced by user profiles and organization types referenced by canonical organizations or registration proposals cannot be deleted, including historical/inactive references. Existing RESTRICT foreign keys remain authoritative and protect concurrent writes; no cascading cleanup was introduced.

Catalog pages expose Delete in row and bulk menus with confirmation; the Organization / Institution details page offers Delete under Other actions. Failed deletions remain available for review and retry. Catalog bulk actions call the same per-record APIs and can partially succeed.

Revision `20261028_0048` installs the two permission codes and grants them only to ADMIN. Fresh RBAC seeding includes the same permissions. Apply the normal migration procedure to the intended development/deployment target before expecting these grants in a current account; source changes and fixture tests do not establish live database migration or grants.

Revision `20261116_0097` grants `organizations.delete` only to ADMIN and retires `organizations.archive`. Existing archived organizations and historical references remain unchanged. The organization deletion endpoint rejects references from memberships, coordinator assignments/applications, approved proposals, consents, event audiences, and announcement audiences. Apply the earlier `20261116_0096` only after a verified backup: it permanently removes stored organization registration numbers.

Verification from `server/` (synthetic actors/persistence, no database):

```sh
uv run pytest tests/unit/catalogs/test_catalog_deletion.py tests/unit/catalogs/test_qualification_service.py tests/integration/catalogs/test_catalog_delete_http.py tests/migrations/test_catalog_delete_permissions.py tests/migrations/test_framework_merge_migrations.py -q
```
