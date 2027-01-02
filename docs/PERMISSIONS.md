# Permissions

How access is divided, checked and changed. The [review plan](PERMISSIONS_REVIEW_PLAN.md) tracks remaining checks.

## Permissions an administrator assigns

The role editor lists **47 permissions** in 11 sections. [groups.py](../server/app/modules/permissions/groups.py) owns their names, descriptions, order, *Sensitive* labels and the detailed actions each one allows.

- One permission is one job. It includes everything the job needs, so no permission depends on another box. Three have a stated limit: direct certificate issue also needs *Create and run events*, *View reports* needs all-area access for custom roles, and *Work with events from all areas* extends other event permissions.
- *All* means every area. *Assigned* means only the Organizations / Institutions or Dzongkhags a coordinator is appointed to.
- *Sensitive* marks access to private details, or control over other people's access or work.
- *Submit coordinator reports* works only for the two coordinator roles, and *Manage submitted reports* only for Administrators, because those steps follow a live appointment or role.
- The Administrator role never loses *Use personal features*, *Manage user accounts*, *Manage roles and permissions*, *Change programme settings* or *View audit logs* (`ADMIN_REQUIRED_PERMISSIONS` in [role defaults](../server/app/modules/roles/defaults.py)). With these, administrators can put everything else back. The role API lists them as `required_permissions`, and the role editor shows them as **Always on**. One that is already missing does not block saving; once ticked, it stays.
- A person can create or assign only roles within their own access. *Add their own skills and achievements* is ignored in that comparison, because it gives no power over anyone else. Without this, staff who lack it could not manage the volunteers who have it.
- *Add their own skills and achievements* covers a person's own entries and their profile section. Administrators do not have it by default. Without it the server refuses the requests, and stored entries stay as they are.
- Nobody decides on their own record, whichever permissions they hold. See [business rules](BUSINESS_RULES.md#scope-differences-agents-must-preserve).
- *Manage the knowledge base* covers every document Vimo answers from, including unpublished and restricted ones. Only administrators have it by default. Asking Vimo still needs *Use Vimo*, never this permission.
- Viewing volunteers or coordinators includes their service hours (`hours.read_others`). `hours.read` covers only a person's own hours.

Behind them are **208 detailed actions** in [catalog.json](../server/app/modules/permissions/catalog.json), such as `events.update`. Routes and services check these actions, never the assigned permission's code. They also check current role expiry, ownership, live assignments and record status.

[defaults.py](../server/app/modules/roles/defaults.py) sets the permissions of the five built-in roles on a new installation. Seeding never overwrites an existing role.

## API coverage and intentional exceptions

The [route policy](../server/tests/contracts/permissions/route-policy.json) records the required actions of every operation. An operation without a declared action is public on purpose, limited to the person's own records, or checked in its service. A new route fails the tests until it is reviewed.

Resource and announcement readers can access published records addressed to them without management rights. Their administrative read permissions reveal management history. Private attachment links authorize the exact domain record; they do not give blanket access to someone else's files. Missing/out-of-scope objects may return 404 to avoid disclosing their existence.

Role creation requires both `roles.create` and `permissions.update`, matching its ability to assign permissions. Inactive/retired permission IDs are rejected by role writes and excluded from effective grants/catalog choices.

`GET /api/v1/lookups/roles` requires `roles.assign`, and returns only active roles the person may assign. Coordinators can assign only the basic User role. User forms use public qualification and organization references instead of unrelated catalog administration APIs. `GET /api/v1/events/options` accepts any of `events.read`, `events.create`, `events.update` and returns only active reference IDs/names. Event editing therefore does not require catalog-management rights. Each reference family is bounded to 1,000; larger catalogs return a clear conflict rather than silent truncation.

## Frontend protection

The dashboard shell checks the [route policy](../client/features/permissions/lib/route-access.ts) before mounting private feature children. Direct editor URLs are gated as well as sidebar entries. Unknown sections fail closed, and a coverage test requires every dashboard page to have a policy. Authentication-only pages remain behind the existing AuthGate.

Read-only user readers see account information without mounting edit forms or private edit lookups. User creation/editing checks role-assignment prerequisites; activation and deactivation controls require their respective rights. The client uses the corresponding POST activation endpoint, rather than a combined status API requiring both. Role readers do not call the permission-administration API unless granted access. Role edit/delete/status controls, announcement publishing/uploads, resource archiving/uploads, volunteer registration/withdrawal/feedback and event participant tabs follow their action permissions. Existing domain components retain their permission and workflow checks.

Picker lookups support search and bounded pagination. `GET /api/v1/lookups/users?for=<page>` is the only people list. Each purpose in `users/services/people_options.py` names the permission its page needs and the people it may list; a missing or unknown purpose is refused. It returns IDs and names, never contact details, and its search does not match email. A photo ID is included only for people with `users.read`. `GET /api/v1/lookups/skills` lists active skills for any signed-in person. Staff records carry the names of the people on them, so a page never loads an account to show a name. Public `GET /api/v1/organizations/options` lists active Organizations / Institutions of active types, and `GET /api/v1/admin/organizations/options` accepts the permission of any page that filters by Organization / Institution. Assigned-area permissions list only assigned ones. Both organization lookups return IDs, names, and logo file IDs.

Permission revalidation errors fail closed even when old grants are cached. Role changes invalidate the current identity. Login/logout cancel queries and clear all private query families. Session revision checks prevent delayed refresh responses from restoring an old account or clearing a new identity. Backend checks remain authoritative; frontend gates are presentation controls.

## Changing permissions

1. Add a detailed action to `catalog.json` and to at least one permission in `groups.py`. A test fails for an action that no permission includes.
2. Never add actions to an existing permission silently, because every role that has it gains access. Use a new code and a migration, as revisions `20261230_0178`, `20261231_0180` and `20270101_0181` do. Renaming a permission or rewording its description needs no migration.
3. Protect the API with `require_permission`, `require_actor_permission` or `require_file_permission`, or their any-of versions. Enforce ownership, live area and allowed status in the service too.
4. Add the page to the dashboard route policy and gate its actions with the same detailed actions. Do not mount queries the person cannot use.
5. Update the snapshots from `server/` with `python -m tests.support.permission_inventory --write-client-fixture`, and review the route policy.

See [the database guide](DATABASE.md#simpler-permissions) for the move from 70 to 45 permissions and its role report.

## Tests

| Check | Where |
| --- | --- |
| Each operation refuses a person without its action, and accepts one with only that | `server/tests/contracts/permissions/` |
| Each permission alone, against real handlers and PostgreSQL | `server/tests/integration/roles/test_permission_access.py` |
| Names, filters and dropdowns | `server/tests/integration/roles/test_shared_lookups.py` |
| Upgrading never widens a role, and can be undone | `server/tests/integration/roles/test_permission_simplification.py` |
| Menus and pages for each permission | `client/features/permissions/lib/permission-screens.unit.test.ts` |

These do not prove production role settings or every combination of a workflow.
